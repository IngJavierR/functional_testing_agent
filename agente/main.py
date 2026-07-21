import asyncio
import logging
from datetime import datetime
import base64
import json

from agente.config import cfg
from agente.excel import leer_sitios
from agente.credenciales import resolver
from agente.navegador import obtener_cliente_y_modelo, SYSTEM_PROMPT
from deepagents import create_deep_agent
from langchain_mcp_adapters.tools import load_mcp_tools
from agente.determinista import ejecutar_determinista
from mcp.shared.exceptions import McpError
from agente.reporte import generar_reporte

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s [%(levelname)s] %(name)s - %(message)s'
)
logger = logging.getLogger(__name__)

from langchain_core.tools import StructuredTool

import re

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
                # Si el contenido es un error de "Tool result too large", extraemos la base64 con regex
                if "Tool result too large" in content:
                    match = re.search(r'"base64":\s*"([^"]*)', content)
                    if match:
                        b64_str = match.group(1)
                        # Limpiar caracteres raros que pueda haber metido el truncado
                        b64_str = re.sub(r'[^A-Za-z0-9+/=]', '', b64_str)
                        # Añadir padding si es necesario
                        padding = len(b64_str) % 4
                        if padding:
                            b64_str += "=" * (4 - padding)
                        try:
                            imagenes.append(base64.b64decode(b64_str))
                        except Exception as e:
                            logger.error(f"Error decodificando imagen truncada: {e}")
                else:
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

async def procesar_sitio_con_agente(sitio, agente, tools) -> dict:
    """
    Procesa un sitio usando el agente LLM.
    """
    url = sitio["url"]
    instruccion = sitio["instruccion"]
    cred_ref = sitio.get("cred_ref")
    
    if cfg.debug_snapshot.lower() == "si":
        logger.info("Modo debug: capturando snapshot inicial...")
        try:
            import os
            navigate_tool = next(t for t in tools if t.name == "browser_navigate")
            snapshot_tool = next(t for t in tools if t.name == "browser_snapshot")
            screenshot_tool = next(t for t in tools if t.name == "browser_take_screenshot")
            
            await navigate_tool.ainvoke({"url": url})
            await asyncio.sleep(3)
            
            snap_res = await snapshot_tool.ainvoke({})
            screen_res = await screenshot_tool.ainvoke({"type": "png", "scale": "css"})
            
            debug_dir = f"./data/debug/{sitio['nombre'].replace(' ', '_')}"
            os.makedirs(debug_dir, exist_ok=True)
            
            with open(f"{debug_dir}/snapshot.txt", "w", encoding="utf-8") as f:
                f.write(str(snap_res))
            
            img_data = None
            if isinstance(screen_res, list):
                for item in screen_res:
                    if isinstance(item, dict):
                        if "base64" in item:
                            img_data = item["base64"]
                        elif "data" in item:
                            img_data = item["data"]
            
            if img_data:
                with open(f"{debug_dir}/screenshot.png", "wb") as f:
                    f.write(base64.b64decode(img_data))
                    
        except Exception as e:
            logger.error(f"Error en debug_snapshot: {e}")
    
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
        
    sitios_procesados = []
    
    for sitio in sitios:
        url = sitio["url"]
        nombre = sitio["nombre"]
        instruccion = sitio.get("instruccion")
        
        logger.info(f"Procesando: {nombre} ({url})")
        
        # Lógica de reintento por sesión terminada
        max_intentos = 2
        for intento in range(1, max_intentos + 1):
            client = None
            try:
                client, modelo = obtener_cliente_y_modelo(cfg)
                
                async with client.session("playwright") as session:
                    tools = await load_mcp_tools(session)
                    
                    # Parchear browser_take_screenshot para evitar que envíe el image_url al LLM (evita error 400 de OpenAI)
                    for i, t in enumerate(tools):
                        if t.name == "browser_take_screenshot":
                            original_arun = t.coroutine
                            
                            async def patched_arun(*args, **kwargs):
                                res = await original_arun(*args, **kwargs)
                                if isinstance(res, tuple):
                                    res = res[0]
                                if isinstance(res, list):
                                    import json
                                    return json.dumps(res), None
                                return res, None
                            
                            tools[i] = StructuredTool(
                                name=t.name,
                                description=t.description,
                                args_schema=t.args_schema,
                                func=t.func,
                                coroutine=patched_arun,
                                response_format="content_and_artifact"
                            )
                    
                    agente = create_deep_agent(model=modelo, tools=tools, system_prompt=SYSTEM_PROMPT)
                    
                    # Aislar sesiones navegando a about:blank
                    try:
                        navigate_tool = next(t for t in tools if t.name == "browser_navigate")
                        await navigate_tool.ainvoke({"url": "about:blank"})
                    except StopIteration:
                        pass
                    
                    if not instruccion:
                        logger.info("Ruta determinista (sin instrucción)")
                        resultado = await ejecutar_determinista(sitio, tools)
                    else:
                        logger.info("Ruta agente (con instrucción)")
                        resultado = await procesar_sitio_con_agente(sitio, agente, tools)
                        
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
                    break # Éxito, salir del bucle de reintentos
            except McpError as e:
                if "Session terminated" in str(e) and intento < max_intentos:
                    logger.warning(f"Sesión MCP terminada inesperadamente en intento {intento}. Reintentando...")
                    await asyncio.sleep(2)
                    continue
                else:
                    logger.error(f"Error MCP irrecuperable: {e}")
                    sitios_procesados.append({
                        "nombre": nombre,
                        "url": url,
                        "estado": "error",
                        "imagenes": [],
                        "pasos": [f"Error de sesión MCP: {e}"],
                        "error": str(e),
                        "hora": datetime.now()
                    })
                    break
            except Exception as e:
                logger.error(f"Error inesperado al procesar sitio: {e}")
                sitios_procesados.append({
                    "nombre": nombre,
                    "url": url,
                    "estado": "error",
                    "imagenes": [],
                    "pasos": [f"Error inesperado: {e}"],
                    "error": str(e),
                    "hora": datetime.now()
                })
                break
        
    # Generar reporte
    logger.info("Generando reporte Word...")
    ruta_reporte = generar_reporte(sitios_procesados, cfg)
    logger.info(f"Reporte generado exitosamente en: {ruta_reporte}")

if __name__ == "__main__":
    asyncio.run(main())
