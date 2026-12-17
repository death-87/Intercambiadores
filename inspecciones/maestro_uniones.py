"""Importación del maestro de terreno al editor de Informe Visual."""
from datetime import date, datetime
from hashlib import sha256
from io import BytesIO
from zipfile import ZipFile

from .temas import restaurar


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
        separadas = "Apoyos" in libro.sheetnames or "Pernos" in libro.sheetnames
        visitas = {}
        for v in filas("Visitas",17,{0:["Visita"],1:["TAG"],3:["Planta"],9:["Puesta a tierra"]}):
            if not v[1]:
                continue
            if not v[0] or v[0] in visitas:
                raise ValueError("Hay visitas sin identificación o repetidas.")
            visitas[v[0]] = (v, [], [], []) if separadas else (v[:16], [], [])
        soportes = [
            (2,"Pernos",19,{2:["Tipo de apoyo"],3:["Perno"],5:["Resultado"],13:["GAP medido (mm)"]}),
            (3,"Apoyos",15,{2:["Tipo de apoyo"],3:["Cuna"],9:["Hormigón"]})
        ] if separadas else [
            (2,"Soportes",19,{2:["Soporte"],3:["Perno"],5:["Resultado"],11:["Silleta","Cuna"]})
        ]
        for n, nombre, ancho, controles in [
            (1,"Roscas",35 if separadas else 34,{2:["Punto"],3:["Resultado"],5:["Componente"],26:["Tipo de conexión"],27:["Elemento de montaje"]}),
            *soportes]:
            for a in filas(nombre,ancho,controles):
                if not any(a[3:31] if n==1 else a[3:] if n==3 else a[4:]):
                    continue
                if a[0] not in visitas:
                    raise ValueError("Falta el TAG de la visita " + a[0] + " en " + nombre)
                visitas[a[0]][n].append(a)
        return visitas
    finally:
        libro.close()


def anexo(datos, elegidas):
    from openpyxl import Workbook, load_workbook
    from openpyxl.styles import Alignment, Font, PatternFill
    from openpyxl.utils import get_column_letter
    from textwrap import wrap
    origen = load_workbook(BytesIO(datos), read_only=True, data_only=True, keep_links=False)
    libro = Workbook()
    libro.remove(libro.active)
    try:
        separadas = len(elegidas[0]) == 4
        hojas = ([(0,"Visitas",17),(1,"Roscas",35),(3,"Apoyos",15),(2,"Pernos",19)]
                 if separadas else [(0,"Visitas",16),(1,"Roscas",34),(2,"Soportes",19)])
        for indice, nombre, ancho in hojas:
            hoja = libro.create_sheet(nombre)
            cab = list(next(origen[nombre].iter_rows(min_row=4,max_row=4,max_col=ancho,values_only=True)))
            if nombre=="Soportes":
                cab[11]="Cuna"
            filas=[]
            for visita in elegidas:
                v,r = visita[:2]
                for fila in ([v] if indice==0 else visita[indice]):
                    copia=fila.copy()
                    copia[1]=v[1]
                    if indice==0:
                        copia[6:9]=[sum(p[3]==x for p in r) for x in ("Sin anomalías visibles","Con hallazgo","No evaluable")]
                        copia[8]=int(v[5])-sum(copia[6:8]) if v[5].isdigit() else v[8]
                        if separadas:
                            copia[5] = sum(p[3] not in ("", "Pendiente", "No aplica") for p in r)
                            copia[8] = max(0,int(v[16])-sum(copia[6:8])) if v[16].isdigit() else v[8]
                        if isinstance(copia[2],datetime):
                            copia[2]=copia[2].date()
                    filas.append(copia)
            hoja.sheet_view.showGridLines=False
            hoja.freeze_panes="C4"
            hoja.sheet_properties.pageSetUpPr.fitToPage=True
            hoja.page_setup.orientation="landscape"
            hoja.print_title_rows="1:3"
            hoja.print_title_cols="A:B"
            hoja.merge_cells("A1:F1")
            hoja["A1"]=f"Anexo de inspección   /   {nombre}   ·   {len(filas)} registros"
            hoja["A1"].font=Font(name="Calibri",size=15,bold=True,color="183C55")
            hoja.row_dimensions[1].height=26
            hoja.merge_cells("A2:F2")
            hoja["A2"]="Celdas vacías indican datos sin registrar. NS y FS conservan la orientación original."
            hoja["A2"].font=Font(name="Calibri",size=10,color="32616C")
            for j,titulo in enumerate(cab,1):
                titulo=titulo or f"Campo {j}"
                ancho_col=max(15,min(48,max([len(titulo)]+[len(str(f[j-1])) for f in filas])+4))
                hoja.column_dimensions[get_column_letter(j)].width=ancho_col
                for i,dato in enumerate([titulo]+[f[j-1] for f in filas],3):
                    c=hoja.cell(i,j,dato)
                    if isinstance(dato,str):
                        c.data_type="s"
                    if isinstance(dato,date):
                        c.number_format="dd/mm/yyyy"
                    c.font=Font(name="Calibri",size=10,bold=i==3,color="FFFFFF" if i==3 else "17384C")
                    c.fill=PatternFill("solid",fgColor=("006960" if j>2 else "183C55") if i==3 else ("EAF4F4" if i%2==0 else "FFFFFF"))
                    c.alignment=Alignment(vertical="center",wrap_text=True)
                    alto=hoja.row_dimensions[i]
                    alto.height=max(alto.height or 0,32 if i==3 else 21,min(405,5+15*sum(max(1,len(wrap(l,ancho_col-4))) for l in str(dato).splitlines())))
            hoja.auto_filter.ref=f"A3:{get_column_letter(ancho)}{len(filas)+3}"
        salida=BytesIO()
        libro.save(salida)
        return salida.getvalue()
    finally:
        origen.close()


def preparar(elegidas):
    sec={k:[] for k in range(1,5)}
    avisos=[]
    for visita in elegidas:
        v,r,a = visita[:3]
        separadas = len(visita)==4
        apoyos = visita[3] if separadas else []
        if separadas:
            r = [p for p in r if p[3] not in ("", "Pendiente", "No aplica")]
        tag=v[1]
        hechos=[]
        propuestas=[]
        acciones=[v[15]]+[p[25] for p in r]+[p[18] for p in a]
        sec[1].append((tag,f"Visita {v[0]}. Se registraron {len(r)} conexiones roscadas y {len(a)} puntos de anclaje."+(" Inspector: "+v[4]+"." if v[4] else "")))
        previstas = v[16] if separadas else v[5]
        if previstas and previstas!=str(len(r)):
            avisos.append(tag+" · Revisar la cantidad prevista de conexiones.")
        for p in r:
            if not p[3] or (p[3]=="Con hallazgo" and not p[23] and p[10]==p[17]=="Sin indicios" and p[8]=="Íntegra" and p[22]=="Sin anomalías visibles"):
                avisos.append(tag+" · "+p[5]+" "+p[6]+" · Verificar el resultado y detallar el hallazgo.")
        corrosion=[]
        for j,nombre in [(10,"copla"),(17,"tapón")]:
            pts=[p for p in r if p[j]=="Sí" and not (j==10 and p[26]=="Orificio roscado directo")]
            if pts:
                tipos=list(dict.fromkeys(p[j+1].lower() for p in pts if p[j+1] and p[j+1]!="No aplica"))
                pieza=nombre if len(pts)==1 else ("coplas" if j==10 else "tapones")
                donde=(" del "+pts[0][5]+" "+pts[0][6]) if len(pts)==1 else ""
                cantidad=str(len(pts)) if len(pts)>1 else ("una" if j==10 else "un")
                corrosion.append(("corrosión "+" y ".join(tipos)).strip()+f" en {cantidad} {pieza}"+donde)
        if corrosion:
            hechos.append("Se observó "+" y ".join(corrosion)+".")
        fuga=[p for p in r if p[22]=="Indicios de fuga"]
        if fuga:
            hechos.insert(0,"Se registraron indicios de fuga en "+", ".join(p[5]+" "+p[6] for p in fuga)+".")
            propuestas.append("Solicitar a Operaciones la evaluación de los indicios de fuga.")
        for idx,pieza in [(8,"tuerca"),(10,"arandela")]:
            faltan=[p for p in a if p[idx]=="Ausente"]
            if faltan and (idx==8 or not any(p[8]=="Ausente" for p in a)):
                donde="todos los anclajes registrados" if len(faltan)==len(a) else ", ".join("el apoyo "+p[2].lower()+", sector "+p[4].lower()+" ("+p[3]+")" for p in faltan)
                if len(faltan)>1 and len({p[4] for p in faltan})==1 and faltan[0][4]:
                    donde="los anclajes del sector "+faltan[0][4].lower()+" de los apoyos "+" y ".join(dict.fromkeys(p[2].lower() for p in faltan))
                hechos.append("Falta la "+pieza+" en "+donde+".")
        deformados=sum(p[6]=="Deformación" for p in a)
        if deformados:
            hechos.insert(0,f"Se registró deformación en {deformados} de {len(a)} anclajes.")
        for apoyo in apoyos:
            acciones.append(apoyo[14])
            detalle = [nombre+" ("+apoyo[j]+")" for j,nombre in [
                (3,"cuna"),(4,"soldadura"),(5,"soporte"),(6,"placa base"),
                (9,"hormigón"),(10,"grout")] if apoyo[j] not in ("","Sin daño visible","No aplica")]
            if apoyo[12]:
                detalle.append(apoyo[12])
            if detalle:
                hechos.append("Apoyo "+apoyo[2].lower()+": "+", ".join(detalle)+".")
        bases = [(p[8],p[9],p[10]) for p in apoyos] if separadas else [(p[13],p[14],p[15]) for p in a]
        if any(m=="Posible restricción" for m,_,_ in bases):
            hechos.append("Se identificó una posible restricción del apoyo deslizante.")
            propuestas.append("Verificar el movimiento del apoyo deslizante y revisar su base.")
        if any(p[5]=="Con hallazgo" for p in a):
            if any(p[8]=="Ausente" or p[10]=="Ausente" for p in a):
                propuestas.append("Verificar los elementos de fijación faltantes según el plano de montaje y gestionar su reposición si corresponde.")
            if deformados or any(h=="Fisuras" or g=="Pérdida aparente de sección" for _,h,g in bases):
                propuestas.append("Solicitar una evaluación de los anclajes y de la condición de sus bases.")
        if v[9]=="Ausente":
            hechos.append("La puesta a tierra figura ausente.")
            propuestas.insert(1,"Solicitar a Electricidad que verifique la puesta a tierra del equipo.")
        if any(p[10]=="Sí" or p[17]=="Sí" for p in r):
            propuestas.append("Evaluar el alcance de la corrosión en las conexiones afectadas.")
        notas=list(dict.fromkeys(x.strip() for x in [v[13]]+[p[23] for p in r]+[p[16] for p in a] if x.strip()))
        if notas:
            if len(hechos)<4:
                hechos.extend(notas[:1])
            if len(notas)>1 or notas[0] not in hechos:
                avisos.append(tag+" · Hay observaciones adicionales en el anexo. Revisa su relevancia.")
        h=sum(p[3]=="Con hallazgo" for p in r)
        b=sum(p[5]=="Con hallazgo" for p in a)
        sec[2].append((tag,f"Con hallazgos registrados: {h} de {len(r)} conexiones y {b} de {len(a)} puntos de anclaje."))
        sec[3].append((tag," ".join(hechos) or ("Revisar los hallazgos consignados en el anexo." if h+b else "No se registraron hallazgos específicos en el resumen.")))
        medidas=list(dict.fromkeys(x for x in acciones if x)) or propuestas
        if len(medidas)>2 and any(acciones):
            avisos.append(tag+" · Revisa las acciones complementarias y el detalle del anexo.")
        if medidas:
            sec[4].append((tag," ".join(medidas if any(acciones) else medidas[:3])))
    return sec,avisos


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
            restaurar(estado, k, j, dict(titulo=titulo, contenido=contenido))
    estado.pop("exportacion_visual",None)


def importar_maestro(plantas):
    import streamlit as st
    with st.expander("Importar maestro de uniones roscadas", key="mu_panel", on_change="rerun"):
        from inspecciones.agregar_equipo import modo_agregar, mostrar_agregado
        agregar = modo_agregar("iv_maestro")
        archivo = st.file_uploader("Maestro con Visitas, Roscas y Soportes o con Apoyos y Pernos",type=["xlsx"],key="iv_maestro_xlsx")
        if archivo is None:
            return
        datos = archivo.getvalue()
        try:
            visitas = leer(datos)
        except ValueError as error:
            st.error(str(error))
            return
        except Exception:
            st.error("No se pudo leer el libro. Guarda una copia en Excel con formato .xlsx y revisa las hojas.")
            return
        if not visitas:
            st.warning("No hay visitas con TAG.")
            return
        clave = sha256(datos).hexdigest()[:16]
        ids = st.multiselect("Equipos y visitas", list(visitas), default=[] if agregar else list(visitas),
            format_func=lambda k: k+" · "+visitas[k][0][1]+" · "+str(visitas[k][0][2])[:10],key="iv_vis_"+clave+str(agregar))
        if not ids:
            return
        elegidas = [visitas[k] for k in ids]
        if len({(v[2],v[3]) for v,*_ in elegidas})!=1 or not all(isinstance(v[2],date) and v[3] for v,*_ in elegidas):
            st.warning("Selecciona visitas de la misma planta y fecha de inspección. Completa ambos campos en Visitas.")
            return
        secciones, avisos = preparar(elegidas)
        st.caption(f"{len(ids)} visitas · {sum(len(r) for _,r,*_ in elegidas)} conexiones · {sum(len(a) for _,_,a,*_ in elegidas)} anclajes")
        st.download_button("Descargar anexo Excel", anexo(datos,elegidas),
                           file_name="Anexo_uniones_"+elegidas[0][0][2].strftime("%Y%m%d")+".xlsx",
                           mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",on_click="ignore")
        st.caption("El anexo contiene solo la selección actual. Se descarga por separado. Revisa los resultados y las recomendaciones sugeridas antes de emitir el informe.")
        for aviso in avisos:
            st.warning(aviso)
        if agregar:
            st.caption("Las fotos del Excel se incorporan manualmente. Verifica que las visitas seleccionadas correspondan al informe abierto.")
            mostrar_agregado(secciones, "iv_maestro")
            return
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
