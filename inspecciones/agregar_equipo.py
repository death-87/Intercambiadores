"""Ampliar el borrador en memoria sin sustituir sus datos ni sus imágenes."""
import json

from .temas import leer_punto, numerados, restaurar


def _firma(punto):
    return (punto["titulo"].strip(), punto["contenido"].strip(),
            tuple(_firma(tema) for tema in punto.get("temas", [])))


def planificar(estado, secciones):
    """Calcula el nuevo número de cada equipo, sin modificar el borrador."""
    actuales = {}
    nuevos = {}
    for n in range(1, 5):
        existentes = [leer_punto(estado, n, i)
                      for i in range(1, estado.get(f"cant_subpuntos_sec_{n}", 0) + 1)]
        vistos = {_firma(p) for p in existentes}
        for dato in secciones.get(n, []):
            punto = dato if isinstance(dato, dict) else dict(titulo=dato[0], contenido=dato[1])
            firma = _firma(punto)
            if firma in vistos:
                continue
            vistos.add(firma)
            existentes.append(punto)
            nuevos.setdefault(n, []).append((len(existentes), punto))
        actuales[n] = existentes
    if len(json.dumps(actuales, ensure_ascii=False, separators=(",", ":")).encode("utf-16-le")) > 100000:
        raise ValueError("El texto combinado supera el límite de guardado. Reduce el contenido antes de agregarlo.")
    return nuevos


def anexar(estado, plan):
    cambios = {}
    for n, puntos in plan.items():
        for i, punto in puntos:
            restaurar(cambios, n, i, punto)
            cambios[f"cant_subpuntos_sec_{n}"] = i
    if cambios:
        estado.update(cambios)
        estado.pop("exportacion_visual", None)


def modo_agregar(clave):
    import streamlit as st
    existente = any(st.session_state.get(f"cant_subpuntos_sec_{n}") for n in range(1, 5))
    opcion = st.radio("Destino de la importación",
                      ["Agregar equipo al informe existente", "Reemplazar contenido"],
                      index=0 if existente else 1, key=clave+"_destino")
    if opcion.startswith("Agregar"):
        st.caption("Se conservan el encabezado, las fotos, los esquemas y todos los subpuntos. "
                   "Revisa el TAG general, la fecha y las referencias a fotos en el texto nuevo.")
        return True
    return False


def mostrar_agregado(secciones, clave):
    import streamlit as st
    try:
        plan = planificar(st.session_state, secciones)
    except ValueError as exc:
        st.error(str(exc))
        return
    total = sum(map(len, plan.values()))
    omitidos = sum(map(len, secciones.values())) - total
    if omitidos:
        st.info(f"Subpuntos idénticos omitidos en su sección: {omitidos}.")
    if not total:
        return
    st.markdown(f"**Vista previa · {total} subpuntos nuevos**")
    with st.container(height=300):
        for n, puntos in plan.items():
            for i, punto in puntos:
                for numero, item in numerados(n, [punto], i):
                    st.text(f"{numero} {item['titulo']}\n{item['contenido']}")
    if st.button("Agregar al informe", key=clave+"_agregar", type="primary"):
        anexar(st.session_state, plan)
        st.success(f"Se agregaron {total} subpuntos. Revisa el formulario y pulsa «Resguardar informe, fotos y esquemas».")
