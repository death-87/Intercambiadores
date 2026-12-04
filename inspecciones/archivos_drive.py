"""Consulta de carpetas y archivos emitidos de Inspectores en Google Drive."""
import re

import streamlit as st
from googleapiclient.errors import HttpError

CARPETA_INSPECTORES = "1AhdLGIehEqTrjTG5EwwU_k8G9ARwaG9q"
CARPETA_EVIDENCIAS = "1RPXZ8oUmM2eC1U6p3u3FlepKg6hvRLQC"
TIPO_CARPETA = "application/vnd.google-apps.folder"
TIPOS_DOCUMENTO = {
    "application/pdf",
    "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    "application/msword",
    "application/vnd.google-apps.document",
}


def listar_drive(servicio, carpeta, filtro):
    archivos = []
    pagina = None
    while True:
        datos = servicio.files().list(
            q=f"'{carpeta}' in parents and trashed = false and ({filtro})",
            fields="nextPageToken,files(id,name,mimeType)",
            pageSize=100,
            pageToken=pagina,
        ).execute()
        archivos.extend(datos.get("files", []))
        pagina = datos.get("nextPageToken")
        if not pagina:
            return archivos


def elegir_carpeta_informe(conectar, clave):
    with st.expander("Informes y evidencias en Drive"):
        st.link_button("Abrir carpeta INSPECTORES", f"https://drive.google.com/drive/folders/{CARPETA_INSPECTORES}")
        lista_key = f"{clave}_carpetas"
        documentos_key = f"{clave}_documentos"
        if st.button("Buscar carpetas de informes", key=f"{clave}_buscar"):
            servicio = conectar()
            st.session_state.pop(lista_key, None)
            st.session_state.pop(documentos_key, None)
            if servicio is not None:
                try:
                    carpetas = listar_drive(servicio, CARPETA_EVIDENCIAS, f"mimeType = '{TIPO_CARPETA}'")
                    st.session_state[lista_key] = sorted(carpetas, key=lambda item: item["name"].casefold())
                except HttpError:
                    st.warning("Drive no permitió listar las carpetas. Puedes abrirlas en Drive o usar un enlace directo.")
        if lista_key not in st.session_state:
            return ""
        carpetas = st.session_state[lista_key]
        if not carpetas:
            st.info("La conexión de Informes no encontró carpetas visibles. Puedes usar un enlace directo.")
            return ""
        por_id = {item["id"]: item["name"] for item in carpetas}
        carpeta = st.selectbox("Carpeta del informe", list(por_id), format_func=por_id.__getitem__,
                               index=None, placeholder="Selecciona un número de informe", key=f"{clave}_carpeta")
        if not carpeta:
            return ""
        documentos = st.session_state.setdefault(documentos_key, {})
        if carpeta not in documentos:
            servicio = conectar()
            if servicio is not None:
                try:
                    tipos = " or ".join(f"mimeType = '{tipo}'" for tipo in sorted(TIPOS_DOCUMENTO))
                    documentos[carpeta] = listar_drive(servicio, carpeta, tipos)
                except HttpError:
                    st.warning("Drive no permitió listar los documentos de esta carpeta.")
        for item in sorted(documentos.get(carpeta, []), key=lambda archivo: archivo["name"].casefold()):
            if re.fullmatch(r"[A-Za-z0-9_-]+", item["id"]):
                st.link_button(item["name"], f"https://drive.google.com/open?id={item['id']}")
        enlace = f"https://drive.google.com/drive/folders/{carpeta}"
        st.link_button("Ver carpeta del informe", enlace)
        if st.button("Cargar fotos y esquemas de esta carpeta", key=f"{clave}_aplicar"):
            return enlace
    return ""
