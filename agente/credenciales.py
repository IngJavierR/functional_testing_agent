import json
import os
import logging
from typing import Optional, Dict

logger = logging.getLogger(__name__)

def resolver(cred_ref: str, ruta_secretos: str) -> Optional[Dict[str, str]]:
    """
    Resuelve una referencia de credencial buscando en el archivo de secretos.
    Devuelve un diccionario con 'usuario' y 'password' si lo encuentra, o None.
    """
    if not cred_ref:
        return None
        
    if not os.path.exists(ruta_secretos):
        logger.warning(f"No se encontró el archivo de secretos en {ruta_secretos}")
        return None
        
    try:
        with open(ruta_secretos, 'r', encoding='utf-8') as f:
            secretos = json.load(f)
            
        cred = secretos.get(cred_ref)
        if cred and "usuario" in cred and "password" in cred:
            return cred
        else:
            logger.warning(f"Credencial '{cred_ref}' no encontrada o incompleta en {ruta_secretos}")
            return None
    except Exception as e:
        logger.error(f"Error al leer credenciales: {e}")
        return None
