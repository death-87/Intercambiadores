"""Importación del maestro de terreno al editor de Informe Visual."""
from datetime import date, datetime
from hashlib import sha256
from io import BytesIO
from zipfile import ZipFile


def leer(datos):
    from openpyxl import load_workbook
    if len(datos) > 12_000_000:
        raise ValueError("El maestro supera 12 MB.")
    with ZipFile(BytesIO(datos)) as z:
        if sum(f.file_size for f in z.infolist()) > 60000000:
            raise ValueError("El contenido del libro es demasiado grande.")
    libro = load_workbook(BytesIO(datos), read_only=True, data_only=True, keep_links=False)
    def filas(nombre, ancho, controles):
        if nombre not in libro.sheetnames:
            raise ValueError("Falta la hoja " + nombre)
        hoja = libro[nombre]
        if (hoja.max_row or 0) > 10000:
            raise ValueError("Hay más de 10.000 filas en " + nombre)
        it = hoja.iter_rows(min_row=4, max_row=min(hoja.max_row or 10000,10000),
                            max_col=ancho, values_only=True)
        cab = next(it, ())
        if not cab or any(cab[j] not in opciones for j, opciones in controles.items()):
            raise ValueError("Revisa las columnas del maestro en " + nombre + " (fila 4).")
        for fila in it:
            yield [v if isinstance(v,date) else str(v if v is not None else "").strip() for v in fila]
    try:
        visitas = {}
        for v in filas("Visitas",16,{0:["Visita"],1:["TAG"],3:["Planta"],9:["Puesta a tierra"]}):
            if not v[1]:
                continue
            if not v[0] or v[0] in visitas:
                raise ValueError("Hay visitas sin identificación o repetidas.")
            visitas[v[0]] = (v, [], [])
        for n, nombre, ancho, controles in [
            (1,"Roscas",34,{2:["Punto"],3:["Resultado"],5:["Componente"],26:["Tipo de conexión"],27:["Elemento de montaje"]}),
            (2,"Soportes",19,{2:["Soporte"],3:["Perno"],5:["Resultado"],11:["Silleta","Cuna"]})]:
            for a in filas(nombre,ancho,controles):
                if not any(a[3:31] if n==1 else a[4:]):
                    continue
                if a[0] not in visitas:
                    raise ValueError("Falta el TAG de la visita " + a[0] + " en " + nombre)
                visitas[a[0]][n].append(a)
        return visitas
    finally:
        libro.close()


def detalle(campos):
    return "; ".join(k+" "+v for k,v in campos if v and v.lower()!="no aplica")


def conexion(a):
    directo = a[26].casefold()=="orificio roscado directo"
    lugar = " · ".join(x for x in [a[5],a[6],a[27],a[28],a[29]] if x) or "Ubicación pendiente"
    if directo:
        tipo = "Tapón directo sin copla"
        campos = [("rosca del elemento",a[30])]
    else:
        tipo = a[26] or "Montaje por confirmar"
        campos = [("material de copla",a[7]),("pintura",a[8]),("condición mecánica de copla",a[9]),
                  ("corrosión de copla",a[11] or a[10]),("rosca de copla",a[12])]
    campos += [("tapón",a[13]),("material del tapón",a[14]),("pintura del tapón",a[15]),
               ("condición mecánica del tapón",a[16]),("corrosión del tapón",a[18] or a[17]),
               ("rosca del tapón",a[19]),("visibilidad",a[20]),("limitación",a[21]),
               ("unión",a[22]),("observación",a[23])]
    return lugar, tipo+" · "+(a[3] or "Sin resultado")+". "+detalle(campos)


def preparar(elegidas):
    secciones = {k:[] for k in range(1,5)}
    avisos = []
    for v,roscas,apoyos in elegidas:
        tag = v[1]
        secciones[1].append((tag, "Visita "+v[0]+". "+detalle([("Inspector",v[4]),("conexiones previstas",v[5]),
                              ("conexiones registradas",str(len(roscas))),("puntos de anclaje",str(len(apoyos)))])))
        if v[5]!=str(len(roscas)):
            avisos.append(tag+" · Revisar la cantidad prevista de conexiones.")
        grupos = {}
        acciones = [v[15]] if v[15] else []
        for a in roscas:
            lugar, texto = conexion(a)
            grupos.setdefault(texto,[]).append(lugar)
            if a[25]:
                acciones.append(lugar+" · "+a[25])
            if not a[3] or (a[3]=="Con hallazgo" and not a[23] and a[10]==a[17]=="Sin indicios" and a[8]=="Íntegra" and a[22]=="Sin anomalías visibles"):
                avisos.append(tag+" · "+lugar+" · Verificar el resultado y detallar el hallazgo.")
        if grupos:
            secciones[3].append((tag+" · Conexiones roscadas","\n".join(", ".join(l)+". "+t for t,l in grupos.items())))
        puntos = []
        for a in apoyos:
            lugar = " · ".join(filter(None,a[2:5]))
            puntos.append(lugar+". "+(a[5] or "Sin resultado")+". "+detalle(zip(
                ["anclaje","filetes","tuerca","proyección","arandela","cuna","placa base","deslizamiento","hormigón","grout","observación"],a[6:17])))
            if a[18]:
                acciones.append(lugar+" · "+a[18])
        if puntos:
            secciones[3].append((tag+" · Cunas y anclajes","\n".join(puntos)))
        tierra = v[9] or "Sin registro"
        secciones[3].append((tag+" · Puesta a tierra",tierra+". "+detalle(zip(["Cable","terminal","fijación","observación"],v[10:14]))))
        hall = sum(a[3]=="Con hallazgo" for a in roscas)
        ancl = sum(a[5]=="Con hallazgo" for a in apoyos)
        resumen = f"Se registraron {hall} de {len(roscas)} conexiones y {ancl} de {len(apoyos)} puntos de anclaje con hallazgos. Puesta a tierra: {tierra.lower()}."
        for campo,desc in [(10,"coplas con corrosión"),(17,"tapones con corrosión")]:
            total = sum(a[campo]=="Sí" and (campo!=10 or a[26]!="Orificio roscado directo") for a in roscas)
            if total:
                resumen += (" Se registró una copla con corrosión." if campo==10 else " Se registró un tapón con corrosión.") if total==1 else f" Se registraron {total} {desc}."
        secciones[2].append((tag,resumen))
        if acciones:
            secciones[4].append((tag,"\n".join(dict.fromkeys(acciones))))
    return secciones, avisos


def cargar(estado, plantas, elegidas, secciones):
    v = elegidas[0][0]
    unidad = v[3]
    tags = [a[0][1] for a in elegidas]
    estado.update(dict(unidad=unidad, unidad_selector=unidad if unidad in plantas else "",
                       unidad_manual="" if unidad in plantas else unidad,
                       fecha=v[2].date() if isinstance(v[2],datetime) else v[2],
                       tag=tags[0] if len(tags)==1 else "Varios",
                       descripcion="Inspección visual de uniones roscadas, cunas y anclajes",
                       motivo="Evaluar el estado visible de las conexiones, los soportes y la puesta a tierra.",
                       alcance="Inspección visual exterior de los equipos "+", ".join(tags)+"."))
    for k, subs in secciones.items():
        for j in range(1,estado.get(f"cant_subpuntos_sec_{k}",0)+1):
            for pref in ("tit","cont"):
                estado.pop(f"{pref}_{k}_{j}",None)
        estado[f"cant_subpuntos_sec_{k}"]=len(subs)
        for j,(titulo,contenido) in enumerate(subs,1):
            estado[f"tit_{k}_{j}"]=titulo
            estado[f"cont_{k}_{j}"]=contenido
    estado.pop("exportacion_visual",None)


def importar_maestro(plantas):
    import streamlit as st
    with st.expander("Importar maestro de uniones roscadas"):
        archivo = st.file_uploader("Maestro con Visitas, Roscas y Soportes",type=["xlsx"],key="iv_maestro_xlsx")
        if archivo is None:
            return
        datos = archivo.getvalue()
        try:
            visitas = leer(datos)
        except ValueError as error:
            st.error(str(error))
            return
        except Exception:
            st.error("No se pudo leer el libro. Guarda una copia en Excel con formato .xlsx y revisa las tres hojas.")
            return
        if not visitas:
            st.warning("No hay visitas con TAG.")
            return
        clave = sha256(datos).hexdigest()[:16]
        ids = st.multiselect("Equipos y visitas", list(visitas), default=list(visitas),
            format_func=lambda k: k+" · "+visitas[k][0][1]+" · "+str(visitas[k][0][2])[:10],key="iv_vis_"+clave)
        if not ids:
            return
        elegidas = [visitas[k] for k in ids]
        if len({(v[2],v[3]) for v,_,_ in elegidas})!=1 or not all(isinstance(v[2],date) and v[3] for v,_,_ in elegidas):
            st.warning("Selecciona visitas de la misma planta y fecha de inspección. Completa ambos campos en Visitas.")
            return
        secciones, avisos = preparar(elegidas)
        st.caption(f"{len(ids)} visitas · {sum(len(r) for _,r,_ in elegidas)} conexiones · {sum(len(a) for _,_,a in elegidas)} anclajes")
        for aviso in avisos:
            st.warning(aviso)
        for i, nombre in enumerate(["Antecedentes","Conclusiones","Resultados","Recomendaciones"],1):
            st.write(f"{i}. {nombre}")
            for titulo, cuerpo in secciones[i]:
                st.text(titulo+"\n"+cuerpo)
        if not secciones[4]:
            st.info("No hay acciones propuestas. Completa Recomendaciones en el editor.")
        st.caption("Se conservan el número, OT, ACA, firmas, fotos y esquemas actuales. Revisa que correspondan a esta inspección. Las fotos del libro no se importan.")
        confirmar = st.checkbox("Reemplazar los datos de inspección y las cuatro secciones del borrador actual",key="iv_confirm_"+clave+str(ids))
        if st.button("Cargar en Informe Visual",disabled=not confirmar,key="iv_aplicar_maestro"):
            cargar(st.session_state, plantas, elegidas, secciones)
            st.success("Borrador cargado. Revisa las secciones antes de preparar Word y PDF.")
