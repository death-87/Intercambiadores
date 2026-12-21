"""Temas opcionales dentro de un subpunto del informe visual."""
from . import fotos_apoyo as fa


def numerados(seccion, puntos, inicio=1):
    for i, punto in enumerate(puntos, inicio):
        yield f"{seccion}.{i}", punto
        for j, tema in enumerate(punto.get("temas", []), 1):
            yield f"{seccion}.{i}.{j}", tema


def restaurar(estado, n, i, punto):
    base = f"{n}_{i}"
    estado[f"tabla_{base}"] = punto.get("tabla")
    temas = punto.get("temas", [])
    estado[f"cant_temas_{base}"] = len(temas)
    for j, item in enumerate([punto, *temas]):
        sufijo = f"{base}_{j}" if j else base
        estado[f"tit_{sufijo}"] = item.get("titulo", "")
        estado[f"cont_{sufijo}"] = item.get("contenido", "")
        estado[fa.PREF+sufijo] = item.get("fotos_apoyo", [])


def leer_punto(estado, n, i):
    base = f"{n}_{i}"

    def leer(sufijo):
        punto = dict(titulo=estado.get(f"tit_{sufijo}", ""),
                     contenido=estado.get(f"cont_{sufijo}", ""))
        if estado.get(fa.PREF+sufijo):
            punto["fotos_apoyo"] = estado[fa.PREF+sufijo]
        return punto

    punto = leer(base)
    if estado.get(f"tabla_{base}"):
        punto["tabla"] = estado[f"tabla_{base}"]
    cantidad = estado.get(f"cant_temas_{base}", 0)
    if cantidad:
        punto["temas"] = [leer(f"{base}_{j}") for j in range(1, cantidad + 1)]
    return punto


def editar_temas(n, i):
    import streamlit as st
    estado = st.session_state
    base = f"{n}_{i}"
    clave = f"cant_temas_{base}"
    cantidad = estado.get(clave, 0)

    def agregar():
        nuevo = estado.get(clave, 0) + 1
        estado[clave] = nuevo
        estado[f"tit_{base}_{nuevo}"] = ""
        estado[f"cont_{base}_{nuevo}"] = ""
        estado.pop("exportacion_visual", None)

    def quitar():
        estado.pop(fa.PREF+f"{base}_{estado[clave]}", None)
        estado[clave] -= 1
        estado.pop("exportacion_visual", None)

    for j in range(1, cantidad + 1):
        numero = f"{n}.{i}.{j}"
        _, izq, der = st.columns([0.08, 1, 4])
        izq.text_input(f"Tema ({numero})", key=f"tit_{base}_{j}", placeholder="Ej. Soportes")
        der.text_area(f"Detalle ({numero})", key=f"cont_{base}_{j}", height=90)
        fa.editor(st, f"{base}_{j}")
    with st.container(horizontal=True):
        st.button(f"＋ Agregar tema {n}.{i}.{cantidad+1}", key=f"tema_add_{base}", on_click=agregar)
        if cantidad:
            st.button(f"Quitar tema {n}.{i}.{cantidad}", key=f"tema_del_{base}", on_click=quitar)
