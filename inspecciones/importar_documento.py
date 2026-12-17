"""Vista previa privada de la sesión. Solo modifica el formulario al confirmar."""
import re
from uuid import uuid4

import streamlit as st
from . import fotos_visuales as fv
from .agregar_equipo import planificar, anexar
from .capacidad_visual import empaquetar
from .importar_informe import aplicar, normalizar
from .normalizar import SECCIONES, construir, extraer
from .temas import leer_punto, numerados


def encabezado(texto):
    campos = {"tag":"tag", "unidad":"unidad", "unidad / planta":"unidad",
              "descripcion":"descripcion", "motivo":"motivo", "alcance":"alcance"}
    partes = re.split(r"(?i)\b(TAG|Unidad(?: / Planta)?|Descripci[oó]n|Motivo|Alcance|ACA|OT|Fecha)\s*:", texto)
    datos = {}
    for k, v in zip(partes[1::2], partes[2::2]):
        nombre = campos.get(normalizar(k))
        if nombre and v.strip():
            datos[nombre] = " ".join(v.split())
    return datos


def integrar(estado, plantas, datos, secciones, fotos, agregar):
    plan = planificar(estado, secciones) if agregar else {}
    final = {}
    for n in range(1, 5):
        anteriores = [leer_punto(estado, n, i+1) for i in range(estado.get(f"cant_subpuntos_sec_{n}", 0))]
        final[n] = anteriores+[p for _,p in plan.get(n, [])] if agregar else secciones.get(n, anteriores)
    empaquetar(final)
    cambios = {}
    if agregar:
        anexar(cambios, plan)
    else:
        aplicar(cambios, plantas, datos, secciones)
    actuales = list(estado.get(fv.FOTOS, []))
    ids = set(estado.get("fotos_manuales", ()))
    for blob, pie in fotos:
        cambios[f"img_resguardada_{len(actuales)}"] = pie
        actuales.append((blob, pie))
        ids.add(fv.huella(blob))
    if fotos:
        cambios[fv.FOTOS] = actuales
        cambios["fotos_manuales"] = ids
    if "unidad" in datos and not agregar:
        estado.pop("unidad", None)
    estado.update(cambios)
    for key in ("zip_visual", "exportacion_visual", "guardado_visual"):
        estado.pop(key, None)


def cerrar():
    st.session_state.pop("norm_previa", None)
    st.session_state["norm_id"] = uuid4().hex


def panel(plantas):
    estado = st.session_state
    if "norm_ok" in estado:
        st.success(estado.pop("norm_ok"))
    clave = "norm_"+estado.setdefault("norm_id", uuid4().hex)
    with st.expander("Importar y normalizar Word o PDF", expanded="norm_previa" in estado, key=clave+"_panel", on_change="rerun"):
        st.caption("DOC, DOCX o PDF con texto · hasta 40 MB. Revisa las secciones y las fotos antes de aplicar. No se importan firmas como responsables ni se guarda automáticamente.")
        if "norm_previa" not in estado:
            file = st.file_uploader("Informe de origen", type=["doc","docx","pdf"], key=clave+"_file")
            if not file or not st.button("Preparar vista previa", key=clave+"_leer"):
                return
            try:
                with st.spinner("Leyendo títulos, texto y fotografías…"):
                    resultado = extraer(file.getvalue(), file.name.rsplit(".",1)[-1].lower(), fv.optimizar)
                estado["norm_previa"] = (file.name, resultado)
            except ValueError as exc:
                st.error(str(exc))
                return
            except Exception:
                st.error("No se pudo leer el informe. Prueba una copia DOCX o un PDF con texto sin contraseña.")
                return
            st.rerun()
        nombre, (filas, imagenes, cab, pies, avisos) = estado["norm_previa"]
        st.text(nombre)
        if st.button("Descartar vista previa y elegir otro archivo", key=clave+"_cancelar"):
            cerrar()
            st.rerun()
        for aviso in avisos:
            st.warning(aviso)
        if pies:
            with st.expander(f"Títulos del registro fotográfico ({len(pies)})", expanded=not imagenes):
                texto_pies = "\n".join(pies)
                st.text(texto_pies)
                st.download_button("Descargar títulos en TXT", texto_pies.encode("utf-8-sig"),
                                   "Titulos_fotograficos.txt", "text/plain", key=clave+"_pies")
        if not imagenes:
            st.info("No se detectaron imágenes recuperables. Puedes importar el texto y conservar las fotos del borrador.")
        existente = any(estado.get(f"cant_subpuntos_sec_{n}") for n in range(1,5))
        agregar = st.radio("Cómo incorporar el documento", ["Agregar al borrador", "Reemplazar secciones seleccionadas"],
                           index=0 if existente else 1, key=clave+"_modo").startswith("Agregar")
        datos = {}
        if cab:
            with st.expander("Encabezado de origen"):
                st.text(cab[:5000])
            if not agregar and st.checkbox("Importar campos del encabezado", key=clave+"_cab"):
                base = encabezado(cab)
                for k, etiqueta in (("tag","TAG"),("unidad","Unidad"),("descripcion","Descripción"),("motivo","Motivo"),("alcance","Alcance")):
                    valor = st.text_input(etiqueta+" de origen", base.get(k,""), key=clave+"_h"+k)
                    if valor.strip():
                        datos[k] = valor.strip()
        secciones, plan = {}, {}
        if filas and st.checkbox("Incorporar texto", True, key=clave+"_txt"):
            st.caption("Edita el orden y los títulos. Cada tema se coloca bajo el título anterior de su sección. La numeración se genera al aplicar.")
            edit = st.data_editor(filas, key=clave+"_tabla", num_rows="dynamic", hide_index=True,
                column_config={"Sección":st.column_config.SelectboxColumn(options=SECCIONES, required=True),
                               "Tipo":st.column_config.SelectboxColumn(options=["Título","Tema"], required=True),
                               "Texto":st.column_config.TextColumn(width="large")})
            try:
                secciones = construir(edit)
            except ValueError as exc:
                st.error(str(exc))
                return
            opciones = sorted(secciones)
            elegidas = st.multiselect("Secciones a incorporar", opciones, default=opciones,
                                     format_func=lambda n:SECCIONES[n-1], key=clave+"_secciones")
            secciones = {n:secciones[n] for n in elegidas}
            try:
                plan = planificar(estado, secciones) if agregar else {}
            except ValueError as exc:
                st.error(str(exc))
                return
            with st.expander("Revisar texto completo y numeración final"):
                for n, lista in secciones.items():
                    puntos = [p for _, p in plan.get(n, [])] if agregar else lista
                    inicio = estado.get(f"cant_subpuntos_sec_{n}", 0)+1 if agregar else 1
                    st.write(f"{n}. {SECCIONES[n-1]}")
                    for num, punto in numerados(n, puntos, inicio):
                        st.text(num+" "+punto["titulo"]+"\n"+punto["contenido"])
                if agregar and not plan:
                    st.info("No hay puntos nuevos. Los duplicados exactos se omiten.")
        elegidas = []
        previas = estado.get(fv.FOTOS, [])
        existentes = {fv.huella(b) for b, _ in previas}
        if imagenes and st.checkbox("Incorporar fotografías", True, key=clave+"_fotos"):
            st.caption("Desmarca firmas, logotipos y esquemas. Revisa el orden y los títulos sugeridos. Las fotos existentes se conservan.")
            cols = st.columns(2)
            for i, foto in enumerate(imagenes):
                with cols[i%2]:
                    k = clave+"_foto_"+str(i)
                    blob = foto["datos"]
                    st.image(blob, width=240)
                    usar = st.checkbox(f"Incluir imagen {i+1} · {foto['origen']}",
                        bool(foto["probable"] and foto["pie"] and fv.huella(blob) not in existentes), key=k+"i")
                    orden = st.number_input("Posición relativa", min_value=1, value=i+1, key=k+"o")
                    pie = st.text_input("Pie de foto", foto["pie"], key=k+"p")
                    if usar:
                        elegidas.append((orden,i,blob,pie.strip()))
        fotos = [(b,p) for _,_,b,p in sorted(elegidas)]
        if fotos:
            st.write("Numeración de las fotos nuevas")
            for j, (_, pie) in enumerate(fotos, len(previas)+1):
                st.text(f"{j}. {pie or '(sin título)'}")
            st.info("Comprueba las referencias a fotos en el texto. Se conserva la numeración escrita por el autor.")
        if not (secciones or fotos or datos):
            return
        if agregar and not fotos and not plan:
            return
        if not agregar:
            st.warning("Se sustituirán únicamente las secciones elegidas y los campos de encabezado seleccionados. Las fotos se añaden al final.")
        st.caption("Se conservan el número de informe, la fecha, OT, responsables y firmas actuales. Revísalos antes de guardar.")
        ok = st.checkbox("Revisé el destino, el contenido y las fotos del borrador", key=clave+"_ok")
        if st.button("Aplicar importación al borrador", disabled=not ok, key=clave+"_aplicar", type="primary"):
            try:
                integrar(estado, plantas, datos, secciones, fotos, agregar)
            except ValueError as exc:
                st.error(str(exc))
                return
            cerrar()
            estado["norm_ok"] = f"Importación aplicada al borrador. Fotos agregadas: {len(fotos)}. Revisa el resultado antes de guardar."
            st.rerun()
