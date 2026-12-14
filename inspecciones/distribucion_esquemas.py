"""Distribución común de láminas para la vista previa, PDF y Word."""
from io import BytesIO

from PIL import Image
import streamlit as st

AUTO = "Automática"
SOLO = "Uno por página"
LADO = "Dos lado a lado"
PILA = "Dos, uno sobre otro"
MANUAL = "Personalizada"
MODOS = [AUTO, SOLO, LADO, PILA, MANUAL]
CLAVE = "iv_distribucion"


def vertical(datos):
    with Image.open(BytesIO(datos)) as img:
        return img.height > img.width


def hojas(esquemas, config=None):
    config = config or {}
    lista = [(n, datos, f"Esquema {n}" + (f" · {titulo}" if titulo else ""))
             for n, (datos, titulo) in enumerate(esquemas, 1)]
    resultado = []
    i = 0
    while i < len(lista):
        modo = config.get("modo", AUTO)
        if i + 1 == len(lista):
            modo = SOLO
        elif modo == MANUAL:
            modo = config.get("pares", {}).get(str(i+1), SOLO)
        elif modo == AUTO:
            a, b = (vertical(item[1]) for item in lista[i:i+2])
            modo = SOLO if a != b else (LADO if a else PILA)
        cantidad = 2 if modo in (LADO, PILA) else 1
        grupo = lista[i:i+cantidad]
        resultado.append([grupo] if modo == LADO else [[item] for item in grupo])
        i += cantidad
    return resultado


def cargar(config=None):
    config = config or {}
    for k in list(st.session_state):
        if k.startswith(CLAVE + "_"):
            del st.session_state[k]
    modo = config.get("modo")
    st.session_state[CLAVE] = modo if modo in MODOS else AUTO
    for n, valor in config.get("pares", {}).items():
        if valor in (SOLO, LADO, PILA):
            st.session_state[f"{CLAVE}_{n}"] = valor


def panel(esquemas):
    modo = st.selectbox("Distribución de esquemas en PDF y Word", MODOS, key=CLAVE)
    config = {"modo": modo, "pares": {}}
    if modo == AUTO:
        st.caption("Dos verticales consecutivos van lado a lado y dos horizontales, uno sobre otro. "
                   "Los de distinta orientación van en hojas separadas.")
    if modo == MANUAL:
        i = 1
        while i < len(esquemas):
            valor = st.selectbox(f"Esquema {i} · solo o con el esquema {i+1}",
                                 [SOLO, LADO, PILA], key=f"{CLAVE}_{i}")
            config["pares"][str(i)] = valor
            i += 1 if valor == SOLO else 2
    for n, filas in enumerate(hojas(esquemas, config), 1):
        numeros = [str(item[0]) for fila in filas for item in fila]
        detalle = "solo" if len(numeros) == 1 else ("lado a lado" if len(filas) == 1 else "uno sobre otro")
        nombre = "Esquema" if len(numeros) == 1 else "Esquemas"
        st.caption(f"Hoja {n} · {nombre} {' y '.join(numeros)} ({detalle})")
    return config


def tabla_pdf(filas, ancho, alto, estilo):
    from xml.sax.saxutils import escape
    from reportlab.platypus import Paragraph, Table, TableStyle, Image as Imagen
    from reportlab.lib.styles import ParagraphStyle

    columna = ancho / len(filas[0])
    estilo_pie = ParagraphStyle("pie_esquema", parent=estilo, alignment=1)
    pies = [[Paragraph(f"<b>{escape(titulo)}</b>", estilo_pie)
             for _, _, titulo in fila] for fila in filas]
    espacio = sum(max(p.wrap(columna-12, alto)[1] for p in fila) for fila in pies)
    limite = max(50, (alto - espacio) / len(filas) - 12)
    contenido = []
    for fila, pie in zip(filas, pies):
        contenido.append([Imagen(BytesIO(datos), width=columna-12, height=limite,
                                 kind="proportional") for _, datos, _ in fila])
        contenido.append(pie)
    tabla = Table(contenido, colWidths=[columna]*len(filas[0]), splitByRow=0)
    tabla.setStyle(TableStyle([("ALIGN", (0,0), (-1,-1), "CENTER"),
                               ("VALIGN", (0,0), (-1,-1), "MIDDLE")]))
    return tabla


def tabla_word(doc, filas, alto, insertar):
    from docx.shared import Inches, Pt
    from docx.oxml import OxmlElement
    from docx.enum.table import WD_CELL_VERTICAL_ALIGNMENT
    columnas = len(filas[0])
    tabla = doc.add_table(rows=len(filas), cols=columnas)
    tabla.autofit = False
    ancho = 6.9 / columnas
    for col in tabla.columns:
        col.width = Inches(ancho)
    for fila, elementos in zip(tabla.rows, filas):
        fila._tr.get_or_add_trPr().append(OxmlElement("w:cantSplit"))
        for celda, (_, datos, titulo) in zip(fila.cells, elementos):
            celda.width = Inches(ancho)
            celda.vertical_alignment = WD_CELL_VERTICAL_ALIGNMENT.CENTER
            imagen = celda.paragraphs[0]
            pie = celda.add_paragraph()
            for p in (imagen, pie):
                p.alignment = 1
                fmt = p.paragraph_format
                fmt.space_before = Pt(0)
                fmt.space_after = Pt(4)
                fmt.line_spacing = 1.0
            insertar(imagen, datos, ancho - .24, alto / len(filas))
            run = pie.add_run(titulo)
            run.font.name = "Calibri"
            run.font.bold = True
            run.font.size = Pt(10)
