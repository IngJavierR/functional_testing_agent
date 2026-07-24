import asyncio
import logging
from typing import List, Any
from agente.config import cfg

logger = logging.getLogger(__name__)

async def ejecutar_determinista(sitio: dict, tools: List[Any]) -> dict:
    """
    Ruta rápida para capturar un sitio sin usar el LLM.
    Utiliza directamente las herramientas MCP de Playwright.
    """
    url = sitio["url"]
    espera = sitio.get("espera_segundos", 2)
    
    # Buscar las herramientas necesarias
    tool_navigate = next((t for t in tools if "navigate" in t.name.lower()), None)
    tool_screenshot = next((t for t in tools if "screenshot" in t.name.lower()), None)
    
    if not tool_navigate or not tool_screenshot:
        return {
            "estado": "error",
            "error": "No se encontraron las herramientas MCP de navigate/screenshot",
            "imagenes": [],
            "pasos": ["Intento de captura determinista fallido: herramientas no disponibles"]
        }
        
    try:
        logger.info(f"Navegando a {url} (determinista)")
        await tool_navigate.ainvoke({"url": url})
        
        if espera > 0:
            logger.info(f"Esperando {espera} segundos...")
            await asyncio.sleep(espera)
            
        import re
        import os
        slug = re.sub(r'[^a-zA-Z0-9]', '_', sitio.get("nombre", "sitio").lower())
        filename = f"{slug}.png"
            
        logger.info(f"Tomando captura de {url}")
        screenshot_result = await tool_screenshot.ainvoke({"filename": filename})
        
        img_bytes = None
        captura_path = f"{cfg.outdir_capturas}/{filename}"
        if os.path.exists(captura_path):
            with open(captura_path, "rb") as f:
                img_bytes = f.read()
            
        if not img_bytes:
            return {
                "estado": "error",
                "error": f"No se pudo extraer la imagen. Archivo no encontrado: {captura_path}",
                "imagenes": [],
                "pasos": [f"Navegar a {url}", "Tomar captura (falló extracción)"]
            }
            
        return {
            "estado": "ok",
            "error": None,
            "imagenes": [img_bytes],
            "pasos": [f"Navegar a {url}", f"Esperar {espera}s", "Tomar captura"]
        }
        
    except Exception as e:
        logger.error(f"Error en captura determinista para {url}: {e}")
        return {
            "estado": "error",
            "error": str(e),
            "imagenes": [],
            "pasos": [f"Error durante ejecución determinista: {e}"]
        }
