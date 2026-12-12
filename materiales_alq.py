"""Informe de receptores de ALQ. La lectura de las dos hojas se inyecta sin caché."""
from collections import Counter
from datetime import datetime
from io import BytesIO
from xml.sax.saxutils import escape
import json
from reportlab.lib import colors
from reportlab.lib.styles import ParagraphStyle
from reportlab.platypus import SimpleDocTemplate, Table, TableStyle, Paragraph, Spacer, PageBreak
from reportlab.graphics.shapes import Drawing, Rect, String

UNIT = 'A0ALQ'
UNKNOWN = 'S/I'

def clean(value):
    s = ' '.join(str('' if value is None else value).split())
    return '' if s.lower() in ('s/i','sin información','n/a','—','-','nan') else s

def receiver(model, n, side, row):
    part = n.get('bodyPart')
    h = model.get('model') == 'H'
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
    return 'Pieza por verificar', None

def inventory(read):
    df = read('Hoja 1')
    designs = read('Diseño3D')
    records, models = {}, {}
    for raw in df.to_dict('records'):
        row = {clean(k):clean(v) for k,v in raw.items()}
        if row.get('Unidad de Proceso') != UNIT:
            continue
        tag = row['Equipo'].upper()
        if not tag or tag in records:
            raise ValueError('TAG vacío o repetido en ALQ: '+tag)
        records[tag] = row
    if not records:
        raise ValueError('No se encontraron equipos A0ALQ.')
    for line in designs.itertuples(index=False,name=None):
        tag = clean(line[0]).upper()
        if tag in records:
            if tag in models:
                raise ValueError('Diseño repetido: '+tag)
            models[tag] = line[1]
    result = {}
    for tag,row in sorted(records.items()):
        points = []
        try:
            quantity = float(row['Cantidad conexiones roscadas'].replace(',','.'))
            root = json.loads(models[tag]) if tag in models or quantity else {'nozzles':[]}
            stack = root.get('stackedEquipment') or {}
            parts = [root]
            if stack.get('sameEquipment'):
                parts.append(stack['data'])
            for model in parts:
                for n in model['nozzles']:
                    for key in ('NS','FS',''):
                        enabled = n.get('has'+key,False) if key else n.get('connectionType')=='threaded'
                        if not isinstance(enabled,bool):
                            raise ValueError('indicador de conexión no válido')
                        if enabled:
                            name, mat = receiver(model,n,key,row)
                            points.append((name,clean(mat) or UNKNOWN))
            if quantity != len(points):
                raise ValueError(f'Hoja 1 indica {quantity:g} y el modelo registra {len(points)}')
        except (ValueError,KeyError,TypeError,AttributeError,IndexError) as exc:
            raise ValueError(f'Revisar {tag}: {exc}') from exc
        result[tag] = points
    if not any(result.values()):
        raise ValueError('ALQ no tiene conexiones registradas.')
    return result

def render(records,stamp,rev=7):
    buf = BytesIO()
    doc = SimpleDocTemplate(buf,pagesize=(595,842),leftMargin=34,rightMargin=34,
        topMargin=68,bottomMargin=66,title='ALQ | Material receptor de las conexiones')
    navy,teal,pale,amber = map(colors.HexColor,['#123047','#007C78','#EAF4F3','#A85713'])
    def frame(c,doc):
        c.setFillColor(teal)
        c.rect(0,834,595,8,fill=1,stroke=0)
        c.setFont('Helvetica-Bold',10)
        c.drawString(40,796,'JNDigital   /   A0ALQ    •    ALQUILACIÓN')
        c.drawRightString(555,796,f'REV. {rev:02d}   /   {stamp}')
        c.setStrokeColor(teal)
        c.line(40,57,555,57)
        c.setFont('Helvetica',9)
        c.drawString(40,36,'Google Sheets   /   baseIntercambiadores    •    Hoja 1 y Diseño3d')
        c.drawRightString(555,36,f'Página {doc.page}')
    story = []
    def text(s,size=11,bold=False,color=navy,after=10):
        story.append(Paragraph(escape(s),ParagraphStyle('p',fontName='Helvetica-Bold' if bold else 'Helvetica',
            fontSize=size,leading=size*1.28,textColor=color,spaceAfter=after)))
    def grid(rows,widths):
        cells = [[Paragraph(escape(str(v)),ParagraphStyle('cell',fontSize=9,leading=11,
            fontName='Helvetica-Bold' if not i or not j or i==len(rows)-1 else 'Helvetica',
            textColor=colors.white if not i else navy,alignment=2 if j else 0,splitLongWords=True))
            for j,v in enumerate(row)] for i,row in enumerate(rows)]
        tab = Table(cells,colWidths=widths,repeatRows=1)
        tab.setStyle(TableStyle([('BACKGROUND',(0,0),(-1,0),navy),('ROWBACKGROUNDS',(0,1),(-1,-1),[colors.white,pale]),
            ('BACKGROUND',(0,-1),(-1,-1),pale),('LINEABOVE',(0,-1),(-1,-1),1,teal),
            ('TOPPADDING',(0,0),(-1,-1),6),('BOTTOMPADDING',(0,0),(-1,-1),6)]))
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
    text(f'{len(records)} intercambiadores   /   {total} conexiones roscadas   /   Planta de alquilación')
    text(f'{known} de {total} conexiones con material identificado ({known/total:.1%})'.replace('.',','),15,True,teal,18)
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
    text('Cada conexión se cuenta una vez en la pieza que recibe la soldadura. S/I indica material sin identificar. El guion indica cero conexiones.',10)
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

def panel(st,read):
    from zoneinfo import ZoneInfo
    key='alq_materiales_pdf'
    with st.expander('Material receptor y conexiones por componente · ALQ'):
        st.caption('Consulta Hoja 1 y Diseño3d de ALQ al generar. Incluye todos los equipos de la planta.')
        rev=st.number_input('Revisión del informe de materiales',min_value=0,value=7,step=1,key='alq_materiales_rev')
        if st.button('Generar PDF de materiales receptores',key='alq_materiales_generar'):
            st.session_state.pop(key,None)
            try:
                with st.spinner('Consultando Google Sheets y verificando el inventario…'):
                    records=inventory(read)
                    now=datetime.now(ZoneInfo('America/Santiago'))
                    stamp=now.strftime('%d/%m/%Y %H:%M CL')
                    pdf=render(records,stamp,rev)
                    name=f'ALQ_materiales_R{rev:02d}_{now:%Y%m%d_%H%M%S}.pdf'
                    st.session_state[key]=(rev,stamp,pdf,name,len(records),sum(map(len,records.values())))
            except Exception as exc:
                if isinstance(exc, ValueError) and str(exc).startswith(('Revisar ', 'TAG ', 'Diseño ', 'No se ', 'ALQ ')):
                    st.error(f'No se emitió el informe. {exc}')
                else:
                    st.error('No se pudo generar el PDF. Verifica la conexión y las columnas de Hoja 1 y Diseño3D.')
        result=st.session_state.get(key)
        if result and result[0]==rev:
            _,stamp,pdf,name,equipment,total=result
            st.success(f'{equipment} equipos · {total} conexiones · Consulta del {stamp}')
            st.download_button('Descargar PDF de materiales',pdf,name,'application/pdf',key='alq_materiales_bajar')
