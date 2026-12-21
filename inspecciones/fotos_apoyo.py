"""Fotos de apoyo independientes del registro fotográfico."""
import re
from io import BytesIO

from PIL import Image

PREF = "fotos_apoyo_"
BANCO = "banco_fotos_apoyo"
MAX_PUNTO = 4
MAX_INFORME = 80
MAX_BYTES = 825_000
KEY = re.compile(r"fotos_apoyo_[1-4]_\d+(?:_\d+)?")
SHA = re.compile(r"[0-9a-f]{64}")


def validar(referencias):
    if not isinstance(referencias, list) or len(referencias) > MAX_PUNTO:
        raise ValueError("Lista de fotos de apoyo inválida.")
    ids = set()
    for r in referencias:
        if (not isinstance(r, dict) or set(r) != {"sha256", "pie"}
                or not isinstance(r["sha256"], str) or not SHA.fullmatch(r["sha256"])
                or not isinstance(r["pie"], str) or len(r["pie"]) > 200 or r["sha256"] in ids):
            raise ValueError("Referencia de foto de apoyo inválida.")
        ids.add(r["sha256"])
    return ids


def ids_en(secciones):
    ids = set()
    for sec in secciones.values():
        for p in sec.get("subpuntos", []):
            for item in (p, *p.get("temas", [])):
                ids.update(validar(item.get("fotos_apoyo", [])))
    if len(ids) > MAX_INFORME:
        raise ValueError("Demasiadas fotos de apoyo en el informe.")
    return ids


def ids_campos(campos):
    ids = set()
    for k, refs in campos.items():
        if KEY.fullmatch(k):
            ids.update(validar(refs))
    if len(ids) > MAX_INFORME:
        raise ValueError("Demasiadas fotos de apoyo en el respaldo.")
    return ids


def editor(st, sufijo):
    from . import fotos_visuales as fv

    e = st.session_state
    k = PREF + sufijo
    banco = e.setdefault(BANCO, {})
    refs = e.setdefault(k, [])
    version = e.get("apoyo_gen_" + sufijo, 0)
    contexto = (e.get("apoyo_contexto", 0), version)
    etiqueta = "Fotos de apoyo del " + sufijo.replace("_", ".")
    with st.container(border=True):
        st.caption(etiqueta)
        if len(refs) < MAX_PUNTO:
            archivo = st.file_uploader("Arrastra una foto aquí o selecciónala", type=["jpg", "jpeg", "png", "webp", "heic", "heif"],
                                      key=f"apoyo_file_{sufijo}_{contexto}")
            if archivo and st.button("Agregar foto", key=f"apoyo_add_{sufijo}"):
                try:
                    foto = fv.optimizar(archivo)
                    sha = fv.huella(foto)
                    if sha in validar(refs):
                        raise ValueError("Esta foto ya está en el subpunto.")
                    if sha not in ids_campos(e) and len(ids_campos(e)) >= MAX_INFORME:
                        raise ValueError("El informe ya alcanzó el máximo de fotos de apoyo.")
                    banco[sha] = foto
                    refs.append({"sha256": sha, "pie": ""})
                    e["apoyo_gen_" + sufijo] = version + 1
                    st.rerun()
                except (ValueError, OSError, Image.DecompressionBombError) as exc:
                    st.warning(f"No se pudo incorporar la foto. {exc}")
        for i, r in enumerate(refs):
            sha = r["sha256"]
            imagen = banco.get(sha)
            if imagen:
                st.image(imagen, width=220)
            else:
                st.warning("Faltan los datos de esta foto de apoyo.")
            pie_key = f"apoyo_pie_{sufijo}_{sha}"
            r["pie"] = st.text_input("Pie de foto (opcional)", value=r["pie"], max_chars=200,
                                      key=pie_key + f"_{contexto[0]}")
            if st.button("Quitar foto de apoyo", key=f"apoyo_rem_{sufijo}_{i}"):
                refs.pop(i)
                if sha not in ids_campos(e):
                    banco.pop(sha, None)
                e.pop(pie_key + f"_{contexto[0]}", None)
                st.rerun()


def items(punto, banco):
    for r in punto.get("fotos_apoyo", []):
        b = banco.get(r["sha256"])
        if b is None:
            raise ValueError("Faltan imágenes de apoyo. Recupera el respaldo antes de exportar.")
        yield b, r["pie"]


def medidas(b, ancho=154, alto=105):
    with Image.open(BytesIO(b)) as im:
        factor = min(ancho / im.width, alto / im.height)
        return im.width * factor, im.height * factor


def pdf(b, pie, estilo):
    from reportlab.platypus import Image as ImagenPDF, Table, Paragraph, Spacer
    from xml.sax.saxutils import escape

    ancho, alto = medidas(b)
    contenido = [ImagenPDF(BytesIO(b), width=ancho, height=alto, hAlign="LEFT")]
    if pie:
        contenido.append(Paragraph(escape(pie), estilo))
    return Table([[[*contenido, Spacer(1, 5)]]], colWidths=[ancho+12], hAlign="LEFT", style=[("LEFTPADDING",(0,0),(-1,-1),0)])


def word(contenedor, b, pie, parrafo=None):
    from docx.shared import Pt

    ancho, alto = medidas(b)
    p = parrafo if parrafo is not None else contenedor.add_paragraph()
    p.paragraph_format.keep_with_next = bool(pie)
    p.add_run().add_picture(BytesIO(b), Pt(ancho), Pt(alto))
    if pie:
        cp = contenedor.add_paragraph()
        cp.add_run(pie).font.size = Pt(9)

