"""Ampliar el borrador en memoria sin sustituir sus datos ni sus imágenes."""
import json


def planificar(estado, secciones):
    """Devuelve los subpuntos nuevos, con su número definitivo, sin editar el estado."""
    actuales = {}
    nuevos = {}
    for n in range(1, 5):
        existentes = [
            (estado.get(f"tit_{n}_{i}", ""), estado.get(f"cont_{n}_{i}", ""))
            for i in range(1, estado.get(f"cant_subpuntos_sec_{n}", 0) + 1)
        ]
        vistos = {(t.strip(), c.strip()) for t, c in existentes}
        for titulo, contenido in secciones.get(n, []):
            par = (titulo.strip(), contenido.strip())
            if par in vistos:
                continue
            vistos.add(par)
            existentes.append(par)
            nuevos.setdefault(n, []).append((len(existentes), *par))
        actuales[n] = [dict(titulo=t, contenido=c) for t, c in existentes]
    if len(json.dumps(actuales, ensure_ascii=False, separators=(",", ":")).encode("utf-16-le")) > 100000:
        raise ValueError("El texto combinado supera el límite de guardado. Reduce el contenido antes de agregarlo.")
    return nuevos


def anexar(estado, plan):
    cambios = {}
    for n, puntos in plan.items():
        for i, titulo, cuerpo in puntos:
            cambios[f"tit_{n}_{i}"] = titulo
            cambios[f"cont_{n}_{i}"] = cuerpo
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
            for i, titulo, cuerpo in puntos:
                st.text(f"{n}.{i} {titulo}\n{cuerpo}")
    if st.button("Agregar al informe", key=clave+"_agregar", type="primary"):
        anexar(st.session_state, plan)
        st.success(f"Se agregaron {total} subpuntos. Revisa el formulario y pulsa «Resguardar informe, fotos y esquemas».")
