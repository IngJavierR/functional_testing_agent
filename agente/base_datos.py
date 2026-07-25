"""
Módulo para gestionar conexiones a bases de datos.
Soporta PostgreSQL, MySQL y MongoDB.
Proporciona herramientas para que el agente pueda consultar BD.
"""

import logging
from typing import Optional, Dict, Any, List
from agente.config import cfg

logger = logging.getLogger(__name__)


def crear_config_bd() -> Optional[Dict[str, Any]]:
    """
    Crea la configuración de BD basada en variables de entorno.
    Retorna None si BD no está habilitada.
    
    Por defecto:
    - SELECT: Siempre habilitado (si DB_ENABLED=si)
    - INSERT: Deshabilitado (requiere DB_ALLOW_INSERT=si)
    - UPDATE: Deshabilitado (requiere DB_ALLOW_UPDATE=si)
    - DELETE: Deshabilitado (requiere DB_ALLOW_DELETE=si)
    """
    if cfg.db_enabled.lower() != "si":
        logger.info("Base de datos deshabilitada (DB_ENABLED != 'si')")
        return None
    
    if not cfg.db_name or not cfg.db_user:
        logger.warning("Base de datos habilitada pero falta DB_NAME o DB_USER")
        return None
    
    config = {
        "type": cfg.db_type.lower(),
        "host": cfg.db_host,
        "port": cfg.db_port,
        "database": cfg.db_name,
        "user": cfg.db_user,
        "password": cfg.db_password,
        # Herramientas habilitadas
        "tools": {
            "select": True,  # SELECT siempre habilitado
            "insert": cfg.db_allow_insert.lower() == "si",
            "update": cfg.db_allow_update.lower() == "si",
            "delete": cfg.db_allow_delete.lower() == "si",
        }
    }
    
    logger.info(f"Configuración de BD: {cfg.db_type} @ {cfg.db_host}:{cfg.db_port}/{cfg.db_name}")
    logger.info(f"  Herramientas habilitadas:")
    logger.info(f"    - SELECT: ✅ (siempre)")
    logger.info(f"    - INSERT: {'✅' if config['tools']['insert'] else '❌'}")
    logger.info(f"    - UPDATE: {'✅' if config['tools']['update'] else '❌'}")
    logger.info(f"    - DELETE: {'✅' if config['tools']['delete'] else '❌'}")
    
    return config


def construir_prompt_bd() -> str:
    """
    Construye un fragmento de prompt para el agente sobre capacidades de BD.
    Soporta tanto consultas SQL explícitas como consultas en lenguaje natural.
    Solo muestra herramientas que están habilitadas.
    """
    if cfg.db_enabled.lower() != "si":
        return ""
    
    # Determinar qué herramientas están habilitadas
    insert_enabled = cfg.db_allow_insert.lower() == "si"
    update_enabled = cfg.db_allow_update.lower() == "si"
    delete_enabled = cfg.db_allow_delete.lower() == "si"
    
    herramientas_disponibles = "- `db_query(sql)`: Ejecuta SELECT para verificar datos"
    
    if insert_enabled:
        herramientas_disponibles += "\n- `db_insert(table, data)`: Inserta registros"
    
    if update_enabled:
        herramientas_disponibles += "\n- `db_update(table, data)`: Actualiza registros"
    
    if delete_enabled:
        herramientas_disponibles += "\n- `db_delete(table, where)`: Elimina registros"
    
    restricciones = ""
    if not insert_enabled or not update_enabled or not delete_enabled:
        restricciones = "\n⚠️  RESTRICCIONES: "
        restricciones_list = []
        if not insert_enabled:
            restricciones_list.append("INSERT deshabilitado")
        if not update_enabled:
            restricciones_list.append("UPDATE deshabilitado")
        if not delete_enabled:
            restricciones_list.append("DELETE deshabilitado")
        restricciones += ", ".join(restricciones_list)
    
    return f"""
## Capacidades de Base de Datos
Tienes acceso a herramientas para consultar y validar datos en la base de datos.
PUEDES USAR DOS ENFOQUES:

### ENFOQUE 1: Consultas SQL Explícitas
Si la instrucción contiene SQL, úsalo directamente:
- `db_query`: SELECT nombre, edad FROM usuarios WHERE email='user@example.com'

### ENFOQUE 2: Consultas en Lenguaje Natural (RECOMENDADO)
Si la instrucción está en lenguaje natural, INTERPRETA Y EJECUTA:
- Instrucción: "Valida que el usuario se registró con nombre, edad y apellido"
- Acción: Construye la consulta SQL apropiada y úsala

Herramientas disponibles:
{herramientas_disponibles}{restricciones}

Tipo de BD: {cfg.db_type}
Host: {cfg.db_host}:{cfg.db_port}
Base de datos: {cfg.db_name}

INSTRUCCIONES IMPORTANTES:
1. Después de completar una acción en el portal, SIEMPRE valida en BD
2. Interpreta instrucciones en lenguaje natural:
   - "Valida que el usuario X se creó" → SELECT * FROM usuarios WHERE ...
   - "Verifica que el pedido tiene 3 items" → SELECT COUNT(*) FROM order_items ...
   - "Comprueba que el email se actualizó" → SELECT email FROM usuarios WHERE id=...
3. Compara los datos del portal con los resultados de la BD
4. Reporta claramente: ¿Los datos coinciden? ¿Hay discrepancias?
5. Si hay error, describe qué datos esperabas vs qué encontraste

EJEMPLOS DE VALIDACIÓN:
✓ Portal: Usuario registrado con email=test@example.com, nombre=Juan, edad=30
  → BD Query: SELECT nombre, edad FROM usuarios WHERE email='test@example.com'
  → Validación: ¿nombre='Juan' Y edad=30?

✓ Portal: Pedido creado con 3 items
  → BD Query: SELECT COUNT(*) FROM order_items WHERE order_id=123
  → Validación: ¿COUNT=3?

✓ Portal: Perfil actualizado con nuevo email
  → BD Query: SELECT email FROM usuarios WHERE id=456
  → Validación: ¿email coincide con el nuevo?
"""

