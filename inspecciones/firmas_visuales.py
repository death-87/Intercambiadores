"""Bloque final de responsables para PDF y Word."""
from io import BytesIO
from xml.sax.saxutils import escape
import hashlib

from PIL import Image, ImageOps
import streamlit as st

ROLES = ("Elaborado por · Inspector visual", "Ingeniero de operaciones", "Solicitante")
COLOR = "4D9824"


def cargar(nombres=None):
    estado = st.session_state
    estado["version_firmas_iv"] = estado.get("version_firmas_iv", 0) + 1
    for campo in ("ingeniero", "solicitante"):
        estado["iv_" + campo] = (nombres or {}).get(campo, "")


def imagen(archivo):
    if archivo.size > 5 * 1024**2:
        raise ValueError()
    with Image.open(BytesIO(archivo.getvalue())) as original:
        if original.width * original.height > 16000000:
            raise ValueError()
        foto = ImageOps.exif_transpose(original).convert("RGBA")
        foto.thumbnail((1000, 400))
        buf = BytesIO()
        foto.save(buf, "PNG")
        return buf.getvalue()


def panel(inspector, numero, tag):
    izquierda, derecha = st.columns(2)
    ingeniero = izquierda.text_input(ROLES[1], key="iv_ingeniero", max_chars=100).strip()
    solicitante = derecha.text_input(ROLES[2], key="iv_solicitante", max_chars=100).strip()
    nombres = {"ingeniero": ingeniero, "solicitante": solicitante}
    firmas = [None] * 3
    with st.expander("Firmas del informe (opcional)"):
        st.caption("Si dejas un espacio vacío, se podrá firmar a mano. Los nombres se guardan en el historial. "
                   "Las firmas adjuntas se incluyen en los documentos exportados y no se recuperan al volver a cargar el informe.")
        version = st.session_state.get("version_firmas_iv", 0)
        for i, (col, rol, nombre) in enumerate(zip(st.columns(3), ROLES, (inspector, ingeniero, solicitante))):
            with col:
                clave = hashlib.sha256(str((numero, tag, i, nombre, version)).encode()).hexdigest()
                entrada = st.file_uploader("Firma · " + rol, type=["png", "jpg", "jpeg"], key="iv_f_" + clave,
                                           disabled=not nombre, help="Primero completa el nombre. JPG o PNG de hasta 5 MB.")
                if entrada and nombre:
                    try:
                        firmas[i] = imagen(entrada)
                        st.image(firmas[i], width=150)
                    except Exception:
                        st.error("La firma no se pudo leer. Usa un PNG o JPG de hasta 5 MB y 16 megapíxeles.")
    return nombres, firmas


def medidas(datos):
    with Image.open(BytesIO(datos)) as im:
        ratio = min(116 / im.width, 31 / im.height)
        return im.width * ratio, im.height * ratio


def responsables(inspector, datos):
    return (inspector, datos.get("ingeniero", ""), datos.get("solicitante", ""))


def tabla_pdf(inspector, datos, firmas):
    from reportlab.platypus import Table, TableStyle, Paragraph, Image as Imagen
    from reportlab.lib.styles import ParagraphStyle
    from reportlab.lib import colors
    rol = ParagraphStyle("rol", fontName="Helvetica-Bold", fontSize=8, leading=10,
                         textColor=colors.white, alignment=1)
    normal = ParagraphStyle("nombre", fontName="Helvetica", fontSize=8, leading=10, alignment=1)
    casillas = []
    for img in firmas:
        if img:
            ancho, alto = medidas(img)
            casillas.append(Imagen(BytesIO(img), width=ancho, height=alto))
        else:
            casillas.append("Firma: _______________________")
    tabla = Table([[Paragraph(escape(x), rol) for x in ROLES],
                   [Paragraph(escape(x or "_______________________"), normal) for x in responsables(inspector, datos)],
                   casillas, ["Fecha: __________________"] * 3],
                  colWidths=[178]*3, minRowHeights=[20, 20, 40, 19], splitByRow=0)
    tabla.setStyle(TableStyle([("BACKGROUND", (0,0), (-1,0), colors.HexColor("#"+COLOR)),
                               ("GRID", (0,0), (-1,-1), .5, colors.HexColor("#B7C7B0")),
                               ("FONTSIZE", (0,0), (-1,-1), 8),
                               ("ALIGN", (0,0), (-1,-1), "CENTER"),
                               ("VALIGN", (0,0), (-1,-1), "MIDDLE")]))
    return tabla


def tabla_word(doc, inspector, datos, firmas):
    from docx.shared import Pt, RGBColor
    from docx.oxml import OxmlElement
    from docx.oxml.ns import qn
    from docx.enum.table import WD_TABLE_ALIGNMENT, WD_CELL_VERTICAL_ALIGNMENT
    tabla = doc.add_table(rows=4, cols=3)
    tabla.style = "Table Grid"
    tabla.alignment = WD_TABLE_ALIGNMENT.CENTER
    nombres = responsables(inspector, datos)
    for n, fila in enumerate(tabla.rows):
        fila.height = Pt((20, 20, 40, 19)[n])
        fila._tr.get_or_add_trPr().append(OxmlElement("w:cantSplit"))
        for i, celda in enumerate(fila.cells):
            celda.vertical_alignment = WD_CELL_VERTICAL_ALIGNMENT.CENTER
            p = celda.paragraphs[0]
            p.alignment = 1
            fmt = p.paragraph_format
            fmt.keep_with_next = n < 3
            fmt.space_before = fmt.space_after = Pt(0)
            fmt.line_spacing = 1.0
            if n == 2 and firmas[i]:
                w, h = medidas(firmas[i])
                p.add_run().add_picture(BytesIO(firmas[i]), width=Pt(w), height=Pt(h))
                continue
            texto = (ROLES[i], nombres[i] or "_______________________",
                     "Firma: ___________________", "Fecha: __________________")[n]
            run = p.add_run(texto)
            run.font.name = "Calibri"
            run.font.size = Pt(8)
            if n == 0:
                run.bold = True
                run.font.color.rgb = RGBColor(255,255,255)
                fondo = OxmlElement("w:shd")
                fondo.set(qn("w:fill"), COLOR)
                celda._tc.get_or_add_tcPr().append(fondo)
