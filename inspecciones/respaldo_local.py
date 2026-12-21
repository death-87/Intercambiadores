"""Copia portátil del borrador visual. No serializa credenciales ni firmas."""
from inspecciones.tablas_excel import validar
from inspecciones import fotos_apoyo as fa
import json
import re
from datetime import date
from io import BytesIO
from zipfile import ZipFile
from PIL import Image
import streamlit as st
from inspecciones.anotaciones import validar_marcas, clave_foto
from inspecciones.fotos_visuales import huella

CAMPOS = set(("num_informe ot fecha fecha_envio revision_informe unidad tag descripcion aca motivo alcance "
              "inspector_firma unidad_selector unidad_manual iv_ingeniero iv_solicitante iv_distribucion "
              "INFORME_VISUAL_formato INFORME_VISUAL_sigla").split())
PATRON = re.compile(r"cant_subpuntos_sec_[1-4]|cant_temas_[1-4]_\d+|tabla_[1-4]_\d+|(?:tit|cont)_[1-4]_\d+(?:_\d+)?|iv_(?:ancho|vertical|distribucion)_\d+")
GRUPOS = (("imagenes_cargadas_resguardo","img_resguardada","marcas_visuales","fotos_manuales"),
          ("esquemas_cargados_resguardo","esq_resguardado","capas_esquemas","esquemas_manuales"))


def permitido(k):
    return k in CAMPOS or PATRON.fullmatch(k) or fa.KEY.fullmatch(k)


def crear(e):
    datos = {"version": 1, "campos": {k:e[k] for k in e if permitido(k)}}
    buf = BytesIO()
    with ZipFile(buf,"w") as z:
        for lista, pref, capas, _ in GRUPOS:
            datos[lista] = []
            for i,(b,pie) in enumerate(e.get(lista, [])):
                if not b and pref == "img_resguardada":
                    datos["version"] = 2
                    datos[lista].append([e.get(f"{pref}_{i}",pie), {}, None])
                    continue
                z.writestr(f"{pref}/{i}.img", b)
                capa = e.get(capas,{}).get(clave_foto(i,b),{})
                datos[lista].append([e.get(f"{pref}_{i}",pie),capa,huella(b)])
        ids = fa.ids_campos(datos["campos"])
        if ids:
            datos["version"] = 3
            for sha in sorted(ids):
                z.writestr(f"fotos_apoyo/{sha}.img", e[fa.BANCO][sha])
        z.writestr("informe.json",json.dumps(datos,ensure_ascii=False,default=date.isoformat))
    return buf.getvalue()


def leer(blob):
    with ZipFile(BytesIO(blob)) as z:
        if sum(x.file_size for x in z.infolist()) > 200*1024**2 or z.getinfo("informe.json").file_size > 12*1024**2:
            raise ValueError()
        d = json.loads(z.read("informe.json"))
        e = d["campos"]
        if d["version"] not in (1, 2, 3) or not isinstance(e,dict):
            raise ValueError()
        for k,v in e.items():
            if not permitido(k):
                raise ValueError()
            if fa.KEY.fullmatch(k):
                fa.validar(v)
            elif k in ("fecha","fecha_envio"):
                e[k] = date.fromisoformat(v)
            elif k.startswith(("cant_","iv_ancho_","iv_vertical_","revision_informe")):
                if type(v) is not int or not (-15 if k.startswith("iv_vertical_") else 0) <= v <= 1000:
                    raise ValueError()
            elif k.startswith("tabla_") and v is not None:
                validar(v)
            elif not isinstance(v,str) and v is not None:
                raise ValueError()
        if sum(v for k,v in e.items() if k.startswith("cant_")) > 2000:
            raise ValueError()
        for lista,pref,capas,ids in GRUPOS:
            e[lista], e[capas], e[ids] = [],{},set()
            for i,(pie,capa,firma) in enumerate(d[lista]):
                if firma is None and d["version"] >= 2 and pref == "img_resguardada":
                    if not isinstance(pie, str) or capa != {}:
                        raise ValueError()
                    e[lista].append((b"", pie))
                    e[f"{pref}_{i}"] = pie
                    continue
                b = z.read(f"{pref}/{i}.img")
                if huella(b)!=firma or not isinstance(pie,str) or capa.get("giro",0) not in range(4):
                    raise ValueError()
                validar_marcas(capa.get("marcas",[]))
                with Image.open(BytesIO(b)) as im:
                    if im.width*im.height > 50000000:
                        raise ValueError()
                    im.load()
                e[lista].append((b,pie))
                e[ids].add(firma)
                e[capas][clave_foto(i,b)] = capa
                e[f"{pref}_{i}"] = pie
        ids = fa.ids_campos(e)
        if ids and d["version"] != 3:
            raise ValueError("El respaldo no contiene fotos de apoyo.")
        banco = {}
        for sha in ids:
            nombre = f"fotos_apoyo/{sha}.img"
            if z.getinfo(nombre).file_size > fa.MAX_BYTES:
                raise ValueError("Foto de apoyo demasiado grande.")
            b = z.read(nombre)
            if huella(b) != sha:
                raise ValueError("Foto de apoyo dañada.")
            with Image.open(BytesIO(b)) as im:
                if im.format != "JPEG" or im.width * im.height > 2048**2:
                    raise ValueError("Formato de foto de apoyo inválido.")
                im.load()
            banco[sha] = b
        e[fa.BANCO] = banco
    return e


def restaurar(limpiar, cambios):
    limpiar()
    e = st.session_state
    for k in list(e):
        if permitido(k) and k not in cambios:
            del e[k]
    e.update(cambios)
    e.pop("aviso_nuevo_informe",None)
    e["iv_restaurado"] = True
    e["iv_version_zip"] = e.get("iv_version_zip",0)+1


def panel(limpiar):
    e = st.session_state
    if e.pop("iv_restaurado",False):
        st.success("Borrador restaurado localmente. Revisa los datos antes de guardar.")
    with st.expander("Respaldo completo del borrador · Descargar o restaurar"):
        st.caption("Incluye texto, tablas, títulos sin imagen, fotos cargadas, títulos, esquemas, anotaciones y ajustes. Las firmas adjuntas y enlaces de Drive quedan fuera. Descarga otra copia después de editar.")
        if st.button("Preparar respaldo completo"):
            try:
                blob = crear(e)
                leer(blob)
                nombre = re.sub(r"[^\w-]", "_", str(e.get("num_informe") or "borrador"))
                st.download_button("Descargar respaldo completo",blob,f"IV_{nombre}_JN.zip","application/zip",on_click="ignore")
            except Exception:
                st.error("No se pudo validar la copia. Revisa las imágenes, campos y tamaño del informe.")
        archivo = st.file_uploader("Restaurar ZIP generado aquí",type="zip",key="iv_zip_"+str(e.get("iv_version_zip",0)))
        if archivo:
            try:
                datos = leer(archivo.getvalue())
            except Exception:
                st.error("ZIP incompatible o dañado. El borrador se conserva.")
                return
            n,m = [len(datos[g[0]]) for g in GRUPOS]
            pendientes = sum(not b for b, _ in datos[GRUPOS[0][0]])
            st.text(f"Informe {datos.get('num_informe','')} · {datos.get('tag','')} · {n-pendientes} fotos · {pendientes} pendientes · {m} esquemas")
            ok = st.checkbox("Confirmo reemplazar el borrador abierto, incluidas las fotos. El historial se conserva.",key="ok_"+huella(archivo.getvalue()))
            st.button("Restaurar borrador",disabled=not ok,on_click=restaurar,args=(limpiar,datos))
