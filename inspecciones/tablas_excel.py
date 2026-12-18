"""Tablas editables por subpunto. El informe conserva solo valores visibles seleccionados."""
from datetime import datetime, date
from io import BytesIO
from zipfile import ZipFile
from hashlib import sha256
from xml.sax.saxutils import escape
import re

RESUMEN = ["Componente", "Posición", "Material tapón", "Pintura copla", "Tipo de corrosión copla"]


def texto(valor):
    if valor is None:
        return ""
    if isinstance(valor, datetime) and not valor.time():
        valor = valor.date()
    if isinstance(valor, date):
        return valor.isoformat(" ") if isinstance(valor, datetime) else valor.isoformat()
    return re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f]", "", str(valor)).strip()


def abrir(datos):
    from openpyxl import load_workbook
    with ZipFile(BytesIO(datos)) as z:
        if len(datos) > 20*1024**2 or sum(x.file_size for x in z.infolist()) > 100*1024**2:
            raise ValueError("El archivo es demasiado grande. Guarda solo la hoja necesaria.")
    return load_workbook(BytesIO(datos), read_only=True, data_only=True, keep_links=False)


def filas(hoja):
    if (hoja.max_column or 0) > 512 or (hoja.max_row or 0) > 50000:
        raise ValueError("Guarda el rango que necesitas en una hoja de hasta 50.000 filas y 512 columnas.")
    resultado = []
    total = 0
    for fila in hoja.values:
        total += len(fila)
        if total > 1500000:
            raise ValueError("Selecciona una hoja más pequeña.")
        resultado.append([texto(x) for x in fila])
    if len(resultado) < 2:
        raise ValueError("La hoja debe incluir encabezados y datos.")
    return resultado


def encabezado(datos):
    return max(range(min(15, len(datos)-1)), key=lambda i: sum(bool(x) for x in datos[i])) + 1


def preparar(datos, numero):
    import pandas as pd
    nombres = []
    for i, celda in enumerate(datos[numero-1], 1):
        base = celda or f"Columna {i}"
        nombre = base
        k = 1
        while nombre in nombres:
            k += 1
            nombre = f"{base} ({k})"
        nombres.append(nombre)
    return pd.DataFrame([r for r in datos[numero:] if any(r)], columns=nombres).fillna("")


def validar(t):
    if not isinstance(t, dict) or not isinstance(t.get("titulo"), str) or len(t["titulo"]) > 150:
        raise ValueError("Revisa el título de la tabla.")
    cols, rows = t.get("columnas"), t.get("filas")
    if not isinstance(cols, list) or not 1 <= len(cols) <= 10 or not isinstance(rows, list) or not 1 <= len(rows) <= 500:
        raise ValueError("Elige entre 1 y 10 columnas y entre 1 y 500 filas.")
    for r in [cols, *rows]:
        if not isinstance(r, list) or len(r) != len(cols) or any(not isinstance(c,str) or texto(c)!=c for c in r):
            raise ValueError("Revisa los datos de la tabla.")
    if any(not c or len(c)>65 for c in cols) or len(set(cols))!=len(cols):
        raise ValueError("Usa encabezados distintos de hasta 65 caracteres.")
    if any(len(c)>300 or c.count("\n")>12 for r in rows for c in r):
        raise ValueError("Acorta las celdas de más de 300 caracteres o 13 líneas para la exportación.")
    return t


def seleccionar(df, columnas, titulo):
    return validar(dict(titulo=titulo.strip(), columnas=list(columnas),
                        filas=df[columnas].values.tolist()))


def dialogo(base):
    import streamlit as st
    @st.dialog("Tabla desde Excel · " + base.replace("_","."), width="large")
    def elegir():
        archivo = st.file_uploader("Libro de Excel (.xlsx)", type=["xlsx"], key="xls_arch_"+base)
        if not archivo:
            return
        datos = archivo.getvalue()
        clave = base + sha256(datos).hexdigest()[:16]
        try:
            libro = abrir(datos)
            try:
                hojas = [h.title for h in libro.worksheets if h.sheet_state=="visible"]
                iz, de = st.columns(2)
                hoja = iz.selectbox("Hoja", hojas, index=hojas.index("Roscas") if "Roscas" in hojas else 0, key="hoja"+clave)
                clave += str(hojas.index(hoja))+"_"
                matriz = filas(libro[hoja])
            finally:
                libro.close()
        except Exception as exc:
            st.error(str(exc) if isinstance(exc, ValueError) else "No se pudo leer el libro. Usa un .xlsx sin contraseña.")
            return
        n = de.number_input("Fila de encabezados", 1, len(matriz)-1, encabezado(matriz), key="cab"+clave)
        df = preparar(matriz,n)
        clave += str(n)
        campos = df.columns.tolist()
        filtros = ["Sin filtro"] + campos
        a,b = st.columns(2)
        filtro = a.selectbox("Filtrar filas por", filtros, index=filtros.index("TAG") if "TAG" in campos else 0, key="fil"+clave)
        if filtro != "Sin filtro":
            valores = list(df[filtro].unique())
            tag = str(st.session_state.get("tag","")).strip().upper()
            defecto = [x for x in valores if x and x.upper()==tag]
            seleccion = b.multiselect("Valores incluidos", valores, default=defecto, format_func=lambda x:x or "(Vacío)", key="val"+clave+filtro)
            if not seleccion:
                st.info("Elige los valores que deseas incluir o selecciona Sin filtro.")
                return
            df = df[df[filtro].isin(seleccion)]
        inicial = RESUMEN if set(RESUMEN)<=set(campos) else campos[:5]
        cols = st.multiselect("Columnas en orden de publicación",campos,default=inicial,max_selections=10,key="cols"+clave)
        if not cols:
            return
        titulo = st.text_input("Título de la tabla", value="Detalle de conexiones roscadas" if hoja=="Roscas" else hoja, max_chars=150,key="titxls"+clave)
        st.caption(f"Vista previa · {len(df)} filas · {len(cols)} columnas. Solo se guardarán los valores mostrados. Las fórmulas usan el último resultado guardado por Excel.")
        st.dataframe(df[cols],hide_index=True)
        try:
            tabla = seleccionar(df,cols,titulo)
        except ValueError as exc:
            st.warning(str(exc))
            return
        k = "tabla_"+base
        if st.button("Reemplazar tabla" if st.session_state.get(k) else "Insertar tabla",type="primary"):
            st.session_state[k] = tabla
            st.session_state.pop("exportacion_visual",None)
            st.rerun()
    elegir()


def editor(base):
    import streamlit as st
    import pandas as pd
    k = "tabla_"+base
    t = st.session_state.get(k)
    if t:
        st.text(t["titulo"])
        st.dataframe(pd.DataFrame(t["filas"],columns=t["columnas"]),hide_index=True)
    a,b = st.columns(2)
    if a.button("Cambiar tabla de Excel" if t else "＋ Tabla desde Excel",key="xls_add_"+base):
        dialogo(base)
    if t and b.button("Quitar tabla", key="xls_del_"+base):
        st.session_state.pop(k,None)
        st.session_state.pop("exportacion_visual",None)
        st.rerun()


def plano(t):
    return "\n".join([t["titulo"], *(" | ".join(r) for r in [t["columnas"], *t["filas"]])])


def pdf(story,t,ancho):
    from reportlab.lib.styles import ParagraphStyle
    from reportlab.platypus import Paragraph, LongTable
    from reportlab.lib import colors
    azul = colors.HexColor("#17365D")
    titulo = ParagraphStyle("titulo",fontName="Helvetica-Bold",fontSize=10,leading=13,textColor=azul,keepWithNext=True,spaceBefore=5,spaceAfter=4)
    if t["titulo"]:
        story.append(Paragraph(escape(t["titulo"]),titulo))
    cab = ParagraphStyle("cab",fontName="Helvetica-Bold",fontSize=8,leading=10,textColor=colors.white)
    celda = ParagraphStyle("celda",fontSize=8,leading=10)
    datos = [[Paragraph(escape(c).replace("\n","<br/>"),celda if i else cab) for c in r]
             for i,r in enumerate([t["columnas"],*t["filas"]])]
    story.append(LongTable(datos,colWidths=[ancho/len(datos[0])]*len(datos[0]),repeatRows=1,splitInRow=1,spaceAfter=6,style=[
        ("BACKGROUND",(0,0),(-1,0),azul),("ROWBACKGROUNDS",(0,1),(-1,-1),[colors.white,colors.HexColor("#EDF3FA")]),
        ("GRID",(0,0),(-1,-1),0.35,colors.HexColor("#BDCDDF")),("VALIGN",(0,0),(-1,-1),"MIDDLE"),
        ("LEFTPADDING",(0,0),(-1,-1),4),("RIGHTPADDING",(0,0),(-1,-1),4)]))


def word(doc,t):
    from docx.shared import Pt, RGBColor
    from docx.oxml import OxmlElement
    from docx.oxml.ns import qn
    if t["titulo"]:
        p = doc.add_paragraph()
        p.paragraph_format.keep_with_next = True
        r = p.add_run(t["titulo"])
        r.bold = True
        r.font.size = Pt(10)
        r.font.color.rgb = RGBColor.from_string("17365D")
    tabla = doc.add_table(rows=0,cols=len(t["columnas"]))
    tabla.style = "Table Grid"
    tabla.autofit = False
    for i,fila in enumerate([t["columnas"], *t["filas"]]):
        row = tabla.add_row()
        if not i:
            row._tr.get_or_add_trPr().append(OxmlElement("w:tblHeader"))
        for c,val in zip(row.cells,fila):
            fondo = OxmlElement("w:shd")
            fondo.set(qn("w:fill"), "17365D" if not i else "FFFFFF" if i%2 else "EDF3FA")
            c._tc.get_or_add_tcPr().append(fondo)
            p = c.paragraphs[0]
            p.paragraph_format.space_after = Pt(2)
            p.paragraph_format.space_before = Pt(2)
            r = p.add_run(val)
            r.font.size = Pt(9)
            r.bold = not i
            r.font.color.rgb = RGBColor.from_string("1F2937" if i else "FFFFFF")
