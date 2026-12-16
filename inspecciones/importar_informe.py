"""Carga local de borradores estructurados. No escribe en Drive ni en Sheets."""
import hashlib
import json
import re
import unicodedata

import streamlit as st

from inspecciones.temas import restaurar, numerados
from inspecciones.agregar_equipo import modo_agregar, mostrar_agregado


CAMPOS = {"TAG": "tag", "Unidad / Planta": "unidad", "Descripción": "descripcion",
          "Motivo": "motivo", "Alcance": "alcance"}
SECCIONES = ("Antecedentes", "Conclusiones", "Resultados de la inspección", "Recomendaciones")
PLANTILLA = """TAG: [equipo]
Unidad / Planta: [unidad]
Descripción: [descripción]
Motivo: [motivo]
Alcance: [alcance]

1. Antecedentes
1.1 [Equipo]
1.1.1 Soportes
[Contenido]
1.1.2 Roscas
[Contenido]

2. Conclusiones
2.1 [Título]
[Contenido]

3. Resultados de la inspección
3.1 [Título]
[Contenido]

3.2 [Título]
[Contenido]

4. Recomendaciones
4.1 Recomendaciones generales de planta
[Medidas comunes a todos los equipos]
4.2 [Equipo]
4.2.1 Soportes y anclajes
[Acción específica]
4.2.2 Conexiones roscadas
[Acción específica]
4.3 [Segundo equipo]
4.3.1 Puesta a tierra
[Acción específica]
"""


def normalizar(texto):
    return " ".join("".join(c for c in unicodedata.normalize("NFD", texto.lower())
                            if not unicodedata.combining(c)).split())


def analizar(texto, *, agregar=False):
    inicio = {}
    if len(texto) > 50000 or re.search(r"[\x00-\x08\x0b\x0c\x0e-\x1f]", texto):
        raise ValueError("Usa texto válido de hasta 50.000 caracteres.")
    etiquetas = {normalizar(k): v for k, v in CAMPOS.items()}
    etiquetas.update({"unidad": "unidad", "unidad/planta": "unidad", "planta": "unidad"})
    datos, secciones = {}, {}
    campo = seccion = punto = None
    for n, linea in enumerate(texto.lstrip("\ufeff").splitlines(), 1):
        limpio = re.sub(r"^#{1,6}\s+", "", linea.strip()).replace("**", "").strip()
        clave = normalizar(limpio)
        if clave.startswith(("guia para el inspector", "registro fotografico", "registros fotograficos")):
            break
        grupo = re.fullmatch(r"(\d+)[.)]?\s+([^|]+?)(?:\s*\|.*)?", clave)
        if grupo:
            num = int(grupo[1])
            nombre = grupo[2].strip().rstrip(":")
            if num == 5 and nombre.startswith("registro"):
                break
            if not 1 <= num <= 4 or nombre != normalizar(SECCIONES[num-1]):
                raise ValueError(f"Línea {n}: revisa el título de sección según la plantilla.")
            if num in secciones:
                raise ValueError(f"Sección {num} duplicada.")
            secciones[num] = []
            seccion, campo, punto = num, None, None
            continue
        tema = re.fullmatch(r"(\d+)\.(\d+)\.(\d+)[.)]?\s+(.+)", limpio)
        if tema:
            if (not punto or seccion != int(tema[1])
                    or int(tema[2]) != inicio[seccion] + len(secciones[seccion]) - 1):
                raise ValueError(f"Línea {n}: coloca el tema debajo de su subpunto.")
            temas = secciones[seccion][-1].setdefault("temas", [])
            if int(tema[3]) != len(temas) + 1:
                raise ValueError(f"Línea {n}: numera los temas de cada equipo desde 1 y sin saltos.")
            punto = {"titulo": tema[4].strip(), "contenido": ""}
            temas.append(punto)
            continue
        sub = re.fullmatch(r"(\d+)\.(\d+)[.)]?\s+(.+)", limpio)
        if sub:
            primero = inicio.setdefault(seccion, int(sub[2]) if agregar else 1)
            if seccion != int(sub[1]) or primero < 1 or int(sub[2]) != len(secciones[seccion]) + primero:
                raise ValueError(f"Línea {n}: revisa la sección y la numeración consecutiva de los subpuntos.")
            punto = {"titulo": sub[3].strip(), "contenido": ""}
            secciones[seccion].append(punto)
            continue
        if seccion:
            if punto is not None:
                punto["contenido"] += linea.strip() + "\n"
            elif limpio:
                raise ValueError(f"Línea {n}: agrega un título como {seccion}.1 seguido del contenido.")
            continue
        etiqueta, _, valor = limpio.partition(":")
        key = etiquetas.get(normalizar(etiqueta))
        if key:
            if key in datos:
                raise ValueError(f"Campo repetido en la línea {n}.")
            campo = key
            datos[key] = valor.strip()
        elif campo and limpio:
            datos[campo] = (datos[campo] + " " + limpio).strip()

    if not secciones:
        raise ValueError("No se detectaron secciones. Usa la plantilla con títulos y subpuntos numerados.")
    for num, lista in secciones.items():
        if not lista:
            raise ValueError(f"Faltan subpuntos en {num}. {SECCIONES[num-1]}.")
        for numero, p in numerados(num, lista, inicio[num]):
            p["contenido"] = p["contenido"].strip()
            if not p["contenido"] and not p.get("temas"):
                raise ValueError(f"Falta el contenido de {numero}.")
    if sum(map(len, secciones.values())) > 100 or len(json.dumps(secciones, ensure_ascii=False).encode("utf-16-le")) > 95000:
        raise ValueError("Reduce el texto o la cantidad de subpuntos para poder guardar el informe.")
    return {k: v for k, v in datos.items() if v}, secciones


def aplicar(estado, plantas, datos, secciones):
    cambios = dict(datos)
    if "unidad" in datos:
        unidad = datos["unidad"]
        # El encabezado usa unidad como valor inicial. Los widgets ya reciben el valor explícito.
        cambios.pop("unidad")
        estado.pop("unidad", None)
        cambios["unidad_selector"] = unidad if unidad in plantas else ""
        cambios["unidad_manual"] = "" if unidad in plantas else unidad
    for num, lista in secciones.items():
        cambios[f"cant_subpuntos_sec_{num}"] = len(lista)
        for i, p in enumerate(lista, 1):
            restaurar(cambios, num, i, p)
    estado.update(cambios)
    estado.pop("exportacion_visual", None)


def importar_informe(plantas):
    estado = st.session_state
    with st.expander("Importar informe desde IA"):
        st.caption("Usa un borrador numerado como la plantilla. El texto se procesa sin consultar una IA externa.")
        st.download_button("Descargar plantilla TXT", PLANTILLA.encode("utf-8-sig"),
                           "Plantilla_JNDigital.txt", "text/plain", key="ia_plantilla")
        agregar = modo_agregar("ia")
        if agregar:
            st.caption("Incluye solo las secciones necesarias. Usa números consecutivos dentro de cada sección. La vista previa indica la numeración final.")
        modo = st.radio("Origen del borrador", ["Subir TXT", "Pegar texto"], horizontal=True, key="ia_modo")
        if modo == "Subir TXT":
            archivo = st.file_uploader("Borrador del informe (.txt)", type=["txt"], key="ia_archivo")
            if not archivo:
                return
            if archivo.size > 200000:
                st.error("El archivo supera los 200 KB.")
                return
            try:
                texto = archivo.getvalue().decode("utf-8-sig")
            except UnicodeDecodeError:
                st.error("Guarda el archivo como TXT con codificación UTF-8.")
                return
        else:
            texto = st.text_area("Texto del informe", height=190, key="ia_texto")
        if not texto.strip():
            return
        try:
            datos, secciones = analizar(texto, agregar=agregar)
        except ValueError as error:
            st.error(str(error))
            return
        if agregar:
            if datos:
                st.text("Origen · " + " · ".join(str(datos[k]) for k in ("tag", "unidad") if k in datos))
            mostrar_agregado(secciones, "ia")
            return
        total = sum(map(len, secciones.values()))
        st.markdown(f"**Vista previa · {len(secciones)} secciones · {total} subpuntos**")
        with st.container(height=300):
            for etiqueta, key in CAMPOS.items():
                if key in datos:
                    st.text(f"{etiqueta}: {datos[key]}")
            for num, lista in secciones.items():
                st.markdown(f"**{num}. {SECCIONES[num-1]} ({len(lista)})**")
                for numero, p in numerados(num, lista):
                    st.text(f"{numero} {p['titulo']}\n{p['contenido']}")
        st.caption("Solo se actualizan los campos y secciones mostrados. Se conservan el número, OT, fecha, ACA, inspector, fotografías y esquemas. Revisa que correspondan al mismo equipo.")
        existentes = [et for et, k in CAMPOS.items() if k in datos and estado.get(k)]
        if ("unidad" in datos and (estado.get("unidad_manual") or estado.get("unidad_selector"))
                and "Unidad / Planta" not in existentes):
            existentes.append("Unidad / Planta")
        existentes.extend(SECCIONES[num-1] for num in secciones if estado.get(f"cant_subpuntos_sec_{num}"))
        listo = True
        if existentes:
            st.warning("Se reemplazará el contenido de " + ", ".join(existentes) + ".")
            huella = hashlib.sha256(texto.encode()).hexdigest()
            listo = st.checkbox("Confirmo el reemplazo de los campos y secciones indicados.", key=f"ia_ok_{huella}_{estado.get('ia_version', 0)}")
        if st.button("Aplicar al formulario", disabled=not listo, key="ia_aplicar"):
            aplicar(estado, plantas, datos, secciones)
            estado["ia_version"] = estado.get("ia_version", 0) + 1
            st.success(f"Se cargaron {total} subpuntos editables. Revisa el formulario antes de guardar.")
