"""Informe de receptores por planta. La lectura de las dos hojas se inyecta sin caché."""
from collections import Counter
from datetime import datetime
from io import BytesIO
from xml.sax.saxutils import escape
import json
from reportlab.lib import colors
from reportlab.lib.styles import ParagraphStyle
from reportlab.platypus import SimpleDocTemplate, Table, TableStyle, Paragraph, Spacer, PageBreak
from reportlab.graphics.shapes import Drawing, Rect, String

import re
UNKNOWN = 'S/I'

def clean(value):
    s = ' '.join(str('' if value is None else value).split())
    return '' if s.lower() in ('s/i','sin información','n/a','—','-','nan') else s

def receiver(model, n, side, row):
    part = n.get('bodyPart')
    h = model.get('model') == 'H'
    if part in ('channelLeft','channelRight'):
        part = 'channel'
    if part == 'lowerChamber':
        if side:
            return 'Boquilla de cámara inferior',row.get('Nozzles (Boquillas)')
        return 'Cámara inferior',None
    if side:
        if h:
            name, specific = 'Boquilla de horquilla', ''
        elif part == 'shell':
            name, specific = 'Boquilla de carcasa', 'Nozzles Shell side (Boquillas)'
        elif part == 'channel':
            name, specific = 'Boquilla de canal', 'Nozzles Tube side (Boquillas)'
        else:
            name, specific = 'Otra boquilla', ''
        return name, row.get(specific) or row.get('Nozzles (Boquillas)')
    if h:
        if part == 'channel':
            dim = model['dimensions']
            if 'hairpinBonnetStraightLength' not in dim or 'valX' not in n:
                return 'Bonete o CAP', None
            x = float(n['valX']) + float(n.get('offsetX') or 0)
            delta = -float(dim['shellLength'])/2 - x - float(dim['hairpinBonnetStraightLength'])
            if n.get('headMount'):
                return 'Fondo de bonete', row.get('Bonnet Cap')
            if abs(delta)<0.0001:
                return 'Bonete o CAP', None
            if delta<0 and n.get('direction')=='radial':
                return 'Cuerpo de bonete', row.get('Bonnet')
            return 'Bonete o CAP', None
        if part in ('shell','shellLower'):
            return 'Tubería de horquilla', None
    if part == 'bonnet':
        if n.get('headMount'):
            return 'Fondo de bonete', row.get('Bonnet Cap')
        if n.get('headMount') is False and n.get('direction')=='radial':
            return 'Cuerpo de bonete', row.get('Bonnet')
        return 'Bonete o CAP', None
    if not h and part in ('shell','channel') and isinstance(n.get('headMount'),bool):
        base = part.title()
        pair = [clean(x) for x in row.get(base+'/Cap','').split('/')]
        if len(pair)>2:
            pair = ['']
        if n['headMount']:
            return 'CAP de '+base, row.get(base+' Cap') or pair[-1]
        if n.get('direction')=='radial':
            return 'Cuerpo de '+base, row.get(base) or pair[0]
    if part in ('shell','channel'):
        return ('Carcasa o CAP' if part=='shell' else 'Canal o CAP'),None
    return 'Pieza por verificar', None

def material(value):
    s=clean(value)
    if not s or s.upper() in ('PEDIR PLANO','SIN DATO','S/D','POR CONFIRMAR') or s.count('SA-')>2:
        return UNKNOWN
    if re.fullmatch(r'SA[ -]?106 *(?:Gr[.]? *)?B',s,re.I):
        return 'SA-106 Gr. B'
    return s

def inventory(read,unit,resolve=lambda n,m:n.get('bodyPart')):
    df = read('Hoja 1')
    designs = read('Diseño3D')
    records, models = {}, {}
    for raw in df.to_dict('records'):
        row = {clean(k):clean(v) for k,v in raw.items()}
        if row.get('Unidad de Proceso') != unit:
            continue
        tag = row['Equipo'].upper()
        if not tag or tag in records:
            raise ValueError('TAG vacío o repetido en ALQ: '+tag)
        records[tag] = row
    if not records:
        raise ValueError('No se encontraron equipos en la planta elegida.')
    upper = {}
    for line in designs.itertuples(index=False,name=None):
        tag = clean(line[0]).upper()
        if tag in records:
            if tag in models:
                raise ValueError('Diseño repetido: '+tag)
            models[tag] = line[1]
        if not tag or tag.startswith('__'):
            continue
        try:
            stack = json.loads(line[1]).get('stackedEquipment') or {}
            top = stack.get('data') or {}
            key = clean(top.get('nameplate')).upper()
        except (TypeError,ValueError,AttributeError):
            continue
        if key in records and not stack.get('sameEquipment'):
            if key in upper or key==tag:
                raise ValueError('Diseño superior duplicado: '+key)
            upper[key]=json.dumps(top)
    models.update(upper)
    result = {}
    for tag,row in sorted(records.items()):
        points = []
        try:
            quantity = float(row['Cantidad conexiones roscadas'].replace(',','.'))
            root = json.loads(models[tag])
            stack = root.get('stackedEquipment') or {}
            parts = [root]
            if stack.get('sameEquipment'):
                parts.append(stack['data'])
            for model in parts:
                for n in model['nozzles']:
                    body=resolve(n,model)
                    if body=='bonnetLeft':
                        body='bonnet'
                    elif str(body).startswith('CHANNEL '):
                        body='channel'
                    n=dict(n,bodyPart=body)
                    for key in (('',) if n.get('connectionType')=='threaded' else ('NS','FS')):
                        enabled = n.get('has'+key,False) if key else n.get('connectionType')=='threaded'
                        if not isinstance(enabled,bool):
                            raise ValueError('indicador de conexión no válido')
                        if enabled:
                            name, mat = receiver(model,n,key,row)
                            points.append((name,material(mat)))
                for field in ('vent','drain'):
                    if clean(model.get(field)) and not any(n.get('service')==field for n in model['nozzles']):
                        points.append(('Bonete o CAP',UNKNOWN))
            if quantity != len(points):
                raise ValueError(f'Hoja 1 indica {quantity:g} y el modelo registra {len(points)}')
        except (ValueError,KeyError,TypeError,AttributeError,IndexError) as exc:
            raise ValueError(f'Revisar {tag}: {exc}') from exc
        result[tag] = points
    return result

def render(records,stamp,unit,rev=None,detail=False):
    buf = BytesIO()
    doc = SimpleDocTemplate(buf,pagesize=(595,842),leftMargin=34,rightMargin=34,
        topMargin=68,bottomMargin=66,title=unit+' | Material receptor de las conexiones')
    navy,teal,pale,amber = map(colors.HexColor,['#123047','#007C78','#EAF4F3','#A85713'])
    def frame(c,doc):
        c.setFillColor(teal)
        c.rect(0,834,595,8,fill=1,stroke=0)
        c.setFont('Helvetica-Bold',10)
        c.drawString(40,796,'JNDigital   /   ANEXO   /   '+unit)
        c.drawRightString(555,796,stamp)
        c.setStrokeColor(teal)
        c.line(40,57,555,57)
        c.setFont('Helvetica',9)
        c.drawString(40,36,'Google Sheets   /   baseIntercambiadores    •    Hoja 1 y Diseño3d')
        if rev is not None:
            c.setFont('Helvetica',8)
            c.drawRightString(475,36,f'Rev. {rev:02d}')
        c.drawRightString(555,36,f'Página {doc.page}')
    story = []
    def text(s,size=11,bold=False,color=navy,after=10):
        story.append(Paragraph(escape(s),ParagraphStyle('p',fontName='Helvetica-Bold' if bold else 'Helvetica',
            fontSize=size,leading=size*1.28,textColor=color,spaceAfter=after)))
    def grid(rows,widths):
        pad=2 if len(ordered)>5 else 4
        cells = [[Paragraph(escape(str(v)),ParagraphStyle('cell',fontSize=8.5,leading=10,
            fontName='Helvetica-Bold' if not i or not j or i==len(rows)-1 else 'Helvetica',
            textColor=colors.white if not i else navy,alignment=2 if j else 0,splitLongWords=True))
            for j,v in enumerate(row)] for i,row in enumerate(rows)]
        tab = Table(cells,colWidths=widths,repeatRows=1)
        tab.setStyle(TableStyle([('BACKGROUND',(0,0),(-1,0),navy),('ROWBACKGROUNDS',(0,1),(-1,-1),[colors.white,pale]),
            ('BACKGROUND',(0,-1),(-1,-1),pale),('LINEABOVE',(0,-1),(-1,-1),1,teal),
            ('TOPPADDING',(0,0),(-1,-1),pad),('BOTTOMPADDING',(0,0),(-1,-1),pad)]))
        story.extend([tab,Spacer(1,14)])
    points = sum(records.values(),[])
    total = len(points)
    mats = Counter(m for _,m in points)
    parts = Counter(p for p,_ in points)
    counts = Counter(points)
    ordered = sorted(mats,key=lambda m:(m==UNKNOWN,-mats[m],m))
    names = sorted(parts,key=lambda p:(not p.startswith('Boquilla'),-parts[p],p))
    known = total-mats[UNKNOWN]
    text('Material receptor de las conexiones',24,True)
    text(f'{len(records)} intercambiadores   /   {total} conexiones roscadas   /   Planta {unit}')
    if total==0:
        text('Sin conexiones roscadas registradas',16,True,teal)
        text('Los conteos de la planilla y del modelo coinciden para todos los equipos de esta planta.')
        text('Equipos verificados',13,True)
        text('   /   '.join(records))
        doc.build(story,onFirstPage=frame,onLaterPages=frame)
        return buf.getvalue()
    text(f'{known} de {total} conexiones con material identificado ({known/total:.1%})'.replace('.',','),15,True,teal,18)
    if len(ordered)>5 or any(len(m)>23 for m in ordered):
        text('Conexiones por material receptor',14,True)
        grid([['Material','Cantidad','Porcentaje']]+
             [[m,mats[m],f'{mats[m]/total:.1%}'.replace('.',',')] for m in ordered]+
             [['Total',total,'100 %']],[355,75,85])
        text('Conexiones por componente',14,True)
        grid([['Componente','Con material','S/I','Total']]+
             [[p,parts[p]-counts[p,UNKNOWN],counts[p,UNKNOWN],parts[p]] for p in names]+
             [['Total',known,mats[UNKNOWN],total]],[258,105,76,76])
    else:
        text('Conexiones por material receptor',16,True)
        for m in ordered:
            n = mats[m]
            color = amber if m==UNKNOWN else teal
            label = 'Pendiente' if m==UNKNOWN else m
            if len(label)>23:
                text(label,10,True)
                label=''
            bar = Drawing(515,29)
            bar.add(String(0,10,label,fontName='Helvetica-Bold',fontSize=10,fillColor=navy))
            for length,fill in [(258,pale),(258*n/total,color)]:
                bar.add(Rect(138,9,length,11,fillColor=fill,strokeColor=None))
            for x,s in [(434,str(n)),(514,f'{n/total:.1%}'.replace('.',','))]:
                bar.add(String(x,10,s,fontName='Helvetica',fontSize=11,textAnchor='end',fillColor=navy))
            story.append(bar)
        story.append(Spacer(1,20))
        text('Cantidad por componente y material',16,True)
        for i in range(0,len(ordered),5):
            cols = ordered[i:i+5]
            rows = [['Componente']+cols+['Total' if len(cols)==len(ordered) else 'Subtotal']]
            for p in names:
                values = [counts[p,m] for m in cols]
                rows.append([p]+[v or '–' for v in values]+[sum(values)])
            grid(rows+[['Total']+[mats[m] for m in cols]+[sum(mats[m] for m in cols)]],[145]+[320/len(cols)]*len(cols)+[50])
    text('Se cuenta cada conexión una vez. S/I indica material sin identificar. Las ubicaciones con dos alternativas requieren confirmar la pieza receptora.',10)
    if not detail:
        doc.build(story,onFirstPage=frame,onLaterPages=frame)
        return buf.getvalue()
    story.append(PageBreak())
    text('Conexiones por intercambiador',23,True)
    text('Las columnas distinguen las conexiones sobre boquillas de las soldadas directamente a otras piezas.')
    for i in range(0,len(names),6):
        cols = names[i:i+6]
        rows = [['Equipo']+cols+['Total' if len(cols)==len(names) else 'Subtotal']]
        for tag,items in records.items():
            group = Counter(p for p,_ in items)
            rows.append([tag]+[group[p] or '–' for p in cols]+[sum(group[p] for p in cols)])
        grid(rows+[['Total']+[parts[p] for p in cols]+[sum(parts[p] for p in cols)]],[65]+[400/len(cols)]*len(cols)+[50])
    if mats[UNKNOWN]:
        text(f'{mats[UNKNOWN]} conexiones con material pendiente',15,True,teal)
        for tag,items in records.items():
            pending = Counter(p for p,m in items if m==UNKNOWN)
            if pending:
                text(tag+'   /   '+ '   •   '.join(f'{p} ({n})' for p,n in pending.items()),10,after=5)
    if 'Bonete o CAP' in names:
        text('Bonete o CAP indica que falta distinguir entre el cuerpo cilíndrico del bonete y el fondo soldado.',10)
    doc.build(story,onFirstPage=frame,onLaterPages=frame)
    return buf.getvalue()

def panel(st,read,units,resolve):
    from zoneinfo import ZoneInfo
    key='receptores_pdf'
    with st.expander('Anexo por planta · Material receptor y conexiones'):
        left,right=st.columns([3,1])
        unit=left.selectbox('Planta del anexo',units,key='receptores_planta')
        with right:
            st.caption('Opcional')
            with st.popover('Revisión'):
                show=st.checkbox('Mostrar revisión en el pie del anexo',key='receptores_mostrar_rev')
                number=st.number_input('N.º de revisión',min_value=0,max_value=999,value=7,step=1,
                                       disabled=not show,key='receptores_rev')
        rev=number if show else None
        detail=st.checkbox('Añadir detalle por equipo',key='receptores_detalle')
        st.caption('El resumen incluye toda la planta elegida. Al generar se consultan la planilla y los diseños 3D.')
        settings=(unit,rev,detail)
        if st.session_state.get(key,(None,))[0]!=settings:
            st.session_state.pop(key,None)
        if st.button('Generar anexo PDF',key='receptores_generar'):
            st.session_state.pop(key,None)
            try:
                with st.spinner('Verificando conexiones por equipo…'):
                    records=inventory(read,unit,resolve)
                    now=datetime.now(ZoneInfo('America/Santiago'))
                    stamp=now.strftime('%d/%m/%Y %H:%M CL')
                    pdf=render(records,stamp,unit,rev,detail)
                    suffix='' if rev is None else f'_R{rev:02d}'
                    name=f'{unit}_materiales{suffix}_{now:%Y%m%d_%H%M%S}.pdf'
                    st.session_state[key]=(settings,stamp,pdf,name,len(records),sum(map(len,records.values())))
            except Exception as exc:
                if isinstance(exc,ValueError) and str(exc).startswith(('Revisar ','TAG ','Diseño ','No se ')):
                    st.error(f'No se emitió el anexo. {exc}')
                else:
                    st.error('No se pudo generar el anexo. Verifica la conexión y las columnas de Hoja 1 y Diseño3D.')
        result=st.session_state.get(key)
        if result:
            _,stamp,pdf,name,equipment,total=result
            st.success(f'{unit} · {equipment} equipos · {total} conexiones · Consulta del {stamp}')
            st.download_button('Descargar anexo PDF',pdf,name,'application/pdf',key='receptores_bajar')
