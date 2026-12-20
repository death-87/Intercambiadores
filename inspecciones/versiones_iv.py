"""Versiones de texto independientes de la fila editable de HISTORIAL_INFORMES."""
import hashlib
import json
import re
from datetime import datetime, timezone
from uuid import uuid4
from zoneinfo import ZoneInfo

HOJA = "VERSIONES_IV"
COLUMNAS = ["ID", "Informe", "Fecha Chile", "Usuario", "Evento", "SHA256", "Partes", "JSON"]


def codificar(datos):
    return json.dumps(datos, ensure_ascii=False, sort_keys=True, default=str)


def digest(texto):
    return hashlib.sha256(texto.encode()).hexdigest()


def abrir(libro, crear=False):
    from gspread.exceptions import WorksheetNotFound
    try:
        return libro.worksheet(HOJA)
    except WorksheetNotFound:
        if not crear:
            return None
        try:
            hoja = libro.add_worksheet(title=HOJA, rows=100, cols=20)
        except Exception:
            return libro.worksheet(HOJA)
        hoja.update(range_name="A1:H1", values=[COLUMNAS], value_input_option="RAW")
        return hoja


def leer(hoja, fila, uid):
    valores = hoja.get(f"A{fila}:{columna(hoja.col_count)}{fila}")
    if not valores or len(valores[0]) < 8 or valores[0][0] != uid:
        raise ValueError("Versión no localizada")
    row = valores[0]
    partes = row[7:]
    if len(partes) != int(row[6]) or any(not x.startswith("|") for x in partes):
        raise ValueError("Versión incompleta")
    contenido = "".join(x[1:] for x in partes)
    if digest(contenido) != row[5]:
        raise ValueError("Versión alterada")
    return json.loads(contenido)


def columna(n):
    letras = ""
    while n:
        n, r = divmod(n - 1, 26)
        letras = chr(65 + r) + letras
    return letras


def guardar(hoja, contenido, usuario, evento):
    if hoja.row_values(1)[:8] != COLUMNAS:
        raise ValueError("Revisar cabecera de VERSIONES_IV")
    uid = uuid4().hex
    fecha = datetime.now(timezone.utc).astimezone(ZoneInfo("America/Santiago")).isoformat(timespec="seconds")
    partes = ["|" + contenido[i:i+22000] for i in range(0, len(contenido), 22000)]
    numero = json.loads(contenido)["datos"]["num_informe"].strip()
    fila = [uid, numero, fecha, usuario, evento, digest(contenido), str(len(partes)), *partes]
    if len(fila) > hoja.col_count:
        hoja.add_cols(len(fila) - hoja.col_count)
    res = hoja.append_row(fila, value_input_option="RAW", insert_data_option="INSERT_ROWS")
    indice = int(re.search(r"!A(\d+):", res["updates"]["updatedRange"])[1])
    if leer(hoja, indice, uid) != json.loads(contenido):
        raise ValueError("No se pudo verificar la copia")
    return fecha


def texto(v):
    d = v["datos"]
    lineas = [f"{k}: {d.get(c, '')}" for k, c in (
        ("TAG", "tag"), ("Unidad / Planta", "unidad"), ("Descripción", "descripcion"),
        ("Motivo", "motivo"), ("Alcance", "alcance"))]
    for n, sec in v["secciones"].items():
        if not sec["subpuntos"]:
            continue
        lineas.extend(["", f"{n}. {sec['titulo']}"])
        for i, p in enumerate(sec["subpuntos"], 1):
            for j, item in enumerate([p, *p.get("temas", [])]):
                prefijo = f"{n}.{i}" + (f".{j}" if j else "")
                lineas.extend([prefijo + " " + item["titulo"], item["contenido"]])
    lineas.extend(["", "Registro fotográfico"])
    for grupo in ("fotos", "esquemas"):
        if grupo == "esquemas":
            lineas.append("Esquemas")
        lineas.extend(f"{i}. {f['leyenda']}" for i, f in enumerate(v[grupo], 1))
    return "\n".join(lineas)


def descargas(st, v, uid):
    num = re.sub(r"[^\w-]", "_", v["datos"]["num_informe"])
    base = f"IV_{num}_{uid}"
    st.download_button("Descargar TXT", texto(v), base + ".txt", "text/plain", key=base+"txt")
    st.download_button("Descargar datos JSON", codificar(v), base + ".json", "application/json", key=base+"json")


def panel(st, conectar, contenido, manual, hoja_versiones=None):
    estado = st.session_state
    usuario = estado["usuario_actual"]
    v = json.loads(contenido)
    num = v["datos"]["num_informe"].strip()
    activo = st.checkbox("Guardar versiones automáticas en Google Sheets", value=True, key="iv_versionar")
    st.caption("Con número de informe, guarda los cambios al confirmar campos y al preparar PDF y Word. "
               "Incluye texto, títulos y referencias. Para conservar imágenes usa también el resguardo de fotos y esquemas.")
    if not activo or not num:
        st.warning("Sin copia automática. Activa la opción e ingresa el número del informe.")
        return
    clave = (usuario, digest(contenido))

    def copia(evento):
        try:
            hoja = hoja_versiones() if hoja_versiones else abrir(conectar(), True)
            fecha = guardar(hoja, contenido, usuario, evento)
        except Exception:
            if hoja_versiones:
                hoja_versiones.clear()
            st.error("Copia sin verificar. Descarga ahora el TXT y el JSON y revisa la conexión o permisos de VERSIONES_IV.")
            descargas(st, v, "local_"+evento)
            return False
        estado["iv_ultima_version"] = (clave, fecha)
        estado.pop("iv_lista_versiones", None)
        estado.pop("iv_vista_version", None)
        return True

    ultima = estado.get("iv_ultima_version")
    if manual or not ultima or ultima[0] != clave:
        if not copia("Resguardo" if manual else "Edición"):
            st.button("Reintentar copia", key="iv_reintentar")
    ultima = estado.get("iv_ultima_version")
    if ultima and ultima[0] == clave:
        st.success("Versión verificada en Google Sheets · " + ultima[1])
    with st.expander("Recuperar versiones anteriores"):
        st.caption("Descarga la versión y revisa el TXT antes de importarlo. El TXT omite las tablas. El JSON conserva las tablas y los campos incompletos. Para restaurar el informe con sus tablas usa el respaldo completo.")
        if st.button("Consultar versiones de este informe"):
            estado.pop("iv_lista_versiones", None)
            try:
                hoja = abrir(conectar())
                filas = hoja.get("A2:E") if hoja is not None else []
                estado.pop("iv_vista_version", None)
                opciones = {f"{r[2]} · {r[3]} · {r[4]} · {r[0][:8]}": (i, r[0])
                            for i, r in enumerate(filas, 2) if len(r) >= 5 and r[1].strip().upper() == num.upper()
                            and (usuario == "jnavarrete" or r[3] == usuario)}
                estado["iv_lista_versiones"] = (usuario, num, opciones)
            except Exception:
                st.error("No se pudo consultar el historial de versiones.")
        lista = estado.get("iv_lista_versiones")
        if lista and lista[:2] == (usuario, num):
            if lista[2]:
                nombre = st.selectbox("Fecha y autor", list(reversed(lista[2])))
                fila, uid = lista[2][nombre]
                try:
                    vista = estado.get("iv_vista_version")
                    if not vista or vista[:3] != (usuario, num, uid):
                        anterior = leer(abrir(conectar()), fila, uid)
                        estado["iv_vista_version"] = (usuario, num, uid, anterior)
                    else:
                        anterior = vista[3]
                    if anterior["datos"]["num_informe"].strip().upper() != num.upper():
                        raise ValueError()
                    st.text(texto(anterior))
                    descargas(st, anterior, uid)
                except Exception:
                    st.error("No se pudo verificar esta versión. Actualiza la lista o elige otra.")
            else:
                st.info("No hay versiones disponibles para este número.")
    return copia
