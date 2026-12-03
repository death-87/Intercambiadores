"""Piping e isométricos: diseño local y exportaciones, sin servicios externos."""
import base64
import hashlib
import uuid
import json
import re
from datetime import datetime
from io import BytesIO
from pathlib import Path
from zoneinfo import ZoneInfo
from html import escape
import pandas as pd
import streamlit as st
from streamlit import runtime
from reportlab.lib import colors
from reportlab.lib.pagesizes import landscape,A4
from reportlab.lib.styles import getSampleStyleSheet,ParagraphStyle
from reportlab.lib.units import mm
from reportlab.platypus import SimpleDocTemplate,Paragraph,Spacer,Image,Table,TableStyle,PageBreak,LayoutError,Flowable
from PIL import Image as PILImage, ImageChops
from piping_core import validar_piping,materiales_piping
from visor_piping import declarar_piping


def guias_perfil_l(soporte):
    return 'Sí' if soporte.get('inletGuides') is True or soporte.get('guides') is True else 'No'


def filas_distancias_soportes(diseno):
    tramos = {pieza['id']: pieza for pieza in diseno['components'] if pieza['kind'] == 'pipe'}
    anteriores = {}
    for id_tramo, tramo in tramos.items():
        entrada, _, puerto = tramo['parentPort'].partition(':')
        if (puerto == 'out' and entrada in tramos
                and tramos[entrada].get('outletEnd', 'welded') == 'welded'
                and tramo.get('inletEnd', 'auto') in ('auto', 'welded')):
            anteriores[id_tramo] = entrada

    posiciones = {}
    for id_tramo in tramos:
        cadena = id_tramo
        offset = 0
        while cadena in anteriores:
            cadena = anteriores[cadena]
            offset += tramos[cadena]['lengthMM']
        posiciones[id_tramo] = (cadena, offset)

    grupos = {}
    for soporte in diseno.get('externalObjects', []):
        if soporte['kind'] != 'support':
            continue
        id_tramo = soporte.get('seatPipe')
        distancia = soporte.get('seatMM')
        if (isinstance(id_tramo, str) and id_tramo in tramos
                and type(distancia) in (int, float) and 0 <= distancia <= tramos[id_tramo]['lengthMM']):
            cadena, offset = posiciones[id_tramo]
            grupos.setdefault(cadena, []).append((offset + distancia, offset, soporte))

    filas = []
    for soportes in grupos.values():
        soportes.sort(key=lambda posicion: (posicion[0], posicion[1], posicion[2]['id']))
        for (distancia_a, _, inicio), (distancia_b, _, fin) in zip(soportes, soportes[1:]):
            filas.append([inicio['tag'], fin['tag'], f'{distancia_b - distancia_a:.1f}'])
    return filas


def tabla_soportes(filas, anchos):
    tabla = Table(filas, colWidths=anchos, repeatRows=1, hAlign='LEFT')
    tabla.setStyle(TableStyle([
        ('GRID', (0, 0), (-1, -1), .35, colors.HexColor('#cbdde5')),
        ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#e5f1ee')),
        ('VALIGN', (0, 0), (-1, -1), 'TOP'),
    ]))
    return tabla


class DistanciasEnColumnas(Flowable):
    """Llena la columna izquierda y luego la derecha antes de continuar en otra hoja."""

    def __init__(self, titulo, encabezado, filas):
        super().__init__()
        self.titulo = titulo
        self.encabezado = encabezado
        self.filas = filas

    def distribuir(self, ancho, alto):
        separacion = 8 * mm
        columna = (ancho - separacion) / 2
        anchos = [columna * .34, columna * .34, columna * .32]
        alto_titulo = self.titulo.wrap(ancho, alto)[1] + 4
        alto_encabezado = tabla_soportes([self.encabezado], anchos).wrap(columna, alto)[1]
        disponibles = alto - alto_titulo - alto_encabezado
        inicio = 0
        bloques = []
        for _ in range(2):
            restante = disponibles
            fin = inicio
            for fila in self.filas[inicio:]:
                alto_fila = tabla_soportes([fila], anchos).wrap(columna, alto)[1]
                if alto_fila > restante:
                    break
                restante -= alto_fila
                fin += 1
            if fin == inicio:
                break
            bloques.append(tabla_soportes([self.encabezado, *self.filas[inicio:fin]], anchos))
            inicio = fin
        if not bloques:
            return None, 0
        bloque = Table(
            [[self.titulo, '', ''], [bloques[0], '', bloques[1] if len(bloques) == 2 else '']],
            colWidths=[columna, separacion, columna],
        )
        bloque.setStyle(TableStyle([
            ('SPAN', (0, 0), (-1, 0)),
            ('VALIGN', (0, 0), (-1, -1), 'TOP'),
            ('LEFTPADDING', (0, 0), (-1, -1), 0),
            ('RIGHTPADDING', (0, 0), (-1, -1), 0),
            ('TOPPADDING', (0, 0), (-1, -1), 0),
            ('BOTTOMPADDING', (0, 0), (-1, 0), 4),
            ('BOTTOMPADDING', (0, 1), (-1, 1), 0),
        ]))
        return bloque, inicio

    def wrap(self, ancho, alto):
        self.bloque, cantidad = self.distribuir(ancho, alto)
        if cantidad == len(self.filas):
            return self.bloque.wrap(ancho, alto)
        return ancho, alto + 1

    def split(self, ancho, alto):
        bloque, cantidad = self.distribuir(ancho, alto)
        if not cantidad:
            return []
        return [bloque, PageBreak(), DistanciasEnColumnas(self.titulo, self.encabezado, self.filas[cantidad:])]

    def draw(self):
        self.bloque.drawOn(self.canv, 0, 0)


def pdf_piping(diseno,imagen,layout="overview"):
    validar_piping(diseno)
    pdf_layout=layout
    if not isinstance(imagen,bytes) or len(imagen)>8_000_000 or not imagen.startswith(b'\x89PNG\r\n\x1a\n'):
        raise ValueError('La captura del isométrico no es válida.')
    with PILImage.open(BytesIO(imagen)) as capture:
        w, h = capture.size
        if w * h > 8_000_000:
            raise ValueError('La captura excede el tamaño admitido.')
        source = capture.convert('RGB')

    def recortar_margen(bitmap):
        contraste = ImageChops.difference(bitmap, PILImage.new('RGB', bitmap.size, 'white'))
        bordes = contraste.getbbox()
        if bordes is None:
            return bitmap
        x0, y0, x1, y1 = bordes
        margen = max(4, round(max(x1 - x0, y1 - y0) * .025))
        return bitmap.crop((max(0, x0 - margen), max(0, y0 - margen),
                            min(bitmap.width, x1 + margen), min(bitmap.height, y1 + margen)))

    def pdf_image(bitmap, width, max_height):
        buffer = BytesIO()
        bitmap.save(buffer, format='JPEG', quality=95, subsampling=0)
        image = Image(buffer, width=width, height=width * bitmap.height / bitmap.width)
        image._restrictSize(width, max_height)
        return image
    if layout not in ('overview','2x1','2x2'):raise ValueError('Distribución PDF inválida.')
    output=BytesIO();doc=SimpleDocTemplate(output,pagesize=landscape(A4),leftMargin=15*mm,rightMargin=15*mm,topMargin=13*mm,bottomMargin=15*mm,title=diseno['title'],author='Jndigital')
    styles=getSampleStyleSheet();body=ParagraphStyle('piping_body',parent=styles['Normal'],fontSize=8,leading=11,textColor=colors.HexColor('#244255'));title=ParagraphStyle('piping_title',parent=styles['Heading1'],fontSize=18,leading=22,textColor=colors.HexColor('#17394c'))
    def p(v):return Paragraph(escape(str(v)),body)
    story=[Paragraph('Jndigital · Piping e isométricos',title),p(diseno['title']),p('Vista isométrica · Longitudes en mm · Medidas nominales en pulgadas'),Spacer(1,4*mm)]
    soportes = [objeto for objeto in diseno.get('externalObjects', []) if objeto['kind'] == 'support']
    filas_soportes = filas_distancias_soportes(diseno)
    vista_general = recortar_margen(source)
    image = pdf_image(vista_general, 260 * mm, (124 if soportes else 130) * mm)
    if diseno.get('equipments'):story.extend([p('Equipos: '+', '.join(e['tag'] for e in diseno['equipments'])),Spacer(1,2*mm)])
    story.append(image)
    if soportes:
        soportes.sort(key=lambda soporte: (soporte['tag'].strip().casefold() == 'bloque', [
            int(fragmento) if indice % 2 else fragmento
            for indice, fragmento in enumerate(re.split(r'(\d+)', soporte['tag'].casefold()))
        ]))
        subtitulo = ParagraphStyle('piping_soportes', parent=body, fontSize=11, leading=15,
                                   spaceBefore=8, keepWithNext=True)
        if filas_soportes:
            story.extend([
                Spacer(1, 3 * mm),
                DistanciasEnColumnas(
                    Paragraph('Distancias entre soportes', subtitulo),
                    [p(celda) for celda in ['Desde', 'Hasta', 'Distancia']],
                    [[p(celda) for celda in fila] for fila in filas_soportes],
                ),
            ])
        observaciones = [['TAG soporte', 'Observación', 'Guías perfil L']]
        observaciones.extend([
            soporte['tag'], soporte.get('comment', ''), guias_perfil_l(soporte),
        ] for soporte in soportes)
        story.extend([
            Paragraph('Observaciones del estado de soportes', subtitulo),
            tabla_soportes([[p(celda) for celda in fila] for fila in observaciones],
                           [35 * mm, 165 * mm, 60 * mm]),
        ])
    if pdf_layout == '2x1':
        story.extend([
            PageBreak(), Paragraph('Isométrico ampliado', title),
            p(diseno['title']), Spacer(1, 3 * mm), pdf_image(vista_general, 260 * mm, 150 * mm),
        ])
    elif pdf_layout == '2x2':
        rose = None
        if diseno.get('northRose',{}).get('visible') and w==3200 and h==1800:
            from PIL import ImageDraw
            rose=source.crop((2880,1480,3180,1780));ImageDraw.Draw(source).rectangle((2880,1480,3180,1780),fill='white')
        cols, rows_count = 2, 2
        for row in range(rows_count):
            for col in range(cols):
                # 5% de solape para conservar referencias junto a los bordes.
                crop=source.crop((max(0,int(w*(col/cols-.025))),max(0,int(h*(row/rows_count-.025))),min(w,int(w*((col+1)/cols+.025))),min(h,int(h*((row+1)/rows_count+.025)))))
                if rose is not None:crop.paste(rose.resize((200,200)),(max(0,crop.width-210),max(0,crop.height-210)))
                detail = pdf_image(crop, 260 * mm, 150 * mm)
                story.extend([PageBreak(),Paragraph('Detalle '+str(row*cols+col+1)+' / '+str(cols*rows_count),title),p(diseno['title']),p('Fila '+str(row+1)+' · columna '+str(col+1)+' · lectura de izquierda a derecha y de arriba hacia abajo · solape 5%'),Spacer(1,3*mm),detail])
    source.close()
    def pie(canvas,doc):
        canvas.saveState();canvas.setFont('Helvetica',7);canvas.setFillColor(colors.HexColor('#607c8e'));canvas.drawString(15*mm,8*mm,'Jndigital · '+datetime.now(ZoneInfo('America/Santiago')).strftime('%d-%m-%Y'));canvas.drawRightString(282*mm,8*mm,f'Página {doc.page}');canvas.restoreState()
    doc.build(story,onFirstPage=pie,onLaterPages=pie);return output.getvalue()


def preparar_descarga_pdf(pdf, titulo):
    nombre = (re.sub(r'[^\w.-]+', '_', titulo)[:100] or 'Piping') + '.pdf'
    url = runtime.get_instance().media_file_mgr.add(
        pdf, 'application/pdf', 'jn_piping_pdf',
        file_name=nombre, is_for_static_download=True,
    )
    base = st.get_option('server.baseUrlPath').strip('/')
    return {'url': f'/{base}{url}' if base else url, 'filename': nombre}


def mostrar_piping(validar_equipo=None):
    from portal import ir_inicio
    st.markdown(
        """<style>
        [data-testid="stSidebar"], [data-testid="stSidebarNav"], [data-testid="collapsedControl"] { display:none }
        .hx-hero.jn-piping-hero img {
          width: clamp(180px, 30%, 310px); height: auto; flex-shrink: 0; object-fit: contain;
        }
        @media (max-width: 620px) {
          .hx-hero.jn-piping-hero { flex-direction: column; align-items: flex-start; gap: .8rem; }
          .hx-hero.jn-piping-hero img { width: min(100%, 230px); align-self: center; }
        }
        </style>""",
        unsafe_allow_html=True,
    )
    st.button('← Inicio de JNDigital',key='jn_piping_inicio',on_click=ir_inicio)
    ilustracion = Path(__file__).resolve().parent / "assets" / "piping-encabezado.webp"
    imagen = base64.b64encode(ilustracion.read_bytes()).decode("ascii")
    st.html(f"""
        <header class="hx-hero jn-piping-hero">
            <div>
                <div class="hx-eyebrow">Gestión de Inspección y Mantenimiento · Piping</div>
                <h1>Piping e isométricos</h1>
                <p>Diseña líneas en 3D y genera isométricos y listas de materiales.</p>
            </div>
            <img src="data:image/webp;base64,{imagen}"
                 alt="Línea de piping con una válvula y un codo conectados a un intercambiador de calor">
        </header>
    """)
    from acceso_portal import puede_editar
    if not puede_editar():
        from piping_core import CATALOGO
        st.caption("Catálogo de cañerías · Solo consulta")
        st.table([{"Medida nominal": item["label"], "Diámetro exterior (mm)": item["odMM"]}
                  for item in CATALOGO["items"]])
        st.info("Inicia sesión desde la portada para trabajar con diseños de piping.")
        return
    if st.session_state.pop('jn_piping_go_assembly',False):st.session_state['jn_piping_mode']='Ensamblaje de piping'
    if st.session_state.pop('jn_piping_go_equipment',False):st.session_state['jn_piping_mode']='Herramientas de equipo'
    mode=st.radio('Área de trabajo',['Ensamblaje de piping','Herramientas de equipo'],horizontal=True,key='jn_piping_mode')
    if mode=='Herramientas de equipo':
        from piping_equipment import mostrar_herramientas_equipo
        mostrar_herramientas_equipo(validar_equipo)
        return
    if 'jn_piping_load_token' not in st.session_state:st.session_state['jn_piping_load_token']='inicio'
    from piping_r2 import mostrar_cuenta, guardar_proyecto
    project_config, project_authorized = mostrar_cuenta()
    target = st.session_state.get('jn_r2_target') if project_authorized else None
    pdf_ack = st.session_state.get('jn_piping_pdf_ack') if project_authorized else None
    if pdf_ack and pdf_ack['ok'] and 'jn_piping_pdf' in st.session_state:
        pdf_ack = {
            **pdf_ack,
            **preparar_descarga_pdf(*st.session_state['jn_piping_pdf']),
        }
    value=declarar_piping()(initial_data=st.session_state.get('jn_piping_design'),load_token=st.session_state['jn_piping_load_token'],imported=st.session_state.get('jn_piping_imported',False),reference_import=st.session_state.get('jn_piping_reference_import') if project_authorized else None,equipment_import=st.session_state.get('jn_piping_pending_equipment'),equipment_import_token=st.session_state.get('jn_piping_equipment_import_token'),project_cloud_ready=project_authorized, owner_exports=project_authorized, project_target={'name': target['name'], 'designId': target['design_id']} if target else None,project_ack=st.session_state.get('jn_project_ack'),pdf_ack=pdf_ack,height=720,key='jn_piping_editor',default=None)
    st.session_state['jn_piping_imported']=False
    download_area = st.empty()
    export_error = None
    if isinstance(value,dict) and value.get('token') == st.session_state['jn_piping_load_token'] and value.get('action') in ('update','export_pdf','reference_applied','equipment_applied','equipment_error','edit_equipment','save_project'):
        try:
            design=validar_piping(value.get('design'));st.session_state['jn_piping_design']=design
            if value['action'] == 'reference_applied' and project_authorized:
                pendiente = st.session_state.get('jn_piping_reference_import')
                if pendiente and value.get('referenceToken') == pendiente['token']:
                    st.session_state.pop('jn_piping_reference_import', None)
            if value['action']=='save_project' and value.get('eventId')!=st.session_state.get('jn_project_save_event'):
                st.session_state['jn_project_save_event']=value.get('eventId')
                try:
                    if not project_authorized:
                        raise ValueError('Solo el propietario puede guardar en la nube.')
                    overwrite = value.get('overwrite') is True
                    if overwrite and (not target or target['design_id'] != design['id']):
                        raise ValueError('Abre el archivo desde Mis diseños antes de sobrescribirlo.')
                    name = target['name'] if overwrite else value.get('projectName')
                    project = guardar_proyecto(project_config, value['eventId'], name, design, target if overwrite else None)
                    st.session_state['jn_r2_target'] = project
                    st.session_state['jn_project_ack'] = {'eventId': value['eventId'], 'ok': True, 'project': {'name': project['name']}, 'overwrite': overwrite}
                    st.session_state.pop('jn_r2_project_entries', None)
                except ValueError as error:st.session_state['jn_project_ack']={'eventId':value['eventId'],'ok':False,'error':str(error)}
                st.rerun()
            if value['action']=='edit_equipment' and value.get('eventId')!=st.session_state.get('jn_piping_edit_event'):
                equipment=next((e for e in design.get('equipments',[]) if e['id']==value.get('equipmentId')),None)
                if equipment is None:raise ValueError('Selecciona un equipo existente.')
                from piping_equipment import abrir_equipo
                abrir_equipo(equipment)
                st.session_state['piping_equipment_existing']=equipment['id']
                st.session_state['jn_piping_edit_event']=value['eventId']
                st.session_state['jn_piping_go_equipment']=True
                st.rerun()
            if value.get('equipmentApplied')==st.session_state.get('jn_piping_equipment_import_token') and value.get('equipmentApplied'):
                st.session_state.pop('jn_piping_pending_equipment',None);st.session_state.pop('jn_piping_equipment_import_token',None)
                if value['action']=='equipment_error':st.error('No se actualizó el equipo. Verifica que sus boquillas conectadas sigan existiendo; el ensamblaje anterior se conserva.')
            if value['action']=='export_pdf' and project_authorized:
                image=value.get('image','')
                if not isinstance(image,str) or not image.startswith('data:image/png;base64,') or len(image)>11_000_000:raise ValueError('Captura no válida.')
                content=base64.b64decode(image.split(',',1)[1],validate=True)
                layout = value.get('pdfLayout', 'overview')
                fingerprint=hashlib.sha256(json.dumps(design,sort_keys=True).encode() + content + json.dumps(layout).encode()).hexdigest()
                if st.session_state.get('jn_piping_capture_fingerprint')!=fingerprint:
                    st.session_state['jn_piping_pdf'] = (pdf_piping(design, content, layout), design['title'])
                    st.session_state['jn_piping_capture_fingerprint'] = fingerprint
        except (ValueError, TypeError, KeyError, OSError, LayoutError) as error:
            message = str(error)
            if value['action'] == 'export_pdf':
                export_error = 'No se pudo generar el PDF: ' + message
                download_area.error(export_error)
            else:
                st.error('No se pudo procesar el diseño: ' + message)
        if value['action'] == 'export_pdf':
            pdf_ack = {
                'id': value.get('eventId'),
                'ok': project_authorized and not export_error,
                'error': None if project_authorized and not export_error else (
                    export_error or 'Inicia sesión como propietario para exportar el PDF.'
                ),
            }
            if not pdf_ack['ok']:
                st.session_state.pop('jn_piping_pdf', None)
                st.session_state.pop('jn_piping_capture_fingerprint', None)
            if st.session_state.get('jn_piping_pdf_ack') != pdf_ack:
                st.session_state['jn_piping_pdf_ack'] = pdf_ack
                st.rerun()
    design=st.session_state.get('jn_piping_design')
    if design:
        for equipment in design.get('equipments',[]):
            for warning in equipment.get('warnings',[]):st.caption(equipment['tag']+' · '+warning)
        name=re.sub(r'[^\w.-]+','_',design['title'])[:100] or 'Piping'
        rows=materiales_piping(design)
        st.subheader('Materiales y documentos')
        materials_tab, downloads_tab = st.tabs(['Listado de materiales', 'Descargas'])
        frame = pd.DataFrame(rows).rename(columns={
            'description':'Elemento', 'nps':'Medida NPS', 'rating':'Clase',
            'quantity':'Cantidad', 'lengthMM':'Largo total (mm)',
        })
        with materials_tab:
            if rows:
                st.dataframe(frame,hide_index=True,use_container_width=True)
            else:
                st.caption('Agrega componentes para generar el listado.')
        with downloads_tab:
            st.download_button(
                'Descargar respaldo JSON', json.dumps(design,ensure_ascii=False,indent=2).encode(),
                name+'.json','application/json',key='jn_piping_json',
            )
            if project_authorized:
                if rows:
                    st.download_button(
                        'Descargar materiales CSV', frame.to_csv(index=False).encode('utf-8-sig'),
                        name+'_materiales.csv','text/csv',key='jn_piping_csv',
                    )
