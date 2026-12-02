"""Private R2 storage for the single authorized Piping owner."""
import hashlib
import json
import re
import uuid
from contextlib import closing
from datetime import timezone
from zoneinfo import ZoneInfo
from urllib.parse import quote, unquote

import boto3
import streamlit as st
from botocore.config import Config
from botocore.exceptions import BotoCoreError, ClientError

from piping_core import validar_piping

MAX_BYTES = 32_000_000
PREFIX = "designs/"
PROJECT_KEY = re.compile(r"designs/[^/]+/[a-f0-9]{64}\.json")
CHILE = ZoneInfo("America/Santiago")
REQUIRED = ("account_id", "bucket", "access_key_id", "secret_access_key", "owner_email")


def _client(config):
    return boto3.client(
        "s3",
        endpoint_url=f"https://{config['account_id']}.r2.cloudflarestorage.com",
        region_name="auto",
        aws_access_key_id=config["access_key_id"],
        aws_secret_access_key=config["secret_access_key"],
        config=Config(
            connect_timeout=5, read_timeout=30,
            request_checksum_calculation="when_required",
            response_checksum_validation="when_required",
        ),
    )


def guardar_proyecto(config, event_id, name, design, target=None):
    if not isinstance(event_id, str) or not 1 <= len(event_id) <= 100:
        raise ValueError("Identificador de guardado inválido.")
    if not isinstance(name, str) or not 1 <= len(name.strip()) <= 120:
        raise ValueError("Escribe un nombre de hasta 120 caracteres.")
    name = name.strip()
    payload = json.dumps(design, ensure_ascii=False, allow_nan=False).encode("utf-8")
    if len(payload) > MAX_BYTES:
        raise ValueError("El diseño supera 32 MB.")
    digest = hashlib.sha256(event_id.encode() + b"\x00" + payload).hexdigest()
    if target:
        key = target["id"]
        condition = {"IfMatch": target["etag"]}
    else:
        key = f"{PREFIX}{quote(name, safe='')}/{digest}.json"
        condition = {"IfNoneMatch": "*"}
    try:
        with closing(_client(config)) as client:
            try:
                saved = client.put_object(
                    Bucket=config["bucket"], Key=key, Body=payload,
                    ContentType="application/json",
                    Metadata={"save-digest": digest}, **condition,
                )
            except ClientError as error:
                if error.response.get("ResponseMetadata", {}).get("HTTPStatusCode") != 412:
                    raise
                saved = client.head_object(Bucket=config["bucket"], Key=key)
                if saved.get("Metadata", {}).get("save-digest") != digest:
                    raise ValueError(
                        "El archivo cambió desde que lo abriste. Vuelve a abrirlo o guarda una copia."
                        if target else "Ya existe un archivo con ese identificador."
                    ) from error
    except (BotoCoreError, ClientError) as error:
        raise ValueError("No se pudo confirmar el guardado en R2.") from error
    return {"id": key, "name": name, "etag": saved["ETag"], "design_id": design["id"]}


def etiqueta_proyecto(key, modified):
    if modified.tzinfo is None:
        modified = modified.replace(tzinfo=timezone.utc)
    local = modified.astimezone(CHILE)
    offset = local.strftime("%z")
    horas = int(offset[1:3])
    minutos = f":{offset[3:]}" if offset[3:] != "00" else ""
    return (
        f"{unquote(key.split('/')[1])} · {local:%d-%m-%Y %H:%M} "
        f"UTC{offset[0]}{horas}{minutos} - {key.split('/')[-1][:8]}"
    )


def borrar_proyecto(config, key, etag):
    if not PROJECT_KEY.fullmatch(key):
        raise ValueError("Proyecto inválido.")
    with closing(_client(config)) as client:
        recurso = {"Bucket": config["bucket"], "Key": key}
        if client.head_object(**recurso)["ETag"] != etag:
            raise ValueError("El proyecto cambió. Actualiza la lista antes de volver a confirmar.")
        client.delete_object(**recurso)


def importar_respaldo():
    upload = st.file_uploader("Diseño de piping", type=["json"], key="jn_piping_import")
    if st.button("Abrir respaldo", key="jn_piping_import_apply", disabled=upload is None, type="primary"):
        try:
            raw = upload.getvalue()
            if len(raw) > MAX_BYTES:
                raise ValueError("El JSON supera 32 MB.")
            design = validar_piping(json.loads(raw))
            st.session_state.pop("jn_r2_target", None)
            st.session_state.pop("jn_piping_reference_import", None)
            st.session_state["jn_piping_design"] = design
            st.session_state["jn_piping_load_token"] = uuid.uuid4().hex
            st.session_state["jn_piping_imported"] = True
            st.success("Respaldo abierto en el editor.")
        except (ValueError, TypeError, KeyError) as error:
            st.error(str(error))


def mostrar_cuenta():
    try:
        config = st.secrets.get("piping_r2", {})
    except (FileNotFoundError, st.errors.StreamlitSecretNotFoundError):
        config = {}
    ready = all(isinstance(config.get(key), str) and config[key].strip() for key in REQUIRED)
    ready = ready and bool(re.fullmatch(r"[a-f0-9]{32}", config["account_id"]))
    logged_in = ready and st.user.is_logged_in
    owner = logged_in and st.user.get("email_verified") is True and (
        st.user.get("email", "").strip().casefold() == config["owner_email"].strip().casefold()
    )
    st.markdown("""
        <style>
        .st-key-jn_design_manager [data-testid="stExpander"] details {
            border: 1px solid #35728a; border-radius: 14px;
        }
        .st-key-jn_design_manager [data-testid="stExpander"] summary {
            background: linear-gradient(105deg,#10243b,#154572 55%,#075e66);
            color: #f1fcff; border-radius: 12px;
            box-shadow: inset 0 -2px 0 #29cfbb;
        }
        .st-key-jn_design_manager summary p { color: inherit; font-weight: 650; }
        .st-key-jn_design_manager [data-baseweb="tab"]:focus-visible {
            outline: 2px solid #26bda9; outline-offset: 2px;
        }
        .st-key-jn_design_manager [data-baseweb="tab-highlight"] { background: #158e9c; }
        .st-key-jn_r2_delete_confirmation { border-left: 3px solid #e27c57; padding-left: 12px; }
        .st-key-jn_r2_delete_confirmation [data-testid="stBaseButton-primary"] {
            background: #a52c40; border-color: #a52c40; color: white;
        }
        </style>
    """, unsafe_allow_html=True)
    with st.container(key="jn_design_manager"), st.expander("Mis diseños"):
        guardados, respaldo = st.tabs(["Proyectos guardados", "Importar respaldo JSON"])
        with respaldo:
            importar_respaldo()
        with guardados:
            mostrar_proyectos(config, ready, logged_in, owner)
    return (config, True) if owner else ({}, False)


def mostrar_proyectos(config, ready, logged_in, owner):
    if not owner:
        st.session_state.pop("jn_r2_target", None)
        st.caption("Modo invitado · Guarda o abre tus diseños mediante un respaldo JSON.")
        if ready and not logged_in and st.button("Entrar como propietario"):
            st.login()
        if logged_in:
            st.caption("Esta cuenta no tiene acceso al guardado privado.")
            if st.button("Cerrar sesión"):
                st.logout()
        st.session_state.pop("jn_r2_delete_pending", None)
        return

    if st.button("Cerrar sesión de propietario"):
        st.session_state.clear()
        st.logout()
    if st.button("Actualizar lista de diseños"):
        st.session_state.pop("jn_r2_project_entries", None)
        st.session_state.pop("jn_r2_delete_pending", None)
    if st.session_state.pop("jn_r2_project_deleted", False):
        st.success("Proyecto borrado.")
    actualizar = False
    try:
        if "jn_r2_project_entries" not in st.session_state:
            with closing(_client(config)) as client:
                pages = client.get_paginator("list_objects_v2").paginate(
                    Bucket=config["bucket"], Prefix=PREFIX,
                )
                objects = [
                    (item["Key"], item["LastModified"], item["ETag"])
                    for page in pages for item in page.get("Contents", [])
                    if PROJECT_KEY.fullmatch(item["Key"])
                ]
            st.session_state["jn_r2_project_entries"] = sorted(
                objects, key=lambda item: item[1], reverse=True,
            )
        projects = {key: (modified, etag) for key, modified, etag in st.session_state["jn_r2_project_entries"]}
        selected = st.selectbox(
            "Proyecto", list(projects), index=None, key="jn_r2_project",
            format_func=lambda key: etiqueta_proyecto(key, projects[key][0]),
        )
        pending = st.session_state.get("jn_r2_delete_pending")
        if pending and (selected != pending[0] or projects[selected][1] != pending[1]):
            st.session_state.pop("jn_r2_delete_pending", None)
            pending = None
        abrir_col, referencia_col, borrar_col = st.columns([2, 2, 1])
        abrir = abrir_col.button("Abrir proyecto", disabled=selected is None, type="primary")
        referenciar = referencia_col.button("Usar como referencia de solo lectura", disabled=selected is None)
        if borrar_col.button("Borrar proyecto", disabled=selected is None):
            pending = (selected, projects[selected][1])
            st.session_state["jn_r2_delete_pending"] = pending
        if pending:
            with st.container(key="jn_r2_delete_confirmation", border=True):
                st.warning(f"¿Borrar definitivamente {etiqueta_proyecto(selected, projects[selected][0])}?")
                cancelar, confirmar = st.columns(2)
                if cancelar.button("Cancelar borrado"):
                    st.session_state.pop("jn_r2_delete_pending", None)
                    st.rerun()
                if confirmar.button("Confirmar borrado", type="primary"):
                    try:
                        borrar_proyecto(config, *pending)
                    except (BotoCoreError, ClientError, ValueError, KeyError) as error:
                        st.session_state.pop("jn_r2_delete_pending", None)
                        st.error(str(error) if isinstance(error, ValueError) else "No se pudo confirmar el borrado del proyecto.")
                    else:
                        if (st.session_state.get("jn_r2_target") or {}).get("id") == selected:
                            st.session_state.pop("jn_r2_target", None)
                        st.session_state.pop("jn_r2_project_entries", None)
                        st.session_state.pop("jn_r2_delete_pending", None)
                        st.session_state["jn_r2_project_deleted"] = True
                        st.rerun()
        current = st.session_state.get("jn_piping_design") or {}
        reference = current.get("reference")
        source_key = current.get("referenceProjectKey")
        if reference:
            st.caption(f"Referencia actual · {reference['title']}")
            actualizar = st.button("Actualizar referencia", disabled=not (source_key or selected))
            if not source_key:
                st.caption("Selecciona el proyecto original en la lista para vincular esta referencia guardada.")
        if abrir or referenciar or actualizar:
            st.session_state.pop("jn_r2_delete_pending", None)
            key = (source_key or selected) if actualizar else selected
            if not PROJECT_KEY.fullmatch(key):
                raise ValueError("Proyecto inválido.")
            with closing(_client(config)) as client:
                response = client.get_object(Bucket=config["bucket"], Key=key)
                with closing(response["Body"]) as body:
                    raw = body.read(MAX_BYTES + 1)
            if len(raw) > MAX_BYTES:
                raise ValueError("El diseño supera 32 MB.")
            design = validar_piping(json.loads(raw))
            if referenciar or actualizar:
                if actualizar and design["id"] != reference["id"]:
                    st.error("Selecciona el proyecto original de la referencia para actualizarla.")
                    return
                design.pop("reference", None)
                design.pop("referenceProjectKey", None)
                st.session_state["jn_piping_reference_import"] = {
                    "token": uuid.uuid4().hex, "design": design, "projectKey": key,
                    "refreshId": reference["id"] if actualizar else None,
                }
            else:
                st.session_state["jn_r2_target"] = {
                    "id": selected, "name": unquote(selected.split("/")[1]),
                    "etag": response["ETag"], "design_id": design["id"],
                }
                st.session_state["jn_piping_design"] = design
                st.session_state["jn_piping_load_token"] = uuid.uuid4().hex
                st.session_state["jn_piping_imported"] = True
                st.session_state.pop("jn_piping_reference_import", None)
    except (BotoCoreError, ClientError, ValueError, TypeError, KeyError):
        st.error(
            "No se pudo actualizar la referencia. Comprueba que su proyecto original siga guardado."
            if actualizar else "No se pudieron consultar o abrir los diseños de R2."
        )
