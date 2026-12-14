"""Exportación clásica. La tabla XML conserva solo la estructura de la plantilla."""
from copy import deepcopy
from io import BytesIO
from pathlib import Path
import re
from xml.sax.saxutils import escape

from . import distribucion_esquemas as esquemas, firmas_visuales

TITULO = "INFORME DE INSPECCIÓN VISUAL"
AZUL = "#4472C4"
AMARILLO = "#FFFFCC"


def nombre(datos, planta=""):
    def seguro(texto):
        return re.sub(r"[^\w-]+", "_", str(texto).strip()).strip("_")[:55] or "Varios"

    envio = datos["envio"]
    campos = (datos["num_informe"], datos["tag"], planta.strip() or datos["unidad"],
              envio["fecha_envio"].replace("/", ""))
    return "IV_" + "_".join(map(seguro, campos)) + "_Rev." + seguro(envio["revision_informe"])


def encabezado(d):
    return [
        ["N° de Inf.:", d["num_informe"], "OT:", d["ot"], "Fecha:", d["fecha"].strftime("%d-%m-%Y"),
         "Unidad:", d["unidad"]],
        ["TAG:", d["tag"], "Descripción:", d["descripcion"], "ACA:", d["aca"]],
        ["Motivo:", d["motivo"]],
        ["Alcance:", d["alcance"]],
    ]


def desarrollo(secciones):
    for n, seccion in secciones.items():
        if not seccion["subpuntos"]:
            continue
        titulo = str(seccion["titulo"]).capitalize().rstrip(":")
        lineas = [(f"{n}. {titulo}:", "")]
        for j, punto in enumerate(seccion["subpuntos"], 1):
            subtitulo = punto.get("titulo", "").strip()
            prefijo = f"{n}.{j} {subtitulo}".rstrip()
            texto = punto.get("contenido") or ""
            lineas.append((prefijo, ("\n" if subtitulo else " ") + texto))
        yield lineas


def bloques(fotos):
    for inicio in range(0, len(fotos), 6):
        pares = []
        for i in range(inicio, min(inicio + 6, len(fotos)), 2):
            par = []
            for n, (imagen, pie) in enumerate(fotos[i:i+2], i+1):
                texto = re.sub(r"^Foto\s*\d+\s*:\s*", "", str(pie), flags=re.I).strip()
                par.append((imagen, f"{n}. {texto or 'Fotografía'}"))
            pares.append(par)
        yield pares


def responsables(d, inspector, firmas):
    datos = d.get("responsables", {})
    nombres = firmas_visuales.responsables(inspector, datos)
    for i, rol in enumerate(("Elaborado Por:", "Ing. de operaciones:", "Solicitante:")):
        if nombres[i] or firmas[i]:
            yield rol, nombres[i], firmas[i], firmas_visuales.medidas(firmas[i], datos, i)[:2] if firmas[i] else None


def word(d, secciones, fotos, laminas, inspector, firmas):
    from docx import Document
    from docx.oxml import parse_xml, OxmlElement
    from docx.shared import Pt
    from docx.table import _Cell
    from PIL import Image

    doc = Document()
    pagina = doc.sections[0]
    pagina.page_width, pagina.page_height = Pt(612), Pt(792)
    pagina.left_margin = pagina.right_margin = Pt(36)
    pagina.top_margin = pagina.bottom_margin = Pt(28.4)
    estilo = doc.styles["Normal"]
    estilo.font.name, estilo.font.size = "Calibri", Pt(11)
    estilo.paragraph_format.space_after = Pt(0)
    estilo.paragraph_format.line_spacing = 1
    tabla = parse_xml(Path(__file__).with_name("tabla_clasica.xml").read_bytes())
    modelos = list(tabla.tr_lst)
    # Las filas del encabezado, secciones y fotos conservan los anchos y bordes originales.
    for fila in modelos:
        tabla.remove(fila)
    plantilla = deepcopy(tabla)
    doc._element.body.insert(0, tabla)

    def agregar(indice):
        fila = deepcopy(modelos[indice])
        tabla.append(fila)
        if indice >= 10:
            fila.get_or_add_trPr().append(OxmlElement("w:cantSplit"))
        return [_Cell(c, doc) for c in fila.tc_lst]

    def escribir(p, fuerte, texto="", centro=False, tam=11):
        p.alignment = 1 if centro else 0
        f = p.paragraph_format
        f.space_before = f.space_after = Pt(2)
        f.left_indent = f.right_indent = Pt(2)
        for valor, negrita in [(fuerte, True), (texto, False)]:
            r = p.add_run(str(valor))
            r.bold, r.font.size = negrita, Pt(tam)

    def insertar(p, imagen, ancho, alto):
        with Image.open(BytesIO(imagen)) as im:
            factor = min(ancho/im.width, alto/im.height)
            p.add_run().add_picture(BytesIO(imagen), Pt(im.width*factor), Pt(im.height*factor))

    escribir(agregar(0)[0].paragraphs[0], TITULO, centro=True, tam=13)
    for i, valores in enumerate(encabezado(d), 1):
        for j, (celda, valor) in enumerate(zip(agregar(i), valores)):
            escribir(celda.paragraphs[0], "" if j%2 else valor, valor if j%2 else "", tam=10)
    for lineas in desarrollo(secciones):
        celda = agregar(5)[0]
        for i, (titulo, texto) in enumerate(lineas):
            p = celda.add_paragraph() if i else celda.paragraphs[0]
            escribir(p, titulo, texto)
            p.paragraph_format.keep_with_next = not i

    def nueva_tabla():
        nonlocal tabla
        salto = doc.add_paragraph()
        salto.paragraph_format.page_break_before = True
        salto.paragraph_format.line_spacing = Pt(1)
        tabla = deepcopy(plantilla)
        doc._element.body.insert(-1, tabla)

    for k, pares in enumerate(bloques(fotos)):
        nueva_tabla()
        escribir(agregar(9)[0].paragraphs[0], "5. Anexos:   1.- Registro Fotográfico" + (" (continuación)" if k else ""))
        for par in pares:
            imgs, pies = agregar(10), agregar(11)
            for j, (imagen, texto) in enumerate(par):
                p = imgs[j].paragraphs[0]
                p.alignment = 1
                p.paragraph_format.keep_with_next = True
                insertar(p, imagen, 264, 188)
                escribir(pies[j].paragraphs[0], "", texto, tam=10)
    for filas in esquemas.hojas(laminas, d.get("distribucion")):
        p = doc.add_paragraph()
        p.paragraph_format.page_break_before = True
        escribir(p, "5. Anexos:   " + ("2" if fotos else "1") + ".- Esquemas")
        esquemas.tabla_word(doc, filas, 7.4, lambda p, img, w, h: insertar(p, img, w*72, h*72))
    for rol, persona, firma, medida in responsables(d, inspector, firmas):
        t = doc.add_table(rows=1, cols=2)
        t.style = "Table Grid"
        t.rows[0]._tr.get_or_add_trPr().append(OxmlElement("w:cantSplit"))
        izq, der = t.rows[0].cells
        izq.width, der.width = Pt(104), Pt(436)
        izq._tc.get_or_add_tcPr().append(parse_xml('<w:shd xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main" w:fill="FFFFCC"/>'))
        escribir(izq.paragraphs[0], rol)
        escribir(der.paragraphs[0], "", persona)
        if firma:
            insertar(der.add_paragraph(), firma, *medida)
    salida = BytesIO()
    doc.save(salida)
    return salida.getvalue()


def pdf(d, secciones, fotos, laminas, inspector, firmas):
    """Render independiente para servidores sin Microsoft Word ni LibreOffice."""
    from reportlab.lib.styles import ParagraphStyle
    from reportlab.platypus import SimpleDocTemplate, Paragraph, Table, PageBreak, Image

    salida = BytesIO()
    doc = SimpleDocTemplate(salida, pagesize=(612, 792), leftMargin=30, rightMargin=30,
                            topMargin=22, bottomMargin=22, title=TITULO)
    elementos = []
    base = ParagraphStyle("cuerpo", fontName="Helvetica", fontSize=10, leading=12)
    pie = ParagraphStyle("pie", parent=base, fontSize=9, leading=11)
    centrado = ParagraphStyle("titulo", parent=base, fontSize=13, leading=16, alignment=1)

    def par(texto, fuerte="", estilo=base):
        return Paragraph(("<b>" + escape(str(fuerte)) + "</b>" + escape(str(texto))).replace("\n", "<br/>"), estilo)

    def tabla(filas, anchos, extra=(), dividir=False):
        estilo = [
            ("GRID", (0, 0), (-1, -1), .45, "black"),
            ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
            ("LEFTPADDING", (0, 0), (-1, -1), 2),
            ("RIGHTPADDING", (0, 0), (-1, -1), 2),
            ("LINEBELOW", (0, -1), (-1, -1), 2, AZUL),
        ]
        elementos.append(Table(filas, colWidths=anchos, style=estilo+list(extra), splitInRow=int(dividir)))

    tabla([[par("", TITULO, centrado)]], [540])
    anchos = [[53, 115, 26, 81, 38, 60, 43, 124], [53, 115, 67, 243, 30, 32], [53, 487], [53, 487]]
    for fila, medidas in zip(encabezado(d), anchos):
        celdas = [par(v) if j%2 else par("", v, pie) for j, v in enumerate(fila)]
        tabla([celdas], medidas, [("BACKGROUND", (j, 0), (j, 0), AMARILLO) for j in range(0,len(fila),2)], True)
    for lineas in desarrollo(secciones):
        contenido = [par(texto, titulo) for titulo, texto in lineas]
        tabla([[contenido]], [540], dividir=True)
    for k, pares in enumerate(bloques(fotos)):
        elementos.append(PageBreak())
        tabla([[par("", "5. Anexos:   1.- Registro Fotográfico" + (" (continuación)" if k else ""))]], [540])
        for par_fotos in pares:
            celdas = []
            for imagen, texto in par_fotos:
                img = Image(BytesIO(imagen), width=264, height=188, kind="proportional")
                celdas.append([img, par(texto, estilo=pie)])
            tabla([celdas + [""]*(2-len(celdas))], [270,270])
    for filas in esquemas.hojas(laminas, d.get("distribucion")):
        elementos.append(PageBreak())
        tabla([[par("", "5. Anexos:   " + ("2" if fotos else "1") + ".- Esquemas")]], [540])
        elementos.append(esquemas.tabla_pdf(filas, 540, 550, pie))
    for rol, persona, firma, medida in responsables(d, inspector, firmas):
        celda = [par(persona)]
        if firma:
            celda.append(Image(BytesIO(firma), *medida))
        tabla([[par("", rol, pie), celda]], [104,436], [("BACKGROUND", (0,0), (0,0), AMARILLO)])
    doc.build(elementos)
    return salida.getvalue()
