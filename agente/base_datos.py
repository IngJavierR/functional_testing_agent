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
    Soporta tanto consultas SQL explícitas como consultas en lenguaje natural.
    """
    if cfg.db_enabled.lower() != "si":
        return ""
    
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
- `db_query(sql)`: Ejecuta SELECT para verificar datos
- `db_insert(table, data)`: Inserta registros
- `db_update(table, data)`: Actualiza registros
- `db_delete(table, where)`: Elimina registros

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
