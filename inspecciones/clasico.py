"""Exportación clásica. La tabla XML conserva solo la estructura de la plantilla."""
from copy import deepcopy
from io import BytesIO
from pathlib import Path
import re
from xml.sax.saxutils import escape

from .temas import numerados
from . import distribucion_esquemas as esquemas, firmas_visuales, tablas_excel, referencias_fotos, fotos_apoyo as fa

TITULO = "INFORME DE INSPECCIÓN VISUAL"
LOGO = Path(__file__).with_name("logo.png")
CAJA_LOGO = (120, 42)  # puntos, manteniendo la proporción original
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
        ["N° de Inf.:", d["num_informe"], "OT:", d["ot"], "Fecha:", d["fecha"].strftime("%d/%m/%Y"),
         "Unidad:", d["unidad"]],
        ["TAG:", d["tag"], "Descripción:", d["descripcion"], "ACA:", d["aca"]],
        ["Motivo:", d["motivo"]],
        ["Alcance:", d["alcance"]],
    ]


SECCIONES = ("Antecedentes", "Conclusiones", "Resultados de la inspección", "Recomendaciones")
ANEXO = "5. Anexos:  1.- Registro Fotográfico"
FOTO = (265, 198)
FIRMA = (78.75, 461.25)


def desarrollo(secciones):
    for n, nombre_base in enumerate(SECCIONES, 1):
        seccion = secciones.get(n, secciones.get(str(n), {}))
        titulo = (seccion.get("titulo") or nombre_base).strip().rstrip(":")
        if titulo.isupper():
            titulo = titulo.capitalize()
        yield n, f"{n}. {titulo}:", seccion.get("subpuntos", [])


def parrafos(n, puntos, incluir_tablas=False, banco=None):
    for numero, punto in numerados(n, puntos):
        subtitulo = (punto.get("titulo") or "").strip()
        lineas = (punto.get("contenido") or "").strip().splitlines()
        if numero != f"{n}.1" and numero.count(".") == 1 and (subtitulo or lineas):
            yield "", "", False
        yield f"{numero} ", subtitulo or (lineas.pop(0) if lineas else ""), bool(lineas or punto.get("temas") or punto.get("fotos_apoyo"))
        for linea in lineas:
            yield "", linea, False
        if incluir_tablas and punto.get("tabla"):
            yield "", punto["tabla"], False
        for foto in fa.items(punto, banco or {}):
            yield "", foto, False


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


def alto_fotos(pares, con_titulo):
    # Reservar espacio para los pies antes de dimensionar las fotos de la hoja.
    from reportlab.lib.utils import simpleSplit
    lineas = sum(max(len(simpleSplit(pie, "Helvetica", 11, 265)) for _, pie in par)
                 for par in pares)
    disponible = 733 - (18 if con_titulo else 0) - lineas * 13.5 - len(pares) * 6
    return max(70, min(FOTO[1], disponible / len(pares)))


def anexos(d, fotos, laminas):
    grupos = list(bloques(fotos))
    planos = esquemas.hojas(laminas, d.get("distribucion"))
    for i, pares in enumerate(grupos):
        yield "fotos", pares, True, i == 0
    for i, filas in enumerate(planos):
        compartir = bool(i == 0 and grupos and len(grupos[-1]) == 1 and len(filas) == len(filas[0]) == 1
                         and max(len(t) for _, t in grupos[-1][0]) <= 120)
        yield "planos", filas, not compartir, len(laminas) == 1


def titulo_plano(etiqueta, unico):
    if unico:
        return etiqueta.partition(" · ")[2] or "Esquema de equipo"
    return etiqueta


def word(d, secciones, fotos, laminas, inspector, firmas):
    from docx import Document
    from docx.oxml import parse_xml, OxmlElement
    from docx.oxml.ns import qn
    from docx.shared import Pt
    from docx.table import _Cell
    from PIL import Image

    doc = Document()
    pagina = doc.sections[0]
    pagina.page_width, pagina.page_height = Pt(612), Pt(792)
    pagina.left_margin = pagina.right_margin = Pt(36)
    pagina.top_margin, pagina.bottom_margin = Pt(28.4), Pt(28.35)
    estilo = doc.styles["Normal"]
    estilo.font.name, estilo.font.size = "Calibri Light", Pt(11)
    estilo.paragraph_format.space_after = Pt(0)
    estilo.paragraph_format.line_spacing = 1
    tabla = parse_xml(Path(__file__).with_name("tabla_clasica.xml").read_bytes())
    modelos = list(tabla.tr_lst)
    for fila in modelos:
        tabla.remove(fila)
    plantilla = deepcopy(tabla)
    # El borde exterior pertenece a la tabla. Word lo repite en los cortes entre filas.
    marco = OxmlElement("w:tblBorders")
    for lado, tipo, grosor, color in [
        ("top", "single", "24", AZUL[1:]), ("bottom", "single", "4", "000000"),
        ("insideH", "nil", "0", "auto")
    ]:
        linea = OxmlElement("w:" + lado)
        for k, v in (("val", tipo), ("sz", grosor), ("color", color)):
            linea.set(qn("w:" + k), v)
        marco.append(linea)
    tabla.tblPr.insert_element_before(marco, "w:tblCellMar")
    doc._element.body.insert(0, tabla)

    def agregar(indice):
        fila = deepcopy(modelos[indice])
        tabla.append(fila)
        if indice >= 9:
            fila.get_or_add_trPr().append(OxmlElement("w:cantSplit"))
        return [_Cell(c, doc) for c in fila.tc_lst]

    def escribir(p, fuerte="", texto="", alinear=0, fuente="Calibri Light", referencias=False):
        p.alignment = alinear
        partes = referencias_fotos.fragmentos(texto) if referencias else [(texto, False)]
        for valor, negrita in [(fuerte, True), *partes]:
            if valor:
                r = p.add_run(str(valor))
                r.bold, r.font.name, r.font.size = negrita, fuente, Pt(11)

    def insertar(p, imagen, ancho, alto):
        with Image.open(BytesIO(imagen)) as im:
            factor = min(ancho/im.width, alto/im.height)
            p.add_run().add_picture(BytesIO(imagen), Pt(im.width*factor), Pt(im.height*factor))

    cabecera = agregar(0)[0]
    logo = cabecera.paragraphs[0]
    logo.alignment = 1
    logo.paragraph_format.space_before = Pt(3)
    logo.paragraph_format.keep_with_next = True
    insertar(logo, LOGO.read_bytes(), *CAJA_LOGO)
    escribir(cabecera.add_paragraph(), TITULO, alinear=1)
    for i, valores in enumerate(encabezado(d), 1):
        for j, (celda, valor) in enumerate(zip(agregar(i), valores)):
            escribir(celda.paragraphs[0], "" if j%2 else valor, valor if j%2 else "",
                     int((i,j) in ((1,3),(1,5),(2,5))))
    for n, titulo, puntos in desarrollo(secciones):
        # Word aplica keepNext al inicio de una fila a la fila completa.
        # Separar los parrafos sin dibujar divisiones dentro del cuadro.
        lineas = [(titulo, "", bool(puntos))]
        if puntos:
            lineas.append(("", "", True))
        lineas.extend(parrafos(n, puntos, incluir_tablas=True, banco=d.get(fa.BANCO)))
        if puntos:
            lineas.append(("", "", False))
        for indice, (fuerte, texto, seguir) in enumerate(lineas):
            celda = agregar(4+n)[0]
            celda.vertical_alignment = 0
            fila = tabla.tr_lst[-1]
            dividir = OxmlElement("w:cantSplit")
            # Preferir cortes entre filas para conservar el marco. Permitir que
            # los textos extensos fluyan sin desplazar el inicio de la seccion.
            dividir.set(qn("w:val"), "1" if isinstance(texto, tuple) or not isinstance(texto, dict) and len(fuerte) + len(texto) <= 1200 else "0")
            fila.get_or_add_trPr().append(dividir)
            bordes = celda._tc.tcPr.find(qn("w:tcBorders"))
            for lado, interno in (("top", indice > 0), ("bottom", indice < len(lineas)-1)):
                if interno:
                    borde = bordes.find(qn("w:" + lado))
                    if borde is not None:
                        bordes.remove(borde)
            if indice == len(lineas)-1 and n == 4:
                inferior = bordes.find(qn("w:bottom"))
                if inferior is not None:
                    bordes.remove(inferior)
            p = celda.paragraphs[0]
            if isinstance(texto, dict):
                celda.width = Pt(536)
                tablas_excel.word(celda, texto)
                p._p.getparent().remove(p._p)
                celda.paragraphs[-1].paragraph_format.line_spacing = Pt(1)
                continue
            if isinstance(texto, tuple):
                fa.word(celda, *texto, parrafo=p)
                continue
            escribir(p, fuerte, texto, 3, referencias=True)
            fmt = p.paragraph_format
            fmt.page_break_before = False
            fmt.keep_together = False
            fmt.keep_with_next = seguir
            fmt.widow_control = True
            # Word contrae las filas vacias que incluyen hideMark.
            if not fuerte and not texto:
                for marca in celda._tc.xpath("./w:tcPr/w:hideMark"):
                    celda._tc.tcPr.remove(marca)
                altura = OxmlElement("w:trHeight")
                altura.set(qn("w:val"), "270")
                altura.set(qn("w:hRule"), "exact")
                fila.get_or_add_trPr().append(altura)
                fmt.line_spacing = Pt(13.5)
            elif not puntos:
                fmt.space_after = Pt(13.5)

    for tipo, contenido, salto, unico in anexos(d, fotos, laminas):
        if salto:
            p = doc.add_paragraph()
            p.paragraph_format.page_break_before = True
            p.paragraph_format.line_spacing = Pt(1)
            tabla = deepcopy(plantilla)
            doc._element.body.insert(-1, tabla)
        if tipo == "fotos":
            alto = alto_fotos(contenido, unico)
            if unico:
                escribir(agregar(9)[0].paragraphs[0], ANEXO)
            for par in contenido:
                imgs, pies = agregar(10), agregar(11)
                for j, (imagen, texto) in enumerate(par):
                    p = imgs[j].paragraphs[0]
                    p.alignment = 1
                    p.paragraph_format.keep_with_next = True
                    if imagen:
                        insertar(p, imagen, FOTO[0], alto)
                    else:
                        p.add_run("Imagen pendiente")
                    pie = pies[j].paragraphs[0]
                    escribir(pie, texto=texto, fuente="Calibri")
                    pie.paragraph_format.line_spacing = Pt(13)
        else:
            for fila in contenido:
                celdas = agregar(10 if len(fila)==2 else 9)
                for celda, (_, imagen, etiqueta) in zip(celdas, fila):
                    p = celda.paragraphs[0]
                    escribir(p, texto=titulo_plano(etiqueta, unico), alinear=1, fuente="Calibri")
                    p.paragraph_format.keep_with_next = True
                    p = celda.add_paragraph()
                    p.alignment = 1
                    insertar(p, imagen, 265 if len(fila)==2 else 534, (520 if salto else 362)/len(contenido))
    for rol, persona, firma, medida in responsables(d, inspector, firmas):
        t = doc.add_table(rows=1, cols=2)
        t.style = "Table Grid"
        t.autofit = False
        t.rows[0]._tr.get_or_add_trPr().append(OxmlElement("w:cantSplit"))
        izq, der = t.rows[0].cells
        for col, celda, ancho in zip(t.columns, (izq, der), FIRMA):
            col.width = celda.width = Pt(ancho)
            celda.vertical_alignment = 1
            props = celda._tc.get_or_add_tcPr()
            bordes = OxmlElement("w:tcBorders")
            borde = OxmlElement("w:top")
            for clave, val in [("val","single"), ("sz","24"), ("color",AZUL[1:])]:
                borde.set(qn("w:"+clave),val)
            bordes.append(borde)
            props.append(bordes)
            celda.paragraphs[0].paragraph_format.left_indent = Pt(-4)
            celda.paragraphs[0].paragraph_format.right_indent = Pt(-4)
        fondo = OxmlElement("w:shd")
        fondo.set(qn("w:fill"), AMARILLO[1:])
        izq._tc.get_or_add_tcPr().append(fondo)
        escribir(izq.paragraphs[0], rol, fuente="Calibri")
        escribir(der.paragraphs[0], persona, fuente="Calibri")
        if firma:
            insertar(der.add_paragraph(), firma, *medida)
    salida = BytesIO()
    doc.save(salida)
    return salida.getvalue()


def pdf(d, secciones, fotos, laminas, inspector, firmas):
    from reportlab.lib.styles import ParagraphStyle
    from reportlab.platypus import SimpleDocTemplate, Paragraph, Table, PageBreak, Image, Spacer
    from xml.etree import ElementTree as ET

    salida = BytesIO()
    doc = SimpleDocTemplate(salida, pagesize=(612, 792), leftMargin=30, rightMargin=30,
                            topMargin=22.4, bottomMargin=22.35, title=TITULO)
    elementos = []
    base = ParagraphStyle("cuerpo", fontName="Helvetica", fontSize=11, leading=13)
    centrado = ParagraphStyle("centrado", parent=base, alignment=1)
    justificado = ParagraphStyle("justificado", parent=base, alignment=4)
    rotulo = ParagraphStyle("rotulo", parent=base, fontSize=9, leading=11)

    def par(texto, fuerte="", estilo=base):
        if not texto and not fuerte:
            return Spacer(1,13)
        return Paragraph(("<b>" + escape(str(fuerte)) + "</b>" + escape(str(texto))).replace("\n", "<br/>"), estilo)

    class TablaContinua(Table):
        def split(self, availWidth, availHeight):
            partes = super().split(availWidth, availHeight)
            if len(partes) > 1:
                partes[0].setStyle([("LINEBELOW", (0,-1), (-1,-1), .5, "black")])
                partes[1].setStyle([("LINEABOVE", (0,0), (-1,0), 3, AZUL)])
            return partes

    def tabla(filas, anchos, extra=(), dividir=False, azul=False):
        estilo = [("GRID", (0,0), (-1,-1), .5, "black"),
                  ("VALIGN", (0,0), (-1,-1), "MIDDLE"),
                  ("LEFTPADDING", (0,0), (-1,-1), 1),
                  ("RIGHTPADDING", (0,0), (-1,-1), 1),
                  ("TOPPADDING", (0,0), (-1,-1), 1.5),
                  ("BOTTOMPADDING", (0,0), (-1,-1), 1.5)]
        if azul:
            estilo.append(("LINEBELOW", (0,-1), (-1,-1), 3, AZUL))
        clase = TablaContinua if dividir else Table
        elementos.append(clase(filas, colWidths=anchos, style=estilo+list(extra), splitInRow=int(dividir)))

    # Tomar los anchos de las mismas celdas del modelo de Word.
    ns = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"
    filas_xml = ET.parse(Path(__file__).with_name("tabla_clasica.xml")).findall(ns+"tr")
    def anchos(i):
        pesos = [int(w.get(ns+"w")) for w in filas_xml[i].findall("./"+ns+"tc/"+ns+"tcPr/"+ns+"tcW")]
        return [540 * w / sum(pesos) for w in pesos]

    logo = Image(str(LOGO), width=CAJA_LOGO[0], height=CAJA_LOGO[1], kind="proportional")
    tabla([[[logo, Spacer(1, 3), par("", TITULO, centrado)]]], [540], [("ALIGN", (0,0), (0,0), "CENTER")], azul=True)
    for i, fila in enumerate(encabezado(d), 1):
        celdas = [par(v, estilo=centrado if (i,j) in ((1,3),(1,5),(2,5)) else base)
                  if j%2 else par("", v, rotulo) for j,v in enumerate(fila)]
        tabla([celdas], anchos(i), [("BACKGROUND", (j,0), (j,0), AMARILLO)
                                   for j in range(0,len(fila),2)], True, True)
    for n, titulo, puntos in desarrollo(secciones):
        contenido = []
        prefijo = "<b>" + escape(titulo) + "</b><br/><br/>"
        for fuerte, texto, seguir in parrafos(n, puntos, incluir_tablas=True, banco=d.get(fa.BANCO)):
            if isinstance(texto, dict):
                # Una tabla independiente puede continuar en otra página y repetir su cabecera.
                if prefijo:
                    contenido.append(Paragraph(prefijo, justificado))
                    prefijo = ""
                if contenido:
                    tabla([[contenido]], [540], dividir=True, azul=n<=2)
                    contenido = []
                tablas_excel.pdf(elementos, texto, 536)
                continue
            if isinstance(texto, tuple):
                if prefijo:
                    contenido.append(Paragraph(prefijo, justificado))
                    prefijo = ""
                contenido.append(fa.pdf(*texto, rotulo))
                continue
            if not fuerte and not texto and not prefijo:
                contenido.append(Spacer(1,13))
                continue
            linea = ("<b>" + escape(fuerte) + "</b>" if fuerte else "") + referencias_fotos.pdf(texto)
            if seguir:
                prefijo += linea + "<br/>"
            else:
                contenido.append(Paragraph(prefijo + linea, justificado))
                prefijo = ""
        if prefijo:
            contenido.append(par("", titulo, justificado))
        contenido.append(Spacer(1, 13))
        tabla([[contenido]], [540], dividir=True, azul=n<=2)
    for tipo, contenido, salto, unico in anexos(d, fotos, laminas):
        if salto:
            elementos.append(PageBreak())
        if tipo == "fotos":
            alto = alto_fotos(contenido, unico)
            if unico:
                tabla([[par("", ANEXO)]], [540])
            for par_fotos in contenido:
                imgs, pies = [], []
                for imagen, texto in par_fotos:
                    imgs.append(Image(BytesIO(imagen), width=FOTO[0], height=alto, kind="proportional") if imagen else par("Imagen pendiente"))
                    pies.append(par(texto))
                vacio = [""]*(2-len(imgs))
                tabla([imgs+vacio, pies+vacio], anchos(10), [("ALIGN",(0,0),(-1,0),"CENTER")])
                elementos[-1].splitByRow = 0
        else:
            for fila in contenido:
                celdas = []
                for _, imagen, etiqueta in fila:
                    img = Image(BytesIO(imagen), width=265 if len(fila)==2 else 534,
                                height=(520 if salto else 362)/len(contenido), kind="proportional")
                    celdas.append([par(titulo_plano(etiqueta, unico), estilo=centrado), img])
                tabla([celdas], anchos(10) if len(fila)==2 else [540], [("ALIGN",(0,0),(-1,0),"CENTER")])
    for rol, persona, firma, medida in responsables(d, inspector, firmas):
        celda = [par("", persona)]
        if firma:
            celda.append(Image(BytesIO(firma), *medida, hAlign="LEFT"))
        tabla([[par("", rol, rotulo), celda]], list(FIRMA),
              [("BACKGROUND",(0,0),(0,0),AMARILLO), ("LINEABOVE",(0,0),(-1,0),3,AZUL)])
    doc.build(elementos)
    return salida.getvalue()
