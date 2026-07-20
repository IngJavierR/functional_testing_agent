import asyncio
import logging
from datetime import datetime
import base64
import json

from agente.config import cfg
from agente.excel import leer_sitios
from agente.credenciales import resolver
from agente.navegador import construir_agente
from agente.determinista import ejecutar_determinista
from agente.reporte import generar_reporte

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s [%(levelname)s] %(name)s - %(message)s'
)
logger = logging.getLogger(__name__)

def extraer_imagenes_de_mensajes(messages) -> list[bytes]:
    """
    Extrae las imágenes de los mensajes del agente.
    Busca en los ToolMessages que provienen de la herramienta de screenshot.
    """
    imagenes = []
    for msg in messages:
        # Los mensajes de herramienta en LangChain suelen ser ToolMessage
        if getattr(msg, "name", None) and "screenshot" in msg.name.lower() and hasattr(msg, "content"):
            content = msg.content
            # Intentar parsear el contenido
            if isinstance(content, str):
                try:
                    parsed = json.loads(content)
                    if isinstance(parsed, list):
                        for item in parsed:
                            if isinstance(item, dict) and item.get("type") == "image":
                                imagenes.append(base64.b64decode(item.get("data", "")))
                except json.JSONDecodeError:
                    pass
            elif isinstance(content, list):
                for item in content:
                    if isinstance(item, dict) and item.get("type") == "image":
                        imagenes.append(base64.b64decode(item.get("data", "")))
    return imagenes

async def procesar_sitio_con_agente(sitio, agente) -> dict:
    """
    Procesa un sitio usando el agente LLM.
    """
    url = sitio["url"]
    instruccion = sitio["instruccion"]
    cred_ref = sitio.get("cred_ref")
    
    tarea = f"Ve a {url}. {instruccion}"
    
    if cred_ref:
        cred = resolver(cred_ref, cfg.secrets_file)
        if cred:
            tarea += f" Usa estas credenciales para iniciar sesión — usuario: {cred['usuario']}, contraseña: {cred['password']}."
        else:
            logger.warning(f"No se pudieron resolver las credenciales para {cred_ref}")
            
    logger.info(f"Invocando agente para {url}...")
    
    try:
        # ainvoke de LangGraph / DeepAgents
        resultado = await asyncio.wait_for(
            agente.ainvoke({"messages": [{"role": "user", "content": tarea}]}),
            timeout=cfg.timeout_sitio
        )
        
        mensajes = resultado.get("messages", [])
        imagenes = extraer_imagenes_de_mensajes(mensajes)
        
        estado = "ok" if imagenes else "error"
        error_msg = None if imagenes else "El agente terminó pero no se encontraron capturas."
        
        # Extraer los pasos del agente (los mensajes del asistente)
        pasos = []
        for m in mensajes:
            if getattr(m, "type", "") == "ai" and getattr(m, "content", ""):
                if isinstance(m.content, str):
                    pasos.append(m.content[:200] + "..." if len(m.content) > 200 else m.content)
                    
        return {
            "estado": estado,
            "error": error_msg,
            "imagenes": imagenes,
            "pasos": pasos
        }
        
    except asyncio.TimeoutError:
        logger.error(f"Timeout al procesar {url} con agente")
        return {
            "estado": "error",
            "error": f"Timeout después de {cfg.timeout_sitio} segundos",
            "imagenes": [],
            "pasos": ["Timeout excedido"]
        }
    except Exception as e:
        logger.error(f"Error al procesar {url} con agente: {e}")
        return {
            "estado": "error",
            "error": str(e),
            "imagenes": [],
            "pasos": [f"Error de ejecución: {e}"]
        }

async def main():
    logger.info("Iniciando orquestador de capturas...")
    
    sitios = leer_sitios(cfg.input_file)
    logger.info(f"Se encontraron {len(sitios)} sitios para procesar.")
    
    if not sitios:
        logger.warning("No hay sitios para procesar. Saliendo.")
        return
        
    agente, mcp_client = await construir_agente(cfg)
    tools = await mcp_client.get_tools()
    
    sitios_procesados = []
    
    for sitio in sitios:
        url = sitio["url"]
        nombre = sitio["nombre"]
        instruccion = sitio.get("instruccion")
        
        logger.info(f"Procesando: {nombre} ({url})")
        
        # Reiniciar contexto del navegador entre sitios
        # El MCP de playwright no tiene un "reset" explícito en las tools estándar,
        # pero podemos intentar cerrar pestañas o simplemente navegar.
        # Si el servidor MCP soporta reinicio de sesión, se debería llamar aquí.
        
        if not instruccion:
            logger.info("Ruta determinista (sin instrucción)")
            resultado = await ejecutar_determinista(sitio, tools)
        else:
            logger.info("Ruta agente (con instrucción)")
            resultado = await procesar_sitio_con_agente(sitio, agente)
            
        sitio_resultado = {
            "nombre": nombre,
            "url": url,
            "estado": resultado["estado"],
            "imagenes": resultado["imagenes"],
            "pasos": resultado["pasos"],
            "error": resultado["error"],
            "hora": datetime.now()
        }
        
        sitios_procesados.append(sitio_resultado)
        
    # Generar reporte
    logger.info("Generando reporte Word...")
    ruta_reporte = generar_reporte(sitios_procesados, cfg)
    logger.info(f"Reporte generado exitosamente en: {ruta_reporte}")

if __name__ == "__main__":
    asyncio.run(main())
