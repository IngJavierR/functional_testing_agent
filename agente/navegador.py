from langchain_mcp_adapters.client import MultiServerMCPClient
from langchain_openai import ChatOpenAI
import logging
from agente.base_datos import crear_config_bd, construir_prompt_bd

logger = logging.getLogger(__name__)

SYSTEM_PROMPT = (
    "Eres un agente que navega sitios web para capturar vistas específicas y validar datos.\n"
    "REGLAS DE NAVEGACIÓN (obligatorias):\n"
    "- Antes de buscar o clickar CUALQUIER elemento, llama a `browser_snapshot`\n"
    "  para obtener el estado ACTUAL de la página y sus refs.\n"
    "- Después de cada navegación o click, vuelve a tomar `browser_snapshot`\n"
    "  antes del siguiente paso. Nunca reutilices un ref de un snapshot anterior.\n"
    "- Si un elemento no aparece, NO te rindas: espera con `browser_wait_for`\n"
    "  por un texto o selector visible de la vista objetivo, y vuelve a tomar\n"
    "  snapshot antes de reintentar.\n"
    "- Para localizar un elemento, usa la herramienta de búsqueda del snapshot\n"
    "  (`browser_find` por texto/regex) que devuelve el nodo y su ref, en vez de adivinar.\n"
    "- Acepta cookies y banners de consentimiento si aparecen antes de navegar.\n"
    "- Inicia sesión cuando se te den credenciales.\n"
    "- No inventes URLs; parte de la URL dada. Si algo falla, reporta el motivo.\n"
    + construir_prompt_bd()
)

def obtener_cliente_y_modelo(cfg):
    """
    Devuelve el cliente MCP y el modelo LLM.
    Carga Playwright MCP y, opcionalmente, Database MCP.
    """
    logger.info(f"Conectando a MCP Playwright en {cfg.mcp_url} usando {cfg.mcp_transport}")
    
    servers_config = {
        "playwright": {
            "url": cfg.mcp_url,
            "transport": cfg.mcp_transport,
        }
    }
    
    # Agregar MCP de BD si está habilitado
    db_config = crear_config_bd()
    if db_config:
        logger.info(f"Cargando MCP Toolbox para {db_config['type']} BD")
        servers_config["database"] = {
            "command": "mcp-toolbox-databases",
            "args": [
                "--type", db_config["type"],
                "--host", db_config["host"],
                "--port", str(db_config["port"]),
                "--database", db_config["database"],
                "--user", db_config["user"],
                "--password", db_config["password"],
            ]
        }
    
    client = MultiServerMCPClient(servers_config)
    modelo = ChatOpenAI(model=cfg.openai_model, temperature=0, api_key=cfg.openai_api_key)
    
    return client, modelo

