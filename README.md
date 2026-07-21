# Agente de Capturas Web

Servicio automatizado que lee una lista de sitios desde un archivo Excel (`sitios.xlsx`), utiliza un **Agente de IA** para navegar y realizar acciones especificadas en lenguaje natural, toma capturas de pantalla, y genera un reporte en formato Word (`.docx`).

## Características

- **Ruta Híbrida**: Si se proporciona una instrucción, el Agente LLM (DeepAgents + LangChain) la ejecutará. Si no, se realizará una captura determinista rápida.
- **Dockerizado**: Todo se ejecuta en contenedores (Playwright MCP + Agente Python), sin necesidad de instalar navegadores localmente.
- **Gestión de Secretos**: Soporte para resolver credenciales desde un archivo seguro de solo lectura sin exponer contraseñas en el Excel.

## Requisitos

- Docker y Docker Compose
- Una API Key de OpenAI

## Estructura de Datos

### 1. Excel de Entrada (`data/sitios.xlsx`)

Debe contener una hoja con los siguientes encabezados (fila 1):

- `URL` (Obligatorio)
- `Nombre` (Opcional)
- `Instruccion` (Opcional): Pasos para el agente. Si está vacío, se usa la ruta determinista.
- `CredRef` (Opcional): Referencia a una credencial en el archivo de secretos.
- `PantallaCompleta` (Opcional): `si` o `no`.
- `EsperaSegundos` (Opcional): Segundos a esperar antes de capturar (por defecto 2).

### 2. Archivo de Secretos (`secrets/credenciales.json`)

Crea un directorio `secrets` en la raíz del proyecto y añade un archivo `credenciales.json` con este formato:

```json
{
  "portal_a": {
    "usuario": "admin",
    "password": "supersecretpassword"
  }
}
```

## Configuración

1. Copia el archivo `.env.example` a `.env`:
   ```bash
   cp .env.example .env
   ```
2. Edita `.env` y añade tu `OPENAI_API_KEY`.
3. (Opcional) Ajusta los parámetros como `TIMEOUT_SITIO` o `MAX_PASOS`.

## Ejecución

### Construir las imágenes

```bash
docker compose build
```

### Ejecución Manual

Para ejecutar el agente una vez y generar el reporte:

```bash
docker compose run --rm agente
```

El reporte `.docx` se generará en el directorio `data/reportes/`.

### Docker isolated

```bash
docker run -d \
  --name playwright-mcp \
  -p 8931:8931 \
  --ipc=host \
  --security-opt seccomp=unconfined \
  -e HOST=0.0.0.0 \
  mcr.microsoft.com/playwright:jammy \
  bash -c "npm install -g @playwright/mcp@latest && npx @playwright/mcp install-browser firefox && npx @playwright/mcp --port 8931 --host 0.0.0.0 --headless --browser firefox"
```

```bash
docker run -d \
  --name playwright-mcp \
  -p 8931:8931 \
  --ipc=host \
  --security-opt seccomp=unconfined \
  --env-file .env \
  -v "$(pwd)/data/capturas:/data/capturas" \
  mcr.microsoft.com/playwright:jammy \
  bash -c 'npm install -g @playwright/mcp@latest && npx @playwright/mcp install-browser firefox && npx @playwright/mcp --port 8931 --host 0.0.0.0 --browser firefox --snapshot-mode ${SNAPSHOT_MODE:-full} $( [ "$HEADLESS" = "si" ] && echo "--headless" || echo "" ) --output-dir /data/capturas --image-responses omit'
```

### Ejecución Programada (Cron)

Puedes añadir una tarea cron en tu host para ejecutarlo periódicamente:

```bash
0 8 * * * cd /ruta/al/proyecto/capturas-agente && docker compose run --rm agente >> /var/log/capturas.log 2>&1
```

## Notas Adicionales

- **Permisos de Archivos**: Si los reportes generados pertenecen a `root`, puedes descomentar la línea `user: "1000:1000"` en el `docker-compose.yml` y ajustarla a tu UID/GID.
- **Playwright MCP**: El servicio `playwright-mcp` mantiene el contexto del navegador abierto y expone las herramientas a través del protocolo MCP para que el agente pueda interactuar con la web.
