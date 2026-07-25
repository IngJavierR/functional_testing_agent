"""
Tools de LangChain para gestionar base de datos.
Proporciona dos herramientas:
1. get_database_schema(): Expone el schema de BD para que el agente arme SQL en lenguaje natural
2. execute_sql_query(): Ejecuta queries SQL SELECT y retorna resultados
"""

import logging
from typing import Optional, Dict, Any, List
from langchain_core.tools import StructuredTool
import json

logger = logging.getLogger(__name__)


class DatabaseConnection:
    """Gestiona conexiones a BD (PostgreSQL, MySQL, MongoDB)"""
    
    def __init__(self, db_type: str, host: str, port: int, database: str, user: str, password: str):
        self.db_type = db_type.lower()
        self.host = host
        self.port = port
        self.database = database
        self.user = user
        self.password = password
        self._connection = None
    
    async def _get_connection(self):
        """Obtiene o crea una conexión a la BD"""
        if self._connection is not None:
            return self._connection
        
        if self.db_type == "postgresql":
            import asyncpg
            self._connection = await asyncpg.connect(
                host=self.host,
                port=self.port,
                database=self.database,
                user=self.user,
                password=self.password
            )
        elif self.db_type == "mysql":
            import mysql.connector
            self._connection = mysql.connector.connect(
                host=self.host,
                port=self.port,
                database=self.database,
                user=self.user,
                password=self.password
            )
        elif self.db_type == "mongodb":
            from pymongo import MongoClient
            uri = f"mongodb://{self.user}:{self.password}@{self.host}:{self.port}/{self.database}"
            self._connection = MongoClient(uri)
        else:
            raise ValueError(f"Tipo de BD no soportado: {self.db_type}")
        
        return self._connection
    
    async def close(self):
        """Cierra la conexión"""
        if self._connection is not None:
            if self.db_type == "postgresql":
                await self._connection.close()
            elif self.db_type == "mysql":
                self._connection.close()
            elif self.db_type == "mongodb":
                self._connection.close()
            self._connection = None
    
    async def get_schema(self) -> Dict[str, Any]:
        """
        Obtiene el schema de la BD (tablas, columnas, tipos).
        Retorna estructura que el agente puede usar para armar SQL en lenguaje natural.
        """
        try:
            conn = await self._get_connection()
            
            if self.db_type == "postgresql":
                return await self._get_schema_postgresql(conn)
            elif self.db_type == "mysql":
                return await self._get_schema_mysql(conn)
            elif self.db_type == "mongodb":
                return await self._get_schema_mongodb(conn)
        
        except Exception as e:
            logger.error(f"Error obteniendo schema: {e}")
            raise
    
    async def _get_schema_postgresql(self, conn) -> Dict[str, Any]:
        """Schema para PostgreSQL"""
        # Obtener tablas
        tables_query = """
        SELECT table_name FROM information_schema.tables 
        WHERE table_schema = 'public' AND table_type = 'BASE TABLE'
        ORDER BY table_name
        """
        tables = await conn.fetch(tables_query)
        
        schema = {}
        for table_row in tables:
            table_name = table_row['table_name']
            
            # Obtener columnas de la tabla
            columns_query = f"""
            SELECT column_name, data_type, is_nullable
            FROM information_schema.columns
            WHERE table_name = '{table_name}'
            ORDER BY ordinal_position
            """
            columns = await conn.fetch(columns_query)
            
            schema[table_name] = {
                "columns": [
                    {
                        "name": col['column_name'],
                        "type": col['data_type'],
                        "nullable": col['is_nullable'] == 'YES'
                    }
                    for col in columns
                ]
            }
        
        return schema
    
    async def _get_schema_mysql(self, conn) -> Dict[str, Any]:
        """Schema para MySQL"""
        cursor = conn.cursor(dictionary=True)
        
        # Obtener tablas
        cursor.execute(f"SELECT TABLE_NAME FROM INFORMATION_SCHEMA.TABLES WHERE TABLE_SCHEMA = '{self.database}'")
        tables = cursor.fetchall()
        
        schema = {}
        for table_row in tables:
            table_name = table_row['TABLE_NAME']
            
            # Obtener columnas
            cursor.execute(f"DESCRIBE {table_name}")
            columns = cursor.fetchall()
            
            schema[table_name] = {
                "columns": [
                    {
                        "name": col['Field'],
                        "type": col['Type'],
                        "nullable": col['Null'] == 'YES'
                    }
                    for col in columns
                ]
            }
        
        cursor.close()
        return schema
    
    async def _get_schema_mongodb(self, conn) -> Dict[str, Any]:
        """Schema para MongoDB (colecciones y documentos de ejemplo)"""
        db = conn[self.database]
        collections = db.list_collection_names()
        
        schema = {}
        for collection_name in collections:
            collection = db[collection_name]
            
            # Obtener un documento de ejemplo para entender estructura
            sample_doc = collection.find_one()
            
            if sample_doc:
                # Extraer campos del documento de ejemplo
                fields = {}
                for key, value in sample_doc.items():
                    if key == '_id':
                        continue
                    fields[key] = type(value).__name__
                
                schema[collection_name] = {
                    "type": "collection",
                    "fields": fields,
                    "sample_doc": json.dumps(sample_doc, default=str, indent=2)
                }
            else:
                schema[collection_name] = {
                    "type": "collection",
                    "fields": {},
                    "sample_doc": None
                }
        
        return schema
    
    async def execute_query(self, sql: str) -> Dict[str, Any]:
        """
        Ejecuta una query SQL SELECT y retorna los resultados.
        
        Args:
            sql: Query SQL a ejecutar (debe ser SELECT)
        
        Returns:
            Dict con "success", "data", "rows_affected", "error"
        """
        try:
            # Validación de seguridad: solo permitir SELECT
            sql_upper = sql.strip().upper()
            if not sql_upper.startswith("SELECT"):
                return {
                    "success": False,
                    "data": [],
                    "rows_affected": 0,
                    "error": "Solo se permiten queries SELECT. Por seguridad, INSERT/UPDATE/DELETE están deshabilitados."
                }
            
            conn = await self._get_connection()
            
            if self.db_type == "postgresql":
                results = await conn.fetch(sql)
                data = [dict(row) for row in results]
            elif self.db_type == "mysql":
                cursor = conn.cursor(dictionary=True)
                cursor.execute(sql)
                data = cursor.fetchall()
                cursor.close()
            elif self.db_type == "mongodb":
                # Para MongoDB, esperar SQL translated a query de MongoDB
                # Por ahora, retornar error
                return {
                    "success": False,
                    "data": [],
                    "rows_affected": 0,
                    "error": "MongoDB no soporta SQL directo. Usa queries de MongoDB."
                }
            
            return {
                "success": True,
                "data": data,
                "rows_affected": len(data),
                "error": None
            }
        
        except Exception as e:
            logger.error(f"Error ejecutando query: {e}")
            return {
                "success": False,
                "data": [],
                "rows_affected": 0,
                "error": str(e)
            }


# Variables globales para mantener conexión durante sesión
_db_connection: Optional[DatabaseConnection] = None

from langchain_core.tools import tool

@tool(parse_docstring=True)
async def get_database_schema() -> str:
    """
    Obtiene el schema de la base de datos.
    
    Expone la estructura de tablas y columnas para que el agente pueda
    entender cómo armar consultas SQL en lenguaje natural.
    
    Returns:
        String con el schema formateado en JSON
    """
    global _db_connection
    
    from agente.config import cfg
    
    if cfg.db_enabled.lower() != "si":
        return "Base de datos no habilitada. Establece DB_ENABLED=si en .env"
    
    try:
        if _db_connection is None:
            _db_connection = DatabaseConnection(
                db_type=cfg.db_type,
                host=cfg.db_host,
                port=cfg.db_port,
                database=cfg.db_name,
                user=cfg.db_user,
                password=cfg.db_password
            )
        
        schema = await _db_connection.get_schema()
        
        # Formatear schema para que sea legible para el agente
        schema_text = "# SCHEMA DE BASE DE DATOS\n\n"
        schema_text += f"Tipo: {cfg.db_type.upper()}\n"
        schema_text += f"Host: {cfg.db_host}:{cfg.db_port}\n"
        schema_text += f"Base de datos: {cfg.db_name}\n\n"
        
        for table_name, table_info in schema.items():
            schema_text += f"## Tabla: {table_name}\n"
            if "columns" in table_info:
                for col in table_info["columns"]:
                    nullable = "NULL" if col.get("nullable") else "NOT NULL"
                    schema_text += f"  - {col['name']}: {col['type']} ({nullable})\n"
            elif "fields" in table_info:
                # MongoDB
                for field_name, field_type in table_info["fields"].items():
                    schema_text += f"  - {field_name}: {field_type}\n"
            schema_text += "\n"
        
        return schema_text
    
    except Exception as e:
        logger.error(f"Error obteniendo schema: {e}")
        return f"Error obteniendo schema: {str(e)}"




@tool(parse_docstring=True)
async def execute_sql_query(sql: str) -> str:
    """
    Ejecuta una query SQL SELECT en la base de datos.
    
    Permite al agente validar datos después de completar acciones en el portal.
    Solo permite SELECT por seguridad.
    
    Args:
        sql: Query SQL SELECT a ejecutar
    
    Returns:
        String con los resultados formateados
    """
    global _db_connection
    
    from agente.config import cfg
    
    if cfg.db_enabled.lower() != "si":
        return "Base de datos no habilitada. Establece DB_ENABLED=si en .env"
    
    try:
        if _db_connection is None:
            _db_connection = DatabaseConnection(
                db_type=cfg.db_type,
                host=cfg.db_host,
                port=cfg.db_port,
                database=cfg.db_name,
                user=cfg.db_user,
                password=cfg.db_password
            )
        
        result = await _db_connection.execute_query(sql)
        
        if not result["success"]:
            return f"Error: {result['error']}"
        
        # Formatear resultados para el agente
        if not result["data"]:
            return "La consulta no retornó resultados."
        
        # Convertir a texto legible
        output = f"Resultados ({result['rows_affected']} filas):\n"
        output += "=" * 80 + "\n"
        
        # Mostrar como tabla simple
        if isinstance(result["data"], list) and len(result["data"]) > 0:
            first_row = result["data"][0]
            if isinstance(first_row, dict):
                # Mostrar headers
                headers = list(first_row.keys())
                output += " | ".join(headers) + "\n"
                output += "-" * 80 + "\n"
                
                # Mostrar datos
                for row in result["data"]:
                    values = [str(row.get(h, "")) for h in headers]
                    output += " | ".join(values) + "\n"
            else:
                # Fallback para otros formatos
                for row in result["data"]:
                    output += str(row) + "\n"
        
        return output
    
    except Exception as e:
        logger.error(f"Error ejecutando query: {e}")
        return f"Error ejecutando query: {str(e)}"

async def cleanup_database_connection():
    """Limpia la conexión a BD al finalizar"""
    global _db_connection
    if _db_connection is not None:
        await _db_connection.close()
        _db_connection = None
