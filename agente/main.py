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
from agente.db_tools import get_database_schema, execute_sql_query, cleanup_database_connection
from mcp.shared.exceptions import McpError
from agente.reporte import generar_reporte

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s [%(levelname)s] %(name)s - %(message)s'
)
logger = logging.getLogger(__name__)

from langchain_core.tools import StructuredTool

import re

async def procesar_sitio_con_agente(sitio, agente, tools) -> dict:
    """
    Procesa un sitio usando el agente LLM.
    """
    import os
    url = sitio["url"]
    instruccion = sitio["instruccion"]
    cred_ref = sitio.get("cred_ref")
    consulta_sql = sitio.get("consulta_sql", "")
    validar_bd = sitio.get("validar_bd", "no").lower() == "si"
    
    slug = re.sub(r'[^a-zA-Z0-9]', '_', sitio.get("nombre", "sitio").lower())
    filename = f"{slug}.png"
    
    if cfg.debug_snapshot.lower() == "si":
        logger.info("Modo debug: capturando snapshot inicial...")
        try:
            navigate_tool = next(t for t in tools if t.name == "browser_navigate")
            snapshot_tool = next(t for t in tools if t.name == "browser_snapshot")
            screenshot_tool = next(t for t in tools if t.name == "browser_take_screenshot")
            
            await navigate_tool.ainvoke({"url": url})
            await asyncio.sleep(3)
            
            snap_res = await snapshot_tool.ainvoke({})
            await screenshot_tool.ainvoke({"type": "png", "scale": "css", "filename": f"debug_{filename}"})
            
            debug_dir = f"./data/debug/{sitio['nombre'].replace(' ', '_')}"
            os.makedirs(debug_dir, exist_ok=True)
            
            with open(f"{debug_dir}/snapshot.txt", "w", encoding="utf-8") as f:
                f.write(str(snap_res))
            
            debug_captura_path = f"{cfg.outdir_capturas}/debug_{filename}"
            if os.path.exists(debug_captura_path):
                with open(debug_captura_path, "rb") as src, open(f"{debug_dir}/screenshot.png", "wb") as dst:
                    dst.write(src.read())
                    
        except Exception as e:
            logger.error(f"Error en debug_snapshot: {e}")
    
    tarea = f"Ve a {url}. {instruccion}\nIMPORTANTE: Al tomar la captura final con browser_take_screenshot, debes usar EXACTAMENTE este filename: '{filename}'"
    
    if cred_ref:
        cred = resolver(cred_ref, cfg.secrets_file)
        if cred:
            tarea += f" Usa estas credenciales para iniciar sesión — usuario: {cred['usuario']}, contraseña: {cred['password']}."
        else:
            logger.warning(f"No se pudieron resolver las credenciales para {cred_ref}")
    
    # Agregar instrucción de validación de BD si está habilitada
    if validar_bd and consulta_sql and cfg.db_enabled.lower() == "si":
        # Detectar si es SQL explícito o lenguaje natural
        es_sql_explícito = consulta_sql.strip().upper().startswith(("SELECT", "INSERT", "UPDATE", "DELETE"))
        
        if es_sql_explícito:
            # Consulta SQL explícita
            tarea += f"\n\nDESPUÉS de completar la acción anterior, VALIDA los datos en la base de datos ejecutando esta consulta SQL:\n{consulta_sql}\n\nCompara los datos del portal con los resultados de la BD y reporta si coinciden."
        else:
            # Consulta en lenguaje natural
            tarea += f"\n\nDESPUÉS de completar la acción anterior, VALIDA los datos en la base de datos según esta instrucción:\n{consulta_sql}\n\nInterpreta la instrucción, ejecuta la consulta SQL apropiada en la BD, compara los datos del portal con los resultados, y reporta si coinciden."
            
    logger.info(f"Invocando agente para {url}...")
    
    try:
        # ainvoke de LangGraph / DeepAgents
        resultado = await asyncio.wait_for(
            agente.ainvoke({"messages": [{"role": "user", "content": tarea}]}),
            timeout=cfg.timeout_sitio
        )
        
        mensajes = resultado.get("messages", [])
        
        captura_path = f"{cfg.outdir_capturas}/{filename}"
        if os.path.exists(captura_path):
            with open(captura_path, "rb") as f:
                imagenes = [f.read()]
            estado = "ok"
            error_msg = None
        else:
            imagenes = []
            estado = "error"
            error_msg = f"El agente terminó pero no se encontró la captura en {captura_path}."
        
        # Extraer los pasos del agente (los mensajes del asistente)
        pasos = []
        for m in mensajes:
            if getattr(m, "type", "") == "ai" and getattr(m, "content", ""):
                if isinstance(m.content, str):
                    pasos.append(m.content)
                    #pasos.append(m.content[:200] + "..." if len(m.content) > 200 else m.content)
                    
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
                    
                    # Agregar tools de BD si está habilitada
                    if cfg.db_enabled.lower() == "si":
                        tools.extend([get_database_schema, execute_sql_query])
                        logger.info("Tools de BD agregadas al agente")
                    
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
    
    # Limpiar conexión a BD
    await cleanup_database_connection()

if __name__ == "__main__":
    asyncio.run(main())
