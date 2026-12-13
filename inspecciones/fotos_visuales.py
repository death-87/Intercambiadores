"""Fotos de Informe Visual. Las copias se guardan en el libro del historial."""
from base64 import b64decode, b64encode
from hashlib import sha256
from io import BytesIO
from zipfile import ZipFile

import streamlit as st
from PIL import Image, ImageOps

from inspecciones.anotaciones import clave_foto

HOJA = "FOTOS_INFORMES_V1"
LIMITE = 825000
FOTOS = "imagenes_cargadas_resguardo"


def huella(datos):
    return sha256(datos).hexdigest()


def optimizar(archivo):
    if archivo.size > 25 * 1024**2:
        raise ValueError("La imagen supera 25 MB.")
    if archivo.name.lower().endswith((".heic", ".heif")):
        from pillow_heif import register_heif_opener
        register_heif_opener()
    with Image.open(BytesIO(archivo.getvalue())) as img:
        if img.width * img.height > 55_000_000:
            raise ValueError("La imagen supera 55 megapíxeles.")
        img.draft("RGB", (2048, 2048))
        img.thumbnail((2048, 2048), Image.Resampling.LANCZOS)
        foto = ImageOps.exif_transpose(img)
        if "A" in foto.getbands() or "transparency" in foto.info:
            rgba = foto.convert("RGBA")
            foto = Image.new("RGB", rgba.size, "white")
            foto.paste(rgba, mask=rgba.getchannel("A"))
        foto = foto.convert("RGB")
        for lado, calidad in ((2048, 91), (1920, 86), (1600, 83), (1280, 78), (1024, 75)):
            foto.thumbnail((lado, lado), Image.Resampling.LANCZOS)
            buf = BytesIO()
            foto.save(buf, "JPEG", quality=calidad, optimize=True)
            if buf.tell() <= LIMITE:
                return buf.getvalue()
    raise ValueError("No se pudo reducir la foto.")


def indice(hoja):
    claves = hoja.col_values(1)
    if not claves or claves[0] != "sha256":
        raise ValueError("No se reconoce el formato de la hoja de fotos.")
    return {dato: i for i, dato in enumerate(claves, 1) if i > 1}


def leer_fotos(libro, ids):
    if not ids:
        return []
    hoja = libro.worksheet(HOJA)
    filas = indice(hoja)
    if not set(ids).issubset(filas):
        raise ValueError("Faltan fotografías en el respaldo. Revisa la hoja de fotos.")
    resultado = []
    for i in range(0, len(ids), 3):
        grupo = ids[i:i+3]
        rangos = [f"B{filas[k]}:Z{filas[k]}" for k in grupo]
        bloques = hoja.batch_get(rangos)
        if len(bloques) != len(grupo):
            raise ValueError("Respuesta incompleta al recuperar las fotos.")
        for k, bloque in zip(grupo, bloques):
            datos = b64decode("".join(bloque[0]), validate=True)
            if huella(datos) != k:
                raise ValueError("Una fotografía del respaldo está dañada.")
            resultado.append((datos, ""))
    return resultado


def guardar_fotos(libro, fotos, ids):
    import gspread
    try:
        hoja = libro.worksheet(HOJA)
    except gspread.exceptions.WorksheetNotFound:
        hoja = libro.add_worksheet(title=HOJA, rows=100, cols=26)
        hoja.append_row(["sha256"] + [f"jpeg_{i}" for i in range(1, 26)], value_input_option="RAW")
    existentes = indice(hoja)
    pendientes = []
    for datos, _ in fotos:
        k = huella(datos)
        if k not in ids or k in existentes:
            continue
        if len(datos) > LIMITE:
            raise ValueError("La fotografía excede el límite del respaldo.")
        codigo = b64encode(datos).decode("ascii")
        pendientes.append([k] + [codigo[i:i+44000] for i in range(0, len(codigo), 44000)])
        existentes[k] = True
        if sum(len(c) for fila in pendientes for c in fila) >= 650000:
            hoja.append_rows(pendientes, value_input_option="RAW")
            pendientes = []
    if pendientes:
        hoja.append_rows(pendientes, value_input_option="RAW")
    # No publicar el manifiesto hasta verificar los bytes de todas las imágenes.
    leer_fotos(libro, sorted(ids))


def reiniciar_carga():
    estado = st.session_state
    estado["version_fotos"] = estado.get("version_fotos", 0) + 1
    estado.pop("aviso_fotos", None)
    estado.pop("zip_visual", None)


def agregar(clave):
    estado = st.session_state
    actuales = estado[FOTOS]
    vistos = {huella(b) for b, _ in actuales}
    manuales = estado.setdefault("fotos_manuales", set())
    errores = []
    nuevas = 0
    for archivo in estado[clave]:
        try:
            if len(manuales) >= 40:
                raise ValueError("Máximo de 40 fotos manuales por informe.")
            datos = optimizar(archivo)
            k = huella(datos)
            if k in vistos:
                raise ValueError("Foto repetida.")
            vistos.add(k)
            manuales.add(k)
            estado[f"img_resguardada_{len(actuales)}"] = ""
            actuales.append((datos, ""))
            nuevas += 1
        except Exception as exc:
            detalle = str(exc) if isinstance(exc, ValueError) else "No se pudo leer la imagen."
            errores.append(f"{archivo.name} · {detalle}")
    reiniciar_carga()
    estado["aviso_fotos"] = nuevas, errores


def panel_carga():
    estado = st.session_state
    st.markdown("##### Subir fotos desde tu dispositivo")
    st.caption("Selecciona una o varias fotos. Hasta 40 por informe, 25 MB por archivo. "
               "Se crean copias JPEG de hasta 2048 px sin ubicación GPS. Conserva los originales.")
    clave = f"carga_visual_{estado.get('version_fotos', 0)}"
    st.file_uploader("Elegir fotografías", type=["jpg", "jpeg", "png", "webp", "heic", "heif"],
                     accept_multiple_files=True, key=clave, on_change=agregar, args=(clave,))
    nuevas, errores = estado.pop("aviso_fotos", (0, []))
    if nuevas:
        st.success(f"Fotos agregadas al formulario: {nuevas}. Escribe los títulos y resguarda el informe.")
    for mensaje in errores:
        st.warning(mensaje)
    if estado.get("fotos_manuales"):
        st.info("Para conservar las fotos, pulsa «Resguardar informe y fotos» al final. "
                "Las copias quedarán en el mismo libro de Google Sheets que el historial, "
                "accesibles para quienes tengan acceso al libro. No necesitas una carpeta de Drive. Quitar una foto o eliminar un informe no borra la copia archivada.")


def organizar(orden, origen=None):
    """Mantiene títulos y capas al cambiar la posición o reemplazar la carpeta."""
    estado = st.session_state
    previas = estado[FOTOS]
    capas = estado.get("marcas_visuales", {})
    entradas = [(b, estado.get(f"img_resguardada_{i}", pie), capas.get(clave_foto(i, b), {}))
                for i, (b, pie) in enumerate(previas)]
    nuevas = [(b, pie, {}) for b, pie in (origen or [])] + [entradas[i] for i in orden]
    estado[FOTOS] = [(b, pie) for b, pie, _ in nuevas]
    estado["marcas_visuales"] = {clave_foto(i, b): capa for i, (b, _, capa) in enumerate(nuevas)}
    estado.setdefault("fotos_manuales", set()).intersection_update(huella(b) for b, _, _ in nuevas)
    for i, (_, pie, _) in enumerate(nuevas):
        estado[f"img_resguardada_{i}"] = pie
    estado.pop("zip_visual", None)


def cambiar(i, paso):
    orden = list(range(len(st.session_state[FOTOS])))
    if paso:
        orden[i], orden[i+paso] = orden[i+paso], orden[i]
    else:
        orden.pop(i)
    organizar(orden)


def controles(i, cantidad):
    a, b, c = st.columns([1, 1, 2])
    a.button("←", key=f"antes_{i}", disabled=i == 0, help="Mover antes", on_click=cambiar, args=(i, -1))
    b.button("→", key=f"despues_{i}", disabled=i == cantidad-1, help="Mover después", on_click=cambiar, args=(i, 1))
    c.button("Quitar", key=f"quitar_{i}", help="Quitar del formulario sin borrar el archivo de origen",
             on_click=cambiar, args=(i, 0))


def respaldo_zip(fotos, vistas):
    buf = BytesIO()
    titulos = []
    with ZipFile(buf, "w") as z:
        for n, ((datos, pie), (vista, _)) in enumerate(zip(fotos, vistas), 1):
            with Image.open(BytesIO(datos)) as img:
                ext = (img.format or "jpg").lower()
            nombre = f"Foto_{n:03d}.{ext}"
            z.writestr(nombre, datos)
            if datos != vista:
                z.writestr(f"Con_marcas/Foto_{n:03d}.jpg", vista)
            titulos.append(f"{nombre}  {pie}")
        z.writestr("Titulos.txt", "\r\n".join(titulos).encode("utf-8-sig"))
    return buf.getvalue()
