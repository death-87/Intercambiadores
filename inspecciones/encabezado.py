"""Campos de identificación compartidos por los informes de inspección."""
from datetime import date, datetime
from zoneinfo import ZoneInfo

import streamlit as st


def encabezado_informe(df_equipos, plantas, estado, clave=str, *, compacto=False):
    with st.container(gap="small"):
        st.markdown("#### 1. Encabezado e Identificación")
        tiene_equipos = not df_equipos.empty
        tags = df_equipos["TAG"].tolist() if tiene_equipos else []
        with st.container(horizontal=True, gap="small", vertical_alignment="bottom"):
            seleccionado = st.selectbox(
                "Buscar TAG en base de equipos", tags, index=None, key=clave("buscar_equipo"),
                width=242, disabled=not tiene_equipos, placeholder="Selecciona un equipo",
            )
            aplicar = st.button("Aplicar equipo seleccionado", disabled=not seleccionado)
        if aplicar and seleccionado:
            equipo = df_equipos[df_equipos["TAG"] == seleccionado].iloc[0]
            unidad = equipo["UNIDAD"]
            estado["unidad"] = unidad
            estado["unidad_selector"] = unidad if unidad in plantas else ""
            estado["unidad_manual"] = "" if unidad in plantas else unidad
            estado["descripcion"] = equipo["DESCRIPCIÓN"] if "DESCRIPCIÓN" in equipo else equipo["DESCRIPCION"]
            estado["aca"] = equipo["ACA"]
            estado["tag"] = seleccionado

        with st.container(horizontal=True, gap="small"):
            numero = st.text_input("N.º de informe", key=clave("num_informe"), placeholder="IV-2026-001", width=140)
            fecha = st.date_input("FECHA INSPECCIÓN", key=clave("fecha"), value=date.today(), format="DD-MM-YYYY", width=165)
            tag = st.text_input("TAG", key=clave("tag"), placeholder="TAG o Varios", width=150)
            aca = st.text_input("ACA", key=clave("aca"), placeholder="ACA-2026", width=118)
            ot = st.text_input("OT", key=clave("ot"), placeholder="45001234", width=124)

        unidad = estado.get("unidad", "")
        indice = plantas.index(unidad) + 1 if unidad in plantas else 0
        with st.container(horizontal=True, gap="small"):
            unidad_select = st.selectbox("Unidad / Planta", [""] + plantas, index=indice,
                                       key=clave("unidad_selector"), width=152, placeholder="Selecciona")
            unidad_manual = st.text_input("Unidad manual", value=unidad if indice == 0 else "",
                                          key=clave("unidad_manual"), width=142)
            descripcion = st.text_input("Descripción", key=clave("descripcion"),
                                        placeholder="Columna de Fraccionamiento", width="stretch" if compacto else 294)
            motivo = st.text_input("Motivo", key=clave("motivo"),
                                   placeholder="Inspección programada", width="stretch" if compacto else 222)
        unidad_final = unidad_manual.strip() or unidad_select.strip()
        tag = tag.strip()
        if not tag and unidad_final:
            tag = "Varios"
            st.caption(f"El informe se guardará y exportará con TAG «Varios» para {unidad_final}.")
        elif not tag:
            st.caption("Para varios equipos, escribe «Varios» en TAG o indica solo la unidad o planta.")
        alcance = st.text_area("Alcance", key=clave("alcance"), height=70, width="stretch" if compacto else 834,
                               placeholder="Describe el alcance de la inspección")
    return numero, fecha, tag, aca, ot, unidad_final, descripcion, motivo, alcance


def datos_envio(clave=str):
    st.markdown("#### Datos de envío")
    with st.container(horizontal=True, gap="small"):
        fecha = st.date_input("Fecha de envío", value=datetime.now(ZoneInfo("America/Santiago")).date(),
                              key=clave("fecha_envio"), format="DD-MM-YYYY", width=175)
        revision = st.number_input("Revisión", min_value=0, step=1, key=clave("revision_informe"), width=140)
    st.caption("Estos datos se incluyen en el PDF y en Word. La fecha de inspección se mantiene en el encabezado.")
    return {"fecha_envio": fecha.strftime("%d/%m/%Y"), "revision_informe": revision}


def restaurar_envio(estado, envio):
    """Los informes anteriores no tienen datos de envío."""
    estado["revision_informe"] = envio.get("revision_informe", 0)
    estado.pop("fecha_envio", None)
    if envio.get("fecha_envio"):
        estado["fecha_envio"] = datetime.strptime(envio["fecha_envio"], "%d/%m/%Y").date()

def campos_faltantes_exportacion(numero, tag, responsable):
    campos = (("número de informe", numero), ("TAG o unidad/planta", tag), ("responsable", responsable))
    return [nombre for nombre, valor in campos if not (valor or "").strip()]
