from langchain_mcp_adapters.client import MultiServerMCPClient
from langchain_openai import ChatOpenAI
import logging

logger = logging.getLogger(__name__)

SYSTEM_PROMPT = (
    "Eres un agente que navega sitios web para capturar una vista específica.\n"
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
    "- No inventes URLs; parte de la URL dada. Si algo falla, reporta el motivo."
)

def obtener_cliente_y_modelo(cfg):
    """
    Devuelve el cliente MCP y el modelo LLM.
    """
    logger.info(f"Conectando a MCP Playwright en {cfg.mcp_url} usando {cfg.mcp_transport}")
    
    client = MultiServerMCPClient({
        "playwright": {
            "url": cfg.mcp_url,
            "transport": cfg.mcp_transport,
        }
    })
    
    modelo = ChatOpenAI(model=cfg.openai_model, temperature=0, api_key=cfg.openai_api_key)
    
    return client, modelo
