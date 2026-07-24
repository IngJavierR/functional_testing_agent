# Agente de Testing Funcional

Servicio automatizado que lee una lista de sitios desde un archivo Excel (`sitios.xlsx`), utiliza un **Agente de IA** para navegar y realizar acciones especificadas en lenguaje natural, toma capturas de pantalla, y genera un reporte en formato Word (`.docx`).

## Características

- **Ruta Híbrida**: Si se proporciona una instrucción, el Agente LLM (DeepAgents + LangChain) la ejecutará. Si no, se realizará una captura determinista rápida.
- **Dockerizado**: Todo se ejecuta en contenedores (Playwright MCP + Agente Python), sin necesidad de instalar navegadores localmente.
- **Gestión de Secretos**: Soporte para resolver credenciales desde un archivo seguro de solo lectura sin exponer contraseñas en el Excel.
- **🆕 Validación de Base de Datos**: El agente puede ejecutar consultas SQL para validar que los datos ingresados en un portal se guardaron correctamente en la BD.

## Requisitos

- Docker y Docker Compose
- Una API Key de OpenAI
- (Opcional) Una base de datos accesible (PostgreSQL, MySQL o MongoDB)

## Estructura de Datos

### 1. Excel de Entrada (`data/sitios.xlsx`)

Debe contener una hoja con los siguientes encabezados (fila 1):

- `URL` (Obligatorio)
- `Nombre` (Opcional)
- `Instruccion` (Opcional): Pasos para el agente. Si está vacío, se usa la ruta determinista.
- `CredRef` (Opcional): Referencia a una credencial en el archivo de secretos.
- `PantallaCompleta` (Opcional): `si` o `no`.
- `EsperaSegundos` (Opcional): Segundos a esperar antes de capturar (por defecto 2).
- **🆕 `ConsultaSQL` (Opcional)**: Instrucción de validación en BD. Soporta DOS formatos:
  - **SQL Explícito**: `SELECT * FROM usuarios WHERE email = 'test@example.com'`
  - **Lenguaje Natural**: `Valida que el usuario se registró con nombre, edad y apellido`
  - El agente interpretará automáticamente y ejecutará la consulta apropiada.
- **🆕 `ValidarBD` (Opcional)**: `si` o `no`. Si es `si`, el agente ejecutará la consulta SQL después de completar la acción en el portal.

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
3. (Opcional) Configura la conexión a BD si deseas usar validación de datos:
   ```env
   DB_ENABLED=si
   DB_TYPE=postgresql
   DB_HOST=tu-host-bd.com
   DB_PORT=5432
   DB_NAME=tu_base_datos
   DB_USER=tu_usuario
   DB_PASSWORD=tu_contraseña
   
   # Herramientas de escritura (opcionales, deshabilitadas por defecto)
   DB_ALLOW_INSERT=no   # Cambiar a "si" para permitir inserciones
   DB_ALLOW_UPDATE=no   # Cambiar a "si" para permitir actualizaciones
   DB_ALLOW_DELETE=no   # Cambiar a "si" para permitir eliminaciones
   # SELECT siempre está habilitado cuando DB_ENABLED=si
   ```
4. (Opcional) Ajusta otros parámetros como `TIMEOUT_SITIO` o `MAX_PASOS`.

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

## 🆕 Validación de Base de Datos

### Caso de Uso

Tu agente puede ahora:
1. Navegar a un portal y realizar acciones (e.g., registrar un usuario)
2. Interpretar y ejecutar consultas de validación (SQL o lenguaje natural)
3. Comparar los datos del portal con los de la BD
4. Reportar si la validación fue exitosa

### Dos Formas de Especificar Validaciones

#### 1️⃣ **Consulta SQL Explícita**
Cuando sabes exactamente qué consultar:

```
ConsultaSQL: SELECT * FROM usuarios WHERE email = 'test@example.com'
```

#### 2️⃣ **Lenguaje Natural** (RECOMENDADO)
Cuando quieres que el agente interprete y ejecute:

```
ConsultaSQL: Valida que el usuario se registró correctamente con nombre, edad y apellido
```

El agente automáticamente:
- Interpreta la instrucción
- Construye la consulta SQL apropiada
- Ejecuta en BD
- Compara resultados

### Ejemplos de Configuración en Excel

#### Ejemplo 1: SQL Explícito
| URL | Nombre | Instruccion | ConsultaSQL | ValidarBD |
|-----|--------|-------------|-------------|-----------|
| https://portal.example.com/register | Registro Usuario | Registra nuevo usuario test@example.com | SELECT * FROM usuarios WHERE email = 'test@example.com' | si |

#### Ejemplo 2: Lenguaje Natural
| URL | Nombre | Instruccion | ConsultaSQL | ValidarBD |
|-----|--------|-------------|-------------|-----------|
| https://portal.example.com/register | Registro Usuario | Registra nuevo usuario con email test@example.com, nombre Juan y edad 30 | Valida que el usuario se creó con email, nombre y edad correctos | si |

#### Ejemplo 3: Validación de Múltiples Campos
| URL | Nombre | Instruccion | ConsultaSQL | ValidarBD |
|-----|--------|-------------|-------------|-----------|
| https://portal.example.com/profile | Actualizar Perfil | Actualiza el email a newemail@example.com | Verifica que el email se actualizó correctamente en la tabla de usuarios | si |

### Requisitos de BD

- **PostgreSQL 10+**
- **MySQL 5.7+**
- **MongoDB 4.0+**

Asegúrate de que la BD sea accesible desde el contenedor Docker y que las credenciales sean correctas.

### Permisos de Herramientas de BD

Por defecto, el agente solo tiene acceso a **consultas de lectura (SELECT)**. Las herramientas de escritura están deshabilitadas por seguridad:

| Herramienta | Habilitada por Defecto | Variable de Entorno | Descripción |
|------------|----------------------|-------------------|------------|
| **SELECT** | ✅ Sí | - | Consultas de lectura (siempre habilitada) |
| **INSERT** | ❌ No | `DB_ALLOW_INSERT` | Inserciones de datos |
| **UPDATE** | ❌ No | `DB_ALLOW_UPDATE` | Actualizaciones de datos |
| **DELETE** | ❌ No | `DB_ALLOW_DELETE` | Eliminaciones de datos |

Para habilitar herramientas de escritura, configura en `.env`:

```env
DB_ALLOW_INSERT=si   # Permitir inserciones
DB_ALLOW_UPDATE=si   # Permitir actualizaciones
DB_ALLOW_DELETE=si   # Permitir eliminaciones
```

⚠️ **Nota de Seguridad**: Solo habilita estas herramientas si es necesario. El agente solo ejecutará estas operaciones si las instrucciones lo requieren explícitamente.

## Notas Adicionales

- **Playwright MCP**: El servicio `playwright-mcp` mantiene el contexto del navegador abierto y expone las herramientas a través del protocolo MCP para que el agente pueda interactuar con la web.
- **MCP Toolbox for Databases**: Cuando `DB_ENABLED=si`, el agente carga automáticamente las herramientas de BD (solo lectura por defecto).
- **Interpretación Inteligente**: El agente puede interpretar instrucciones en lenguaje natural para validaciones complejas, permitiendo un testing más flexible y legible.
- **Control de Permisos**: Las herramientas de escritura (INSERT, UPDATE, DELETE) deben habilitarse explícitamente por razones de seguridad.

