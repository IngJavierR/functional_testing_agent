"""
Módulo para gestionar conexiones a bases de datos via MCP Toolbox.
Soporta PostgreSQL, MySQL y MongoDB.
"""

import logging
from typing import Optional, Dict, Any
from agente.config import cfg

logger = logging.getLogger(__name__)


def crear_config_bd() -> Optional[Dict[str, Any]]:
    """
    Crea la configuración de BD basada en variables de entorno.
    Retorna None si BD no está habilitada.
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
    }
    
    logger.info(f"Configuración de BD: {cfg.db_type} @ {cfg.db_host}:{cfg.db_port}/{cfg.db_name}")
    return config


def construir_prompt_bd() -> str:
    """
    Construye un fragmento de prompt para el agente sobre capacidades de BD.
    """
    if cfg.db_enabled.lower() != "si":
        return ""
    
    return f"""
## Capacidades de Base de Datos
Tienes acceso a herramientas para consultar y validar datos en la base de datos:
- `db_query`: Ejecuta consultas SELECT para verificar datos
- `db_insert`: Inserta registros en la BD (si es necesario)
- `db_update`: Actualiza registros existentes
- `db_delete`: Elimina registros (úsalo con cuidado)

Tipo de BD: {cfg.db_type}
Host: {cfg.db_host}:{cfg.db_port}
Base de datos: {cfg.db_name}

Ejemplo de uso:
1. Completa una acción en el portal (e.g., registrar usuario)
2. Usa `db_query` para verificar que los datos se guardaron en BD
3. Compara los datos del portal con los de la BD

IMPORTANTE: Siempre valida los datos en BD después de acciones críticas en el portal.
"""
