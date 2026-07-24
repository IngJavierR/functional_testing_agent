import openpyxl
from typing import List, Dict, Any

def leer_sitios(ruta_excel: str) -> List[Dict[str, Any]]:
    """
    Lee el archivo Excel y devuelve una lista de diccionarios.
    Ignora las filas que no tengan URL.
    Si la URL no tiene http(s)://, se le añade https://.
    
    Columnas soportadas:
    - url (obligatorio)
    - nombre (opcional)
    - instruccion (opcional)
    - credref (opcional)
    - pantallacompleta (opcional)
    - esperasegundos (opcional)
    - consultasql (opcional) - Consulta SQL EXPLÍCITA o en LENGUAJE NATURAL para validar datos en BD
      Ejemplos:
        SQL: "SELECT * FROM usuarios WHERE email = 'test@example.com'"
        Natural: "Valida que el usuario se registró con nombre, edad y apellido"
    - validarbd (opcional) - "si" para ejecutar validación de BD
    """
    wb = openpyxl.load_workbook(ruta_excel, data_only=True)
    ws = wb.active

    sitios = []
    
    # Obtener encabezados
    encabezados = []
    for cell in ws[1]:
        val = str(cell.value).strip().lower() if cell.value else ""
        encabezados.append(val)
        
    for row in ws.iter_rows(min_row=2, values_only=True):
        fila = dict(zip(encabezados, row))
        
        url = fila.get("url")
        if not url:
            continue
            
        url = str(url).strip()
        if not url.startswith("http://") and not url.startswith("https://"):
            url = "https://" + url
            
        nombre = fila.get("nombre")
        nombre = str(nombre).strip() if nombre else url
        
        instruccion = fila.get("instruccion")
        instruccion = str(instruccion).strip() if instruccion else ""
        
        cred_ref = fila.get("credref")
        cred_ref = str(cred_ref).strip() if cred_ref else ""
        
        pantalla_completa = fila.get("pantallacompleta")
        pantalla_completa = str(pantalla_completa).strip().lower() if pantalla_completa else "si"
        
        espera = fila.get("esperasegundos")
        try:
            espera = int(espera) if espera else 2
        except ValueError:
            espera = 2
        
        # Nuevas columnas para BD
        consulta_sql = fila.get("consultasql")
        consulta_sql = str(consulta_sql).strip() if consulta_sql else ""
        
        validar_bd = fila.get("validarbd")
        validar_bd = str(validar_bd).strip().lower() if validar_bd else "no"
            
        sitios.append({
            "url": url,
            "nombre": nombre,
            "instruccion": instruccion,
            "cred_ref": cred_ref,
            "pantalla_completa": pantalla_completa,
            "espera_segundos": espera,
            "consulta_sql": consulta_sql,
            "validar_bd": validar_bd
        })
        
    return sitios

