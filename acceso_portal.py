"""Identidad de Google y autorización de edición del portal."""
import os

import streamlit as st


def secretos(seccion):
    try:
        return st.secrets.get(seccion, {})
    except (FileNotFoundError, st.errors.StreamlitSecretNotFoundError):
        return {}


def correo_verificado():
    if st.user.is_logged_in and st.user.get("email_verified") is True:
        return st.user.get("email", "").strip().casefold()
    return ""


def puede_editar():
    propietario = secretos("jndigital").get("owner_email") or secretos("piping_r2").get("owner_email", "")
    correo = correo_verificado()
    return bool(correo and correo == propietario.strip().casefold())


def token_diseno():
    if not puede_editar():
        raise PermissionError("Se requiere la cuenta autorizada de JNDigital.")
    token = os.environ.get("JNDIGITAL_DESIGN_WRITE_TOKEN", "").strip()
    if not token:
        raise RuntimeError("Falta configurar el acceso de escritura a Diseño3D.")
    return token


def mostrar_acceso():
    correo = correo_verificado()
    if st.user.is_logged_in:
        st.caption(correo if puede_editar() else "Cuenta sin permiso de edición")
        if st.button("Cerrar sesión", key="jn_logout"):
            st.session_state.clear()
            st.logout()
    elif secretos("auth"):
        st.button("Continuar con Google", key="jn_login", on_click=st.login)
    else:
        st.caption("Modo de consulta")
