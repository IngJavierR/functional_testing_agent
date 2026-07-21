from pydantic_settings import BaseSettings
from pydantic import Field
from typing import Optional

class Settings(BaseSettings):
    openai_api_key: str = Field(default="", alias="OPENAI_API_KEY")
    openai_model: str = Field(default="gpt-4o", alias="OPENAI_MODEL")
    mcp_url: str = Field(default="http://playwright-mcp:8931/mcp", alias="MCP_URL")
    mcp_transport: str = Field(default="streamable_http", alias="MCP_TRANSPORT")
    input_file: str = Field(default="/data/sitios.xlsx", alias="INPUT")
    outdir: str = Field(default="/data/reportes", alias="OUTDIR")
    outdir_capturas: str = Field(default="/data/capturas", alias="OUTDIR_CAPTURAS")
    secrets_file: str = Field(default="/secrets/credenciales.json", alias="SECRETS")
    title: str = Field(default="Reporte de capturas de sitios web", alias="TITLE")
    max_pasos: int = Field(default=25, alias="MAX_PASOS")
    timeout_sitio: int = Field(default=180, alias="TIMEOUT_SITIO")
    fullpage: str = Field(default="si", alias="FULLPAGE")
    snapshot_mode: str = Field(default="full", alias="SNAPSHOT_MODE")
    headless: str = Field(default="si", alias="HEADLESS")
    debug_snapshot: str = Field(default="no", alias="DEBUG_SNAPSHOT")

    class Config:
        env_file = ".env"
        env_file_encoding = "utf-8"

cfg = Settings()
