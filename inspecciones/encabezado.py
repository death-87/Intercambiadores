"""Campos de identificación compartidos por los informes de inspección."""
from datetime import date

import streamlit as st


def encabezado_informe(df_equipos, plantas, estado, clave=str):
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
            fecha = st.date_input("Fecha", key=clave("fecha"), value=date.today(), format="DD-MM-YYYY", width=142)
            tag = st.text_input("TAG", key=clave("tag"), placeholder="C-1302", width=120)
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
                                        placeholder="Columna de Fraccionamiento", width=294)
            motivo = st.text_input("Motivo", key=clave("motivo"),
                                   placeholder="Inspección programada", width=222)
        alcance = st.text_area("Alcance", key=clave("alcance"), height=70, width=834,
                               placeholder="Describe el alcance de la inspección")
    return numero, fecha, tag, aca, ot, unidad_manual.strip() or unidad_select, descripcion, motivo, alcance
