"""Bloque final de responsables para PDF y Word."""
from io import BytesIO
from xml.sax.saxutils import escape
import hashlib

from PIL import Image, ImageOps
import streamlit as st

ROLES = ("Elaborado por · Inspector visual", "Ingeniero de operaciones", "Solicitante")
COLOR = "4D9824"


MM = 72 / 25.4


def ajuste(datos, i):
    def valor(campo, inicial, minimo, maximo):
        try:
            return max(minimo, min(maximo, int(datos.get(f"{campo}_{i}", inicial))))
        except (TypeError, ValueError):
            return inicial
    return valor("ancho", 52, 20, 85), valor("vertical", 0, -15, 15)


def cargar(nombres=None):
    estado = st.session_state
    estado["version_firmas_iv"] = estado.get("version_firmas_iv", 0) + 1
    for i in range(3):
        estado[f"iv_ancho_{i}"], estado[f"iv_vertical_{i}"] = ajuste(nombres or {}, i)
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
        st.caption("Si dejas un espacio vacío, se podrá firmar a mano. Los nombres y ajustes se guardan en el historial. "
                   "Las firmas adjuntas se incluyen en los documentos exportados y no se recuperan al volver a cargar el informe.")
        st.caption("Un ajuste vertical positivo sube la firma y uno negativo la baja. Puedes usar hasta 85 mm de ancho y 46 mm de alto. Las firmas grandes pueden cruzar las divisiones.")
        version = st.session_state.get("version_firmas_iv", 0)
        for i, (col, rol, nombre) in enumerate(zip(st.columns(3), ROLES, (inspector, ingeniero, solicitante))):
            with col:
                clave = hashlib.sha256(str((numero, tag, i, nombre, version)).encode()).hexdigest()
                entrada = st.file_uploader("Firma · " + rol, type=["png", "jpg", "jpeg"], key="iv_f_" + clave,
                                           disabled=not nombre, help="Primero completa el nombre. JPG o PNG de hasta 5 MB.")
                if entrada and nombre:
                    try:
                        firmas[i] = imagen(entrada)
                    except Exception:
                        st.error("La firma no se pudo leer. Usa un PNG o JPG de hasta 5 MB y 16 megapíxeles.")
                activo = firmas[i] is not None
                st.session_state.setdefault(f"iv_ancho_{i}", 52)
                st.session_state.setdefault(f"iv_vertical_{i}", 0)
                nombres[f"ancho_{i}"] = st.number_input("Ancho (mm)", 20, 85, step=1,
                    key=f"iv_ancho_{i}", disabled=not activo)
                nombres[f"vertical_{i}"] = st.number_input("Ajuste vertical (mm)", -15, 15, step=1,
                    key=f"iv_vertical_{i}", disabled=not activo)
                if activo:
                    w, h, y = medidas(firmas[i], nombres, i)
                    st.image(firmas[i], width=round(w / MM * 4))
                    st.caption(f"Tamaño de impresión {w/MM:.1f} × {h/MM:.1f} mm")
        if amplia(nombres, firmas):
            st.caption("Vista previa de las firmas en Word. El PDF tiene un poco más de ancho. "
                       "Si las firmas coinciden, la central se ubica más abajo.")
            st.image(franja(nombres, firmas, 174 * MM), width="stretch")
    return nombres, firmas


def medidas(imagen, datos, i):
    ancho, vertical = ajuste(datos, i)
    with Image.open(BytesIO(imagen)) as im:
        ratio = min(ancho / im.width, 46 / im.height) * MM
        return im.width * ratio, im.height * ratio, vertical * MM


def amplia(datos, firmas):
    return any(img and medidas(img, datos, i)[0] > 56 * MM + .001 for i, img in enumerate(firmas))


def posiciones(datos, firmas, ancho):
    # Centrar en la columna y desplazar hacia dentro únicamente al llegar al borde.
    cajas = []
    for i, img in enumerate(firmas):
        w, h, y = medidas(img, datos, i) if img else (22 * MM, MM, 0)
        x = min(ancho - w - MM, max(MM, ancho * (i + .5) / 3 - w / 2))
        cajas.append((x, w, h, y))
    x, w, h, y = cajas[1]
    izq = cajas[0][0] + cajas[0][1] + MM
    der = cajas[2][0] - w - MM
    if izq <= der:
        x = max(izq, min(der, x))
    cajas[1] = (x, w, h, y)
    # Separar las bandas sólo si las imágenes se pisan en ambos ejes.
    vecinos = [(c, d) for a, b, c, d in (cajas[0], cajas[2])
               if x < a + b + MM and a < x + w + MM]
    if any(abs(y-d) < (h+c)/2 + MM for c, d in vecinos):
        cajas[1] = (x, w, h, min(d - (h+c)/2 - MM for c, d in vecinos))
    arriba = max(16, max(h/2 + y for _, _, h, y in cajas))
    abajo = max(16, max(h/2 - y for _, _, h, y in cajas))
    return arriba + abajo + 8, [(x, arriba + 4 - y - h/2, w, h) for x,w,h,y in cajas]


def franja(datos, firmas, ancho):
    # Una sola imagen a 300 ppp evita que Word recorte las firmas al borde de una celda.
    from PIL import ImageDraw
    alto, cajas = posiciones(datos, firmas, ancho)
    def px(v):
        return round(v * 300 / 72)
    fondo = Image.new("RGB", (px(ancho), px(alto)), "white")
    dibujo = ImageDraw.Draw(fondo)
    for j in (1, 2):
        x = px(j * ancho / 3)
        dibujo.line((x, 0, x, fondo.height), fill="#B7C7B0", width=2)
    for img, (x, y, w, h) in zip(firmas, cajas):
        if img:
            with Image.open(BytesIO(img)) as original:
                marca = original.convert("RGBA").resize((px(w), px(h)), Image.Resampling.LANCZOS)
                fondo.paste(marca, (px(x), px(y)), marca)
        else:
            dibujo.line((px(x), px(y+h), px(x+w), px(y+h)), fill="#666666", width=2)
    buf = BytesIO()
    fondo.save(buf, "PNG")
    return buf.getvalue()


def extra(datos, firmas):
    if amplia(datos, firmas):
        return max(posiciones(datos, firmas, a * MM)[0] for a in (174, 187)) - 40
    alto = 40
    for i, img in enumerate(firmas):
        if img:
            _, h, y = medidas(img, datos, i)
            alto = max(alto, h + 2 * abs(y) + 8)
    return alto - 40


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
    margen = []
    grande = amplia(datos, firmas)
    if grande:
        ancho = 187 * MM
        alto = posiciones(datos, firmas, ancho)[0]
        casillas = [Imagen(BytesIO(franja(datos, firmas, ancho)), width=ancho, height=alto), "", ""]
        margen.append(("SPAN", (0,2), (2,2)))
        for lado in ("LEFT", "RIGHT", "TOP", "BOTTOM"):
            margen.append((lado + "PADDING", (0,2), (2,2), 0))
    for i, img in enumerate(() if grande else firmas):
        if img:
            ancho, alto, y = medidas(img, datos, i)
            margen.extend([("TOPPADDING", (i,2), (i,2), 4 + 2 * max(0, -y)),
                           ("BOTTOMPADDING", (i,2), (i,2), 4 + 2 * max(0, y))])
            casillas.append(Imagen(BytesIO(img), width=ancho, height=alto))
        else:
            casillas.append("Firma: _______________________")
    tabla = Table([[Paragraph(escape(x), rol) for x in ROLES],
                   [Paragraph(escape(x or "_______________________"), normal) for x in responsables(inspector, datos)],
                   casillas, ["Fecha: __________________"] * 3],
                  colWidths=[178]*3, minRowHeights=[20, 20, 40 + extra(datos, firmas), 19], splitByRow=0)
    tabla.setStyle(TableStyle(margen + [("BACKGROUND", (0,0), (-1,0), colors.HexColor("#"+COLOR)),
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
    tabla.autofit = False
    margenes = OxmlElement("w:tblCellMar")
    for lado in ("left", "right"):
        margen = OxmlElement("w:" + lado)
        margen.set(qn("w:w"), "50")
        margen.set(qn("w:type"), "dxa")
        margenes.append(margen)
    tabla._tbl.tblPr.append(margenes)
    alto = 40 + extra(datos, firmas)
    nombres = responsables(inspector, datos)
    for n, fila in enumerate(tabla.rows):
        fila.height = Pt((20, 20, alto, 19)[n])
        fila._tr.get_or_add_trPr().append(OxmlElement("w:cantSplit"))
        if n == 2 and amplia(datos, firmas):
            celda = fila.cells[0].merge(fila.cells[2])
            celda.vertical_alignment = WD_CELL_VERTICAL_ALIGNMENT.CENTER
            p = celda.paragraphs[0]
            p.alignment = 1
            fmt = p.paragraph_format
            fmt.keep_with_next = True
            fmt.space_before = fmt.space_after = Pt(0)
            fmt.left_indent = fmt.right_indent = Pt(-2)
            fmt.line_spacing = 1.0
            ancho = 174 * MM
            alto_img = posiciones(datos, firmas, ancho)[0]
            run = p.add_run()
            run.font.size = Pt(1)
            run.add_picture(BytesIO(franja(datos, firmas, ancho)), width=Pt(ancho), height=Pt(alto_img))
            continue
        for i, celda in enumerate(fila.cells):
            celda.vertical_alignment = WD_CELL_VERTICAL_ALIGNMENT.CENTER
            p = celda.paragraphs[0]
            p.alignment = 1
            fmt = p.paragraph_format
            fmt.keep_with_next = n < 3
            fmt.space_before = fmt.space_after = Pt(0)
            fmt.line_spacing = 1.0
            if n == 2 and firmas[i]:
                w, h, y = medidas(firmas[i], datos, i)
                fmt.space_before = Pt(2 * max(0, -y))
                fmt.space_after = Pt(2 * max(0, y))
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
