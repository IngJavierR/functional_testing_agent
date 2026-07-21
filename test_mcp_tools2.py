import inspect
from langchain_mcp_adapters.client import MultiServerMCPClient
print(inspect.signature(MultiServerMCPClient.session))
