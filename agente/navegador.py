from langchain_mcp_adapters.client import MultiServerMCPClient
from langchain_openai import ChatOpenAI
from deepagents import create_deep_agent
import logging

logger = logging.getLogger(__name__)

async def construir_agente(cfg):
    """
    Construye y devuelve el agente DeepAgents y el cliente MCP.
    """
    logger.info(f"Conectando a MCP Playwright en {cfg.mcp_url} usando {cfg.mcp_transport}")
    
    # En la versión actual, langchain-mcp-adapters usa transport_kwargs o simplemente el dict
    client = MultiServerMCPClient({
        "playwright": {
            "url": cfg.mcp_url,
            "transport": cfg.mcp_transport,
        }
    })
    
    # Inicializar el cliente (puede requerir connect según la versión)
    # Algunas versiones de MultiServerMCPClient manejan la conexión en get_tools
    tools = await client.get_tools()
    
    logger.info(f"Herramientas MCP obtenidas: {[t.name for t in tools]}")

    modelo = ChatOpenAI(model=cfg.openai_model, temperature=0, api_key=cfg.openai_api_key)

    agente = create_deep_agent(
        model=modelo,
        tools=tools,
        system_prompt=(
            "Eres un agente que navega sitios web para capturar una vista específica. "
            "Sigue la instrucción del usuario paso a paso: acepta cookies si aparecen, "
            "inicia sesión cuando se te den credenciales, y navega hasta la vista objetivo. "
            "Cuando llegues, toma una captura con la herramienta de screenshot. "
            "No inventes URLs; parte de la URL dada. Si algo falla, reporta el motivo. "
            "Asegúrate de ejecutar la herramienta de captura de pantalla (screenshot) como paso final "
            "y devolver el resultado."
        ),
    )
    
    return agente, client
