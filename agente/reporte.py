import os
from datetime import datetime
from docx import Document
from docx.shared import Inches, Pt, RGBColor
from docx.enum.text import WD_ALIGN_PARAGRAPH
import io
from typing import List, Dict, Any

def generar_reporte(sitios_procesados: List[Dict[str, Any]], cfg: Any) -> str:
    """
    Genera un reporte en Word con los sitios procesados.
    """
    doc = Document()
    
    # Configurar tamaño de página a Carta (Letter)
    for section in doc.sections:
        section.page_width = Inches(8.5)
        section.page_height = Inches(11.0)
        section.left_margin = Inches(1.0)
        section.right_margin = Inches(1.0)
        section.top_margin = Inches(1.0)
        section.bottom_margin = Inches(1.0)
        
    # Portada
    titulo = doc.add_heading(cfg.title, 0)
    titulo.alignment = WD_ALIGN_PARAGRAPH.CENTER
    
    doc.add_paragraph()
    fecha_generacion = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    p_fecha = doc.add_paragraph(f"Generado el: {fecha_generacion}")
    p_fecha.alignment = WD_ALIGN_PARAGRAPH.CENTER
    
    total = len(sitios_procesados)
    con_captura = sum(1 for s in sitios_procesados if s.get("estado") == "ok")
    con_error = total - con_captura
    
    doc.add_paragraph()
    p_resumen = doc.add_paragraph(f"Resumen: {total} sitios · {con_captura} con captura · {con_error} con error")
    p_resumen.alignment = WD_ALIGN_PARAGRAPH.CENTER
    
    doc.add_page_break()
    
    # Secciones por sitio
    for sitio in sitios_procesados:
        nombre = sitio.get("nombre") or sitio.get("url")
        url = sitio.get("url", "")
        estado = sitio.get("estado", "error")
        hora = sitio.get("hora", datetime.now()).strftime("%H:%M:%S")
        error_msg = sitio.get("error")
        imagenes = sitio.get("imagenes", [])
        pasos = sitio.get("pasos")
        
        # Encabezado del sitio
        doc.add_heading(nombre, level=1)
        
        # Metadatos
        p_meta = doc.add_paragraph()
        p_meta.add_run(f"URL: {url}\n").bold = True
        p_meta.add_run(f"Estado: {estado.upper()} | Hora: {hora}")
        
        if estado == "error" and error_msg:
            p_err = doc.add_paragraph()
            run_err = p_err.add_run(f"Error: {error_msg}")
            run_err.font.color.rgb = RGBColor(255, 0, 0)
            run_err.bold = True
            
        if pasos:
            doc.add_heading("Pasos ejecutados:", level=3)
            for paso in pasos:
                doc.add_paragraph(paso, style='List Bullet')
                
        # Imágenes
        if imagenes:
            for img_bytes in imagenes:
                try:
                    img_stream = io.BytesIO(img_bytes)
                    doc.add_picture(img_stream, width=Inches(6.5))
                except Exception as e:
                    p_img_err = doc.add_paragraph(f"No se pudo insertar una imagen: {str(e)}")
                    p_img_err.runs[0].font.color.rgb = RGBColor(255, 0, 0)
                    
        doc.add_page_break()
        
    # Guardar documento
    os.makedirs(cfg.outdir, exist_ok=True)
    nombre_archivo = f"reporte_{datetime.now().strftime('%Y%m%d_%H%M%S')}.docx"
    ruta_salida = os.path.join(cfg.outdir, nombre_archivo)
    doc.save(ruta_salida)
    
    return ruta_salida
