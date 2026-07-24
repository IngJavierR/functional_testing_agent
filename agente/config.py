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
    
    # Configuración de Base de Datos
    db_type: str = Field(default="postgresql", alias="DB_TYPE")  # postgresql, mysql, mongodb
    db_host: str = Field(default="localhost", alias="DB_HOST")
    db_port: int = Field(default=5432, alias="DB_PORT")
    db_name: str = Field(default="", alias="DB_NAME")
    db_user: str = Field(default="", alias="DB_USER")
    db_password: str = Field(default="", alias="DB_PASSWORD")
    db_enabled: str = Field(default="no", alias="DB_ENABLED")  # "si" para habilitar
    
    # Herramientas de BD (escritura)
    db_allow_insert: str = Field(default="no", alias="DB_ALLOW_INSERT")  # "si" para permitir INSERT
    db_allow_update: str = Field(default="no", alias="DB_ALLOW_UPDATE")  # "si" para permitir UPDATE
    db_allow_delete: str = Field(default="no", alias="DB_ALLOW_DELETE")  # "si" para permitir DELETE
    # SELECT siempre está habilitado cuando DB_ENABLED=si

    class Config:
        env_file = ".env"
        env_file_encoding = "utf-8"

cfg = Settings()
