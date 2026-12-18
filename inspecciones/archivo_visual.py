"""Archivo de versiones del Informe Visual en ZIP y unidades compartidas."""
from datetime import datetime, timezone
from hashlib import md5
from io import BytesIO
import re
from zipfile import ZipFile

import streamlit as st

CARPETA = "application/vnd.google-apps.folder"
WORD = "application/vnd.openxmlformats-officedocument.wordprocessingml.document"


def nombre_seguro(valor):
    nombre = re.sub(r'[<>:"/\\|?*\x00-\x1f]', "_", valor.strip()).strip(" .")[:100].rstrip(" .")
    if re.fullmatch(r"(CON|PRN|AUX|NUL|COM\d|LPT\d)(\..*)?", nombre, re.I):
        nombre = "_" + nombre
    return nombre or "Informe"


def archivos(numero, preparado, fotos, vistas, esquemas):
    from PIL import Image
    base = "Informe_" + nombre_seguro(numero)
    if "pdf" in preparado:
        yield base + ".pdf", preparado["pdf"], "application/pdf"
        yield base + ".docx", preparado["word"], WORD
    if "clasico" in preparado:
        datos = preparado["clasico"]
        yield datos["nombre"] + ".pdf", datos["pdf"], "application/pdf"
        yield datos["nombre"] + ".docx", datos["word"], WORD
    titulos = []
    for tipo, lista in (("Foto", fotos), ("Esquema", esquemas)):
        for i, (datos, pie) in enumerate(lista, 1):
            if tipo == "Foto" and not datos:
                titulos.append(f"Foto_{i:03d} (pendiente)  {pie}")
                continue
            with Image.open(BytesIO(datos)) as imagen:
                formato = imagen.format
            nombre = f"{tipo}_{i:03d}.{formato.lower()}"
            yield nombre, datos, Image.MIME.get(formato, "application/octet-stream")
            titulos.append(f"{nombre}  {pie}")
            if tipo == "Foto" and vistas[i-1][0] != datos:
                yield f"Foto_{i:03d}_marcada.jpg", vistas[i-1][0], "image/jpeg"
    if titulos:
        yield "Titulos.txt", "\r\n".join(titulos).encode("utf-8-sig"), "text/plain"


def comprimir(ruta, elementos):
    buf = BytesIO()
    with ZipFile(buf, "w") as z:
        for nombre, datos, _ in elementos:
            z.writestr(f"{ruta}/{nombre}", datos)
    return buf.getvalue()


def destino(api, identificador):
    if not re.fullmatch(r"[\w-]{10,180}", identificador, re.ASCII):
        raise ValueError("Indica el enlace o ID de una carpeta de Google Drive.")
    info = api.get(fileId=identificador, supportsAllDrives=True,
                   fields="id,name,driveId,mimeType,trashed,capabilities(canAddChildren)").execute()
    if info.get("trashed") or info["mimeType"] != CARPETA:
        raise ValueError("El destino debe ser una carpeta activa.")
    if not info.get("driveId"):
        raise ValueError("Esta carpeta pertenece a Mi unidad. Usa el ZIP o elige una unidad compartida de Google Workspace.")
    if not info.get("capabilities", {}).get("canAddChildren"):
        raise ValueError("La cuenta de JNDigital no tiene permiso para agregar archivos aquí.")
    return info


def subcarpeta(api, padre, nombre, nueva=False):
    if not nueva:
        literal = nombre.replace("'", "\\'")
        consulta = (f"'{padre['id']}' in parents and trashed = false and "
                    f"mimeType = '{CARPETA}' and name = '{literal}'")
        res = api.list(q=consulta, driveId=padre["driveId"], corpora="drive",
                       supportsAllDrives=True, includeItemsFromAllDrives=True,
                       fields="nextPageToken,files(id,name,driveId)").execute()
        lista = res.get("files", [])
        if len(lista) > 1 or res.get("nextPageToken"):
            raise ValueError("Hay carpetas con nombres repetidos. Elige otro destino para evitar confusiones.")
        if lista:
            return lista[0]
    return api.create(body={"name": nombre, "mimeType": CARPETA, "parents": [padre["id"]]},
                      supportsAllDrives=True, fields="id,name,driveId").execute()


def publicar(api, padre, ruta, elementos, progreso):
    from googleapiclient.http import MediaIoBaseUpload
    for nombre in ruta.split("/"):
        padre = subcarpeta(api, padre, nombre)
    sello = datetime.now(timezone.utc).strftime("Versión %Y-%m-%d %H-%M-%S UTC")
    version = subcarpeta(api, padre, sello, nueva=True)
    st.session_state["archivo_enlace"] = "https://drive.google.com/drive/folders/" + version["id"]
    for i, (nombre, datos, mime) in enumerate(elementos, 1):
        subido = api.create(body={"name": nombre, "parents": [version["id"]]},
                            media_body=MediaIoBaseUpload(BytesIO(datos), mimetype=mime),
                            supportsAllDrives=True, fields="id,md5Checksum").execute()
        if subido.get("md5Checksum") != md5(datos, usedforsecurity=False).hexdigest():
            raise ValueError("No se pudo verificar la copia de " + nombre)
        progreso.progress(i / len(elementos))


def panel(numero, tag, preparado, fotos, vistas, esquemas, conectar, extraer):
    st.markdown("#### Archivar informe en carpeta")
    modo = st.radio("Organizar por", ["Equipo (TAG)", "Número de informe"], horizontal=True,
                    key="archivo_orden")
    num = nombre_seguro(numero)
    ruta = f"{nombre_seguro(tag)}/{num}" if modo == "Equipo (TAG)" else num
    st.text("Carpeta: " + ruta)
    st.caption("Incluye PDF, Word, fotos, títulos, imágenes marcadas y esquemas disponibles. "
               "Para seguir editando desde el historial, usa también «Resguardar informe, fotos y esquemas».")
    clave = (preparado["huella"], ruta)
    if st.button("Preparar carpeta ZIP"):
        contenido = archivos(numero, preparado, fotos, vistas, esquemas)
        st.session_state["archivo_zip"] = (clave, comprimir(ruta, contenido))
    zip_actual = st.session_state.get("archivo_zip")
    if zip_actual and zip_actual[0] == clave:
        st.download_button("Descargar carpeta ZIP", zip_actual[1], ruta.replace("/", "_") + ".zip", "application/zip")
    if st.session_state.get("usuario_actual") != "jnavarrete":
        return
    with st.expander("Guardar directamente en Google Drive"):
        st.caption("Requiere una unidad compartida de Google Workspace con permiso de escritura para JNDigital. "
                   "Para Mi unidad, extrae la carpeta ZIP en tu carpeta sincronizada.")
        enlace = st.text_input("Carpeta de destino de la unidad compartida", key="archivo_padre")
        ident = extraer(enlace.strip())
        llave = (clave, ident)
        if st.button("Comprobar carpeta", disabled=not enlace.strip()):
            st.session_state.pop("archivo_destino", None)
            try:
                info = destino(conectar().files(), ident)
                st.session_state["archivo_destino"] = (llave, info)
            except ValueError as exc:
                st.warning(str(exc))
            except Exception:
                st.error("No se pudo abrir el destino. Revisa el enlace y los permisos de la cuenta de JNDigital.")
        actual = st.session_state.get("archivo_destino")
        if actual and actual[0] == llave:
            st.text(actual[1]["name"] + "/" + ruta)
            st.link_button("Revisar destino en Drive", "https://drive.google.com/drive/folders/" + ident)
            st.warning("Se creará una versión nueva que heredará los permisos de esa carpeta. No se reemplazarán archivos.")
            if st.button("Guardar nueva versión en Drive"):
                st.session_state.pop("archivo_enlace", None)
                try:
                    api = conectar().files()
                    padre = destino(api, ident)
                    elementos = list(archivos(numero, preparado, fotos, vistas, esquemas))
                    publicar(api, padre, ruta, elementos, st.progress(0))
                    st.success(f"Versión guardada en Drive. Archivos verificados: {len(elementos)}.")
                except Exception:
                    st.error("No se completó el respaldo. Revisa los permisos y los archivos parciales antes de reintentar.")
                if st.session_state.get("archivo_enlace"):
                    st.link_button("Abrir versión en Drive", st.session_state["archivo_enlace"])
