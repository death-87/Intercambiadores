"""Esquemas de Informe Visual. Cada lámina se conserva como imagen independiente."""
from contextlib import closing
from io import BytesIO
from pathlib import Path
from threading import Lock
import math

from PIL import Image, ImageOps
import streamlit as st

from inspecciones import fotos_visuales as fv
from inspecciones.anotaciones import boton_marcar, clave_foto, foto_marcada

LISTA = "esquemas_cargados_resguardo"
CAPAS = "capas_esquemas"
IDS = "esquemas_manuales"
# PDFium no admite llamadas simultáneas desde distintos hilos.
_PDF_LOCK = Lock()


def reiniciar():
    estado = st.session_state
    estado["revision_laminas"] = estado.get("revision_laminas", 0) + 1
    estado.pop("archivo_zip", None)
    estado.pop("exportacion_visual", None)


def convertir(imagen):
    if imagen.width * imagen.height > 55000000:
        raise ValueError("El plano supera 55 megapíxeles.")
    imagen.thumbnail((3200, 3200), Image.Resampling.LANCZOS)
    foto = ImageOps.exif_transpose(imagen)
    if "A" in foto.getbands() or "transparency" in foto.info:
        capa = foto.convert("RGBA")
        foto = Image.new("RGB", capa.size, "white")
        foto.paste(capa, mask=capa.getchannel("A"))
    foto = foto.convert("RGB")
    for lado, calidad in [(3200, 94), (2600, 90), (2100, 86), (1700, 83), (1300, 77), (1024, 70)]:
        foto.thumbnail((lado, lado), Image.Resampling.LANCZOS)
        buf = BytesIO()
        foto.save(buf, "JPEG", quality=calidad, optimize=True)
        if buf.tell() <= fv.LIMITE:
            return buf.getvalue()
    raise ValueError("No fue posible ajustar el tamaño de esta lámina.")


@st.cache_data(max_entries=12, ttl=300, show_spinner=False)
def paginas(datos):
    import pypdfium2 as pdf
    with _PDF_LOCK, closing(pdf.PdfDocument(datos)) as doc:
        return len(doc)


@st.cache_data(max_entries=12, ttl=300, show_spinner=False)
def preparar(datos, pagina):
    if pagina is None:
        with Image.open(BytesIO(datos)) as imagen:
            return convertir(imagen)
    import pypdfium2 as pdf
    with _PDF_LOCK, closing(pdf.PdfDocument(datos)) as doc, closing(doc[pagina-1]) as hoja:
        w, h = hoja.get_size()
        if not (math.isfinite(w) and math.isfinite(h) and min(w, h) > 0):
            raise ValueError("Página sin dimensiones válidas.")
        with closing(hoja.render(scale=min(8, 3200 / max(w, h)))) as bitmap:
            imagen = bitmap.to_pil().copy()
    return convertir(imagen)


def actualizar(indices, nuevo=None, sustituir=None, drive=None):
    estado = st.session_state
    viejos = estado[LISTA]
    capas = estado.get(CAPAS, {})
    manuales = set(estado.get(IDS, ()))
    filas = []
    for i in indices:
        datos, titulo = viejos[i]
        titulo = estado.get(f"esq_resguardado_{i}", titulo)
        filas.append((datos, titulo, capas.get(clave_foto(i, datos), {})))
    if drive is not None:
        filas = [(b, t, {}) for b, t in drive if fv.huella(b) not in manuales] + filas
    if nuevo is not None:
        datos, titulo = nuevo
        if any(datos == b for b, _, _ in filas):
            raise ValueError("Esta lámina ya está en el informe.")
        manuales.add(fv.huella(datos))
        if sustituir is None:
            filas.append((datos, titulo, {}))
        else:
            filas[sustituir] = (datos, filas[sustituir][1], {})
    estado[IDS] = manuales.intersection(fv.huella(b) for b, _, _ in filas)
    estado[LISTA] = [(b, t) for b, t, _ in filas]
    estado[CAPAS] = {clave_foto(i, b): c for i, (b, _, c) in enumerate(filas)}
    for i, (_, titulo, _) in enumerate(filas):
        estado[f"esq_resguardado_{i}"] = titulo
    reiniciar()


def mezclar_drive(esquemas):
    estado = st.session_state
    indices = [i for i, (b, _) in enumerate(estado[LISTA]) if fv.huella(b) in estado.get(IDS, ())]
    actualizar(indices, drive=esquemas)


def quitar(i):
    actualizar([j for j in range(len(st.session_state[LISTA])) if i != j])


def carga():
    estado = st.session_state
    rev = estado.get("revision_laminas", 0)
    archivo = st.file_uploader("Subir esquema o plano", type=["jpg", "jpeg", "png", "pdf"],
                               key=f"plano_archivo_{rev}")
    if archivo is None:
        return
    if archivo.size > 25 * 1024**2:
        st.warning("El archivo supera 25 MB.")
        return
    datos = archivo.getvalue()
    token = f"{rev}_{fv.huella(datos)}"
    pagina = None
    try:
        if archivo.name.lower().endswith(".pdf"):
            total = paginas(datos)
            pagina = int(st.number_input(f"Página del PDF (1 a {total})", 1, total, 1,
                                         key="pagina_" + token))
        imagen = preparar(datos, pagina)
    except Exception:
        st.error("No se pudo leer la lámina. Usa una imagen JPG o PNG o un PDF válido sin contraseña.")
        return
    st.image(imagen, caption="Vista previa · Pendiente de agregar", width=450)
    lista = estado[LISTA]
    opciones = ["Agregar al final"] + [f"Reemplazar esquema {i+1}" for i in range(len(lista))]
    accion = st.selectbox("Destino de la lámina", opciones, key="destino_" + token)
    indice = opciones.index(accion) - 1
    titulo = Path(archivo.name).stem + (f" · Pág. {pagina}" if pagina else "")
    if indice < 0:
        titulo = st.text_input("Título del nuevo esquema", value=titulo[:180], max_chars=180,
                               key=f"titulo_plano_{token}_{pagina}")
    else:
        st.caption("Se conservan el título y la posición. El reemplazo comienza sin marcas ni giros.")
    if st.button("Agregar esquema" if indice < 0 else "Confirmar reemplazo del esquema", type="primary"):
        try:
            actualizar(range(len(lista)), (imagen, titulo.strip()), indice if indice >= 0 else None)
        except ValueError as exc:
            st.warning(str(exc))
        else:
            st.rerun()


def panel():
    st.markdown("---")
    st.markdown("#### 6. Esquema general del equipo")
    st.caption("JPG, PNG o PDF de hasta 25 MB. Selecciona una página por vez. Cada esquema se exporta "
               "en una hoja independiente. Se guarda una copia optimizada de la lámina. Conserva el plano original.")
    estado = st.session_state
    estado.setdefault(LISTA, [])
    carga()
    originales, vistas = [], []
    for i, (datos, titulo) in enumerate(estado[LISTA]):
        clave = clave_foto(i, datos)
        capa = estado.setdefault(CAPAS, {}).setdefault(clave, {})
        giro = capa.get("giro", 0)
        base = fv.orientada(datos, giro)
        vista = foto_marcada(base, capa.get("marcas", []))
        with st.container(border=True):
            st.image(vista, caption=f"Esquema {i+1}", width="stretch")
            campo = f"esq_resguardado_{i}"
            estado.setdefault(campo, titulo)
            pie = st.text_input(f"Título del esquema {i+1}", key=campo)
            a, b, c, d, e = st.columns([3, 1, 1, 2, 2])
            with a:
                boton_marcar(base, capa, f"editar_plano_{clave}", "Marcar esquema")
            for col, paso, nombre, ayuda in [(b, -1, "↶", "Girar a la izquierda"),
                                              (c, 1, "↷", "Girar a la derecha"),
                                              (d, 0, "Restaurar", "Recuperar orientación")]:
                col.button(nombre, key=f"rotar_plano_{i}_{paso}", help=ayuda,
                           on_click=fv.girar, args=(i, paso, LISTA, CAPAS), disabled=not paso and not giro)
            e.button("Quitar", key=f"quitar_plano_{i}", on_click=quitar, args=(i,))
        originales.append((datos, pie))
        vistas.append((vista, pie))
    if estado.get(IDS):
        st.caption("Al resguardar, las láminas manuales se archivan en el libro del historial con sus permisos. "
                   "Quitar una lámina no borra su copia ya archivada.")
    return originales, vistas
