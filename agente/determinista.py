import asyncio
import logging
from typing import List, Any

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
            
        logger.info(f"Tomando captura de {url}")
        # Algunos MCP de playwright usan 'fullPage' en lugar de 'pantalla_completa'
        # o simplemente no requieren argumentos para screenshot básico.
        screenshot_result = await tool_screenshot.ainvoke({})
        
        # El resultado de la tool de LangChain suele ser un string (base64) o un dict
        # Extraer los bytes
        import base64
        import json
        
        img_bytes = None
        
        # Intentar parsear si es un string JSON
        if isinstance(screenshot_result, str):
            try:
                # Si el adaptador LangChain devuelve el JSON crudo del MCP
                parsed = json.loads(screenshot_result)
                if isinstance(parsed, list) and len(parsed) > 0:
                    # Formato MCP: [{"type": "image", "data": "base64..."}]
                    for item in parsed:
                        if isinstance(item, dict) and item.get("type") == "image":
                            img_bytes = base64.b64decode(item.get("data", ""))
                            break
            except json.JSONDecodeError:
                # Fallback: intentar decodificar el string directamente como base64
                b64_data = screenshot_result
                if "," in b64_data:
                    b64_data = b64_data.split(",")[1]
                try:
                    img_bytes = base64.b64decode(b64_data)
                except:
                    pass
        elif isinstance(screenshot_result, list):
            # Si el adaptador ya parseó la respuesta
            for item in screenshot_result:
                if isinstance(item, dict) and item.get("type") == "image":
                    img_bytes = base64.b64decode(item.get("data", ""))
                    break
        elif hasattr(screenshot_result, "content"):
            # Objeto de mensaje
            pass
            
        if not img_bytes:
            return {
                "estado": "error",
                "error": "No se pudo extraer la imagen del resultado de screenshot",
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
