"""Fotos de Informe Visual. Las copias se guardan en el libro del historial."""
import re
from base64 import b64decode, b64encode
from hashlib import sha256
from io import BytesIO
from zipfile import ZipFile

import streamlit as st
from PIL import Image, ImageOps

from inspecciones.temas import numerados
from inspecciones.anotaciones import clave_foto, boton_marcar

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
    return _leer_lotes(libro.worksheet(HOJA), ids)


def _leer_lotes(hoja, ids, filas=None):
    if filas is None:
        filas = indice(hoja)
    if not set(ids).issubset(filas):
        raise ValueError("Faltan fotografías en el respaldo. Revisa la hoja de fotos.")
    resultado = []
    for i in range(0, len(ids), 6):
        grupo = ids[i:i+6]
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
    nuevos = set()
    pendientes = []
    for datos, _ in fotos:
        k = huella(datos)
        if k not in ids or k in existentes:
            continue
        if len(datos) > LIMITE:
            raise ValueError("La fotografía excede el límite del respaldo.")
        codigo = b64encode(datos).decode("ascii")
        pendientes.append([k] + [codigo[i:i+44000] for i in range(0, len(codigo), 44000)])
        nuevos.add(k)
        existentes[k] = True
        if sum(len(c) for fila in pendientes for c in fila) >= 650000:
            hoja.append_rows(pendientes, value_input_option="RAW")
            pendientes = []
    if pendientes:
        hoja.append_rows(pendientes, value_input_option="RAW")
    # No publicar el manifiesto hasta verificar los bytes de todas las imágenes.
    _leer_lotes(hoja, sorted(ids), None if nuevos else existentes)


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


# b"" reserva un número. Nunca se almacena como archivo de imagen.
def reservar():
    e = st.session_state
    fotos = e.setdefault(FOTOS, [])
    i = len(fotos)
    fotos.append((b"", ""))
    e[f"img_resguardada_{i}"] = ""
    e.pop("exportacion_visual", None)


def adjuntar(i, key):
    e = st.session_state
    archivo = e.get(key)
    if not archivo:
        return
    try:
        if i >= len(e[FOTOS]) or e[FOTOS][i][0]:
            raise ValueError("La posición ya cambió. Revisa el número de foto.")
        reemplazar(i, clave_foto(i, b""), archivo)
        reiniciar_carga()
    except Exception as exc:
        reiniciar_carga()
        e["aviso_fotos"] = 0, [str(exc) if isinstance(exc, ValueError) else "No se pudo leer la imagen."]


def quitar_imagen(i):
    e = st.session_state
    datos, pie = e[FOTOS][i]
    e[FOTOS][i] = (b"", e.get(f"img_resguardada_{i}", pie))
    e.setdefault("marcas_visuales", {}).pop(clave_foto(i, datos), None)
    if not any(b == datos for b, _ in e[FOTOS]):
        e.setdefault("fotos_manuales", set()).discard(huella(datos))
    e.pop("exportacion_visual", None)
    reiniciar_carga()


def referencias(secciones):
    refs = {}
    for n, sec in secciones.items():
        for num, punto in numerados(n, sec.get("subpuntos", [])):
            for m in re.finditer(r"\bfoto(?:graf[ií]a)?\s*(?:n(?:[uú]mero|ro)?\.?\s*[º°o]?)?\s*[:#]?\s*(\d{1,4})\b",
                                 punto.get("contenido", ""), re.I):
                refs.setdefault(int(m[1]), set()).add(num)
    return refs


def revisar_referencias(secciones, fotos):
    refs = referencias(secciones)
    posiciones = set(range(1, len(fotos)+1))
    faltan = sorted(set(refs) - posiciones)
    sin_cita = sorted(posiciones - set(refs))
    if faltan:
        st.warning("El texto menciona fotos sin posición reservada: " + ", ".join(map(str, faltan)))
    if sin_cita:
        st.caption("Sin referencia en los subpuntos: " + ", ".join(map(str, sin_cita)) +
                   ". Ejemplo de cita: Ver foto N.º 1.")
    if fotos:
        st.caption("Al mover o borrar posiciones, revisa las referencias del texto.")


def pendiente(i):
    e = st.session_state
    st.markdown(f"**Foto {i+1} · Imagen pendiente**")
    pie = f"img_resguardada_{i}"
    e.setdefault(pie, e[FOTOS][i][1])
    titulo = st.text_input(f"Título de foto {i+1}", key=pie, placeholder="Describe la foto que agregarás")
    key = f"pendiente_{i}_{e.get('version_fotos', 0)}"
    st.file_uploader(f"Agregar imagen a la foto {i+1}", type=["jpg", "jpeg", "png", "webp", "heic", "heif"],
                     key=key, on_change=adjuntar, args=(i, key))
    st.button("Eliminar posición", key=f"quitar_{i}", on_click=cambiar, args=(i, 0))
    return titulo


def panel_carga():
    estado = st.session_state
    st.button("＋ Agregar título sin imagen", key="reservar_foto", on_click=reservar)
    pendientes = [str(i) for i, (b, _) in enumerate(estado[FOTOS], 1) if not b]
    if pendientes:
        st.info("Imágenes pendientes · " + ", ".join(pendientes) +
                ". Usa el selector de cada título para completar las fotos en cualquier orden. "
                "Al exportar se indicará «Imagen pendiente» en las posiciones vacías.")
    st.markdown("##### Agregar fotos al final del informe")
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
        st.info("Para conservar las fotos, pulsa «Resguardar informe, fotos y esquemas» al final. "
                "Las copias quedarán en el mismo libro de Google Sheets que el historial, "
                "accesibles para quienes tengan acceso al libro. No necesitas una carpeta de Drive. Quitar una foto o eliminar un informe no borra la copia archivada.")


def organizar(orden, origen=None):
    """Mantiene títulos y capas al cambiar la posición o reemplazar la carpeta."""
    estado = st.session_state
    previas = estado[FOTOS]
    capas = estado.get("marcas_visuales", {})
    entradas = [(b, estado.get(f"img_resguardada_{i}", pie), capas.get(clave_foto(i, b), {}))
                for i, (b, pie) in enumerate(previas)]
    nuevas = [entradas[i] for i in orden]
    drive = [(b, pie, {}) for b, pie in (origen or [])]
    if any(not b for b, _, _ in nuevas):
        nuevas.extend(drive)
    else:
        nuevas = drive + nuevas
    estado[FOTOS] = [(b, pie) for b, pie, _ in nuevas]
    estado["marcas_visuales"] = {clave_foto(i, b): capa for i, (b, _, capa) in enumerate(nuevas) if b}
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
    reiniciar_carga()


@st.cache_data(max_entries=48, ttl=600, show_spinner=False)
def orientada(datos, giro):
    """Parte siempre del archivo base para evitar pérdidas acumulativas."""
    with Image.open(BytesIO(datos)) as img:
        if not giro and img.getexif().get(274, 1) == 1:
            return datos
        foto = ImageOps.exif_transpose(img).convert("RGB")
        buf = BytesIO()
        foto.rotate(-90 * giro, expand=True).save(buf, "JPEG", quality=95)
        return buf.getvalue()


def girar(i, paso, lista=FOTOS, capas="marcas_visuales"):
    estado = st.session_state
    datos = estado[lista][i][0]
    registro = estado.setdefault(capas, {}).setdefault(clave_foto(i, datos), {})
    previo = registro.get("giro", 0)
    vueltas = (-previo if paso == 0 else paso) % 4
    marcas = registro.get("marcas", [])
    if marcas:
        with Image.open(BytesIO(orientada(datos, previo))) as img:
            ancho, alto = (round(n * 1000 / max(img.size)) for n in img.size)
        for _ in range(vueltas):
            for marca in marcas:
                marca["p"] = [[max(0, alto-y), x] for x, y in marca["p"]]
                if marca["tipo"] == "Texto":
                    marca["giro"] = (marca.get("giro", 0) + 1) % 4
            ancho, alto = alto, ancho
    registro["giro"] = (previo + vueltas) % 4


def reemplazar(i, clave, archivo):
    estado = st.session_state
    fotos = estado[FOTOS]
    anterior, titulo = fotos[i]
    if clave_foto(i, anterior) != clave:
        raise ValueError("La selección cambió. Vuelve a abrir la foto.")
    nueva = optimizar(archivo)
    nueva_id = huella(nueva)
    if any(huella(datos) == nueva_id for datos, _ in fotos):
        raise ValueError("Esta foto ya está en el informe.")
    manuales = set(estado.get("fotos_manuales", ()))
    manuales.discard(huella(anterior))
    if len(manuales) >= 40:
        raise ValueError("Máximo de 40 fotos manuales por informe.")
    manuales.add(nueva_id)
    fotos[i] = (nueva, estado.get(f"img_resguardada_{i}", titulo))
    estado["fotos_manuales"] = manuales
    capas = estado.setdefault("marcas_visuales", {})
    capas.pop(clave, None)
    capas.pop(clave_foto(i, nueva), None)
    estado.pop("exportacion_visual", None)
    estado.pop("zip_visual", None)
    estado.pop("archivo_zip", None)


def dialogo_reemplazo(i, clave):
    st.write(f"Foto {i+1} · Se conservan el título y la posición. La nueva imagen comienza sin marcas ni giros.")
    archivo = st.file_uploader("Elegir nueva foto", type=["jpg", "jpeg", "png", "webp", "heic", "heif"],
                               key=f"sustituta_{clave}")
    if archivo:
        try:
            st.image(optimizar(archivo), width="stretch")
            if st.button("Confirmar reemplazo", type="primary", key=f"confirmar_{clave}"):
                reemplazar(i, clave, archivo)
                st.rerun()
        except ValueError as exc:
            st.warning(str(exc))
        except Exception:
            st.error("La imagen no se pudo procesar. Prueba con otro archivo.")


@st.dialog("Reemplazar foto")
def abrir_reemplazo(i, clave):
    dialogo_reemplazo(i, clave)


def barra_foto(i, cantidad, clave, giro, orientada_foto, registro):
    with st.container(horizontal=True, gap=None, vertical_alignment="center", key=f"barra_iv_{i}"):
        st.markdown(f"**Foto {i+1}**", width="content")
        boton_marcar(orientada_foto, registro, f"marcar_visual_{clave}", "Editar",
                     icon=":material/draw:", help="Editar con flechas, trazos, círculos y texto", type="primary")
        for paso, nombre, icono, ayuda in (
            (-1, "antes", "arrow_back", "Mover a la posición anterior"),
            (1, "despues", "arrow_forward", "Mover a la posición siguiente"),
        ):
            st.button("", icon=f":material/{icono}:", key=f"{nombre}_{i}", help=ayuda,
                      disabled=not 0 <= i + paso < cantidad, on_click=cambiar, args=(i, paso))
        for paso, nombre, icono, ayuda in (
            (-1, "izq", "rotate_left", "Girar 90° a la izquierda"),
            (1, "der", "rotate_right", "Girar 90° a la derecha"),
            (0, "restaurar", "restore", "Restaurar la orientación original y conservar las marcas"),
        ):
            st.button("", icon=f":material/{icono}:", key=f"{nombre}_{i}", help=ayuda,
                      disabled=paso == 0 and not giro, on_click=girar, args=(i, paso))
        if st.button("", icon=":material/swap_horiz:", key=f"reemplazar_iv_{i}", help="Reemplazar foto"):
            abrir_reemplazo(i, clave)
        st.button("", icon=":material/hide_image:", key=f"vaciar_{i}", help="Quitar imagen y conservar título y número",
                  on_click=quitar_imagen, args=(i,))
        st.button("", icon=":material/delete_outline:", key=f"quitar_{i}",
                  help="Quitar esta foto del informe sin borrar el archivo original",
                  on_click=cambiar, args=(i, 0))


def respaldo_zip(fotos, vistas):
    buf = BytesIO()
    titulos = []
    with ZipFile(buf, "w") as z:
        for n, ((datos, pie), (vista, _)) in enumerate(zip(fotos, vistas), 1):
            if not datos:
                titulos.append(f"Foto_{n:03d} (pendiente)  {pie}")
                continue
            with Image.open(BytesIO(datos)) as img:
                ext = (img.format or "jpg").lower()
            nombre = f"Foto_{n:03d}.{ext}"
            z.writestr(nombre, datos)
            if datos != vista:
                z.writestr(f"Con_marcas/Foto_{n:03d}.jpg", vista)
            titulos.append(f"{nombre}  {pie}")
        z.writestr("Titulos.txt", "\r\n".join(titulos).encode("utf-8-sig"))
    return buf.getvalue()
