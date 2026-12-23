"""Validación y materiales de diseños de piping. Longitudes en milímetros."""
from collections import OrderedDict
from pathlib import Path
import json
import math
import re
from piping_details import validar_detalles,REPAIRS

CATALOGO = json.loads((Path(__file__).parent / 'visor_piping' / 'catalogo.json').read_text(encoding='utf-8'))
MEDIDAS = {row['nps']: row for row in CATALOGO['items']}
TIPOS = {'pipe':'Tramo recto','poncho':'Poncho de refuerzo','weldolet':'Weldolet BW · MSS SP-97','sockolet':'Sockolet · SW','thredolet':'Thredolet · NPT','latrolet':'Latrolet · 45°','elbolet':'Elbolet', 'elbow':'Codo', 'tee':'Tee', 'reducer':'Reductor BW', 'valve':'Válvula', 'flange':'Brida WN','flangeSW':'Brida SW · ASME B16.5','couplingSW':'Copla completa SW · ASME B16.11','halfCouplingSW':'Media copla SW · ASME B16.11','couplingNPT':'Copla completa NPT · ASME B16.11','halfCouplingNPT':'Media copla NPT · ASME B16.11', 'cap':'Brida ciega','gauge':'Manómetro'}
VALVULAS = {'gate':'compuerta','ball':'bola','globe':'globo','check':'retención','butterfly':'mariposa','psv':'PSV · seguridad','rv':'RV · alivio'}
OLETS = {'weldolet','sockolet','thredolet','latrolet','elbolet','poncho'}
DIRECCIONES = {"+X", "-X", "+Y", "-Y", "+Z", "-Z"}
CLASES = {'150#','300#','600#'}


def es_inicio_libre(puerto):
    return puerto == 'origin' or re.fullmatch(r'line-[a-zA-Z0-9_-]{1,48}/start', puerto) is not None


def puertos_de_inicio(diseno):
    inicios = diseno.get('lineStarts', [])
    if not isinstance(inicios, list) or len(inicios) > 40:
        raise ValueError('Se admiten hasta 40 puntos de inicio adicionales.')
    formas = {objeto['id'] for objeto in diseno.get('externalObjects', []) if objeto['kind'] in ('box', 'cylinder', 'tank')}
    ids, puertos = set(), {'origin': (None, 'plain', None)}
    for inicio in inicios:
        if not isinstance(inicio, dict):
            raise ValueError('Punto de inicio inválido.')
        identificador = inicio.get('id')
        nombre = inicio.get('name')
        posicion = inicio.get('position')
        direccion = inicio.get('direction')
        if (
            not isinstance(identificador, str) or not re.fullmatch(r'[a-zA-Z0-9_-]{1,48}', identificador)
            or identificador in ids or not isinstance(nombre, str) or not nombre.strip() or len(nombre) > 60
            or not isinstance(direccion, str) or direccion not in DIRECCIONES
            or not isinstance(posicion, list) or len(posicion) != 3
            or any(type(valor) not in (int, float) or not -1e7 <= valor <= 1e7 for valor in posicion)
        ):
            raise ValueError('Revisa el nombre, dirección y coordenadas del inicio.')
        ids.add(identificador)
        host = inicio.get('hostId')
        if 'hostId' in inicio and (not isinstance(host, str) or host not in formas):
            raise ValueError('El punto requiere una forma o estanque existente.')
        puerto = f'{"shape" if host else "line"}-{identificador}/start'
        if 'flange' not in inicio:
            puertos[puerto] = (None, 'plain', None)
            continue
        brida = inicio['flange']
        if not isinstance(brida, dict) or not host:
            raise ValueError('La salida enflanchada debe pertenecer a un equipo base o estanque.')
        nps, clase, cuello = brida.get('nps'), brida.get('rating'), brida.get('neckMM')
        if (type(nps) not in (int, float) or nps not in MEDIDAS
                or not isinstance(clase, str) or clase not in MEDIDAS[nps]['flanges']
                or type(cuello) not in (int, float) or not 0 <= cuello <= 100000):
            raise ValueError('Revisa la medida nominal, clase y longitud del cuello de la salida.')
        puertos[puerto] = (nps, 'flanged', clase)
    return puertos


def validar_equipos(diseno):
    equipos=diseno.get('equipments',[])
    if equipos and len(json.dumps(diseno,ensure_ascii=False,separators=(',',':')))>30_000_000:raise ValueError('El ensamblaje supera el tamaño de respaldo admitido.')
    if not isinstance(equipos,list) or len(equipos)>6:raise ValueError('Se admiten hasta 6 equipos.')
    ids=set();puertos={}
    def vector(v):return isinstance(v,list) and len(v)==3 and all(type(x) in (int,float) and math.isfinite(x) and abs(x)<=1e6 for x in v)
    for e in equipos:
        if not isinstance(e,dict) or not isinstance(e.get('id'),str) or not re.fullmatch(r'[a-zA-Z0-9_-]{1,64}',e['id']) or e['id'] in ids:raise ValueError('ID de equipo inválido.')
        ids.add(e['id'])
        if not isinstance(e.get('tag'),str) or not e['tag'].strip() or len(e['tag'])>80:raise ValueError('TAG de equipo inválido.')
        rotation=e.get('rotationDeg')
        if not vector(e.get('position')) or type(rotation) not in (int,float) or not math.isfinite(rotation) or abs(rotation)>3600:raise ValueError('Posición de equipo inválida.')
        if e.get('nameplate') is not None:
            if not isinstance(e['nameplate'],dict):raise ValueError('Nameplate inválido.')
            matrix=e['nameplate'].get('matrix')
            if not isinstance(matrix,list) or len(matrix)!=16 or any(type(x) not in (int,float) or not math.isfinite(x) or abs(x)>1e6 for x in matrix):raise ValueError('Posición de nameplate inválida.')
        asset=e.get('asset',{});data=asset.get('data',{})
        if asset.get('format')!='three-buffer-v1' or not isinstance(data.get('object'),dict) or len(json.dumps(asset))>16_000_000 or data.get('images') or data.get('textures'):raise ValueError('Geometría de equipo inválida.')
        if any(g.get('type')!='BufferGeometry' for g in data.get('geometries',[])) or any(m.get('type')!='MeshStandardMaterial' for m in data.get('materials',[])):raise ValueError('Geometría de equipo no admitida.')
        def object_valid(o,depth=0):
            if depth>60 or not isinstance(o,dict) or o.get('type') not in ('Group','Object3D','Mesh','InstancedMesh'):raise ValueError('Objeto de equipo inválido.')
            for child in o.get('children',[]):object_valid(child,depth+1)
        object_valid(data['object'])
        ports=e.get('ports');used=set()
        if not isinstance(ports,list) or len(ports)>200:raise ValueError('Boquillas inválidas.')
        for port in ports:
            if not isinstance(port,dict) or not isinstance(port.get('id'),str) or not re.fullmatch(r'[a-zA-Z0-9_-]{1,64}',port['id']) or port['id'] in used:raise ValueError('Identidad de boquilla inválida.')
            used.add(port['id'])
            if not isinstance(port.get('tag'),str) or len(port['tag'])>80 or port.get('nps') not in MEDIDAS or port.get('rating') not in CLASES or not vector(port.get('position')) or not vector(port.get('axis')) or math.hypot(*port['axis'])<.01:raise ValueError('Conexión de boquilla inválida.')
            if port.get('flangeSpec'):
                f=port['flangeSpec']
                if any(type(f.get(k)) not in (int,float) or not math.isfinite(f[k]) or not 0<f[k]<=10000 for k in ('diameterMM','thicknessMM','hubDiameterMM','lengthMM','pitchMM','holeMM','odMM','raisedFaceMM')) or type(f.get('boltCount')) is not int or not 4<=f['boltCount']<=120:raise ValueError('Brida de equipo inválida.')
            puertos['eq-'+e['id']+'/'+port['id']]=(port['nps'],'flanged',port['rating'])
    return puertos


EXTREMOS_VALVULA = {
    'flanged': ('flanged', 'flanged'), 'threaded': ('threaded', 'threaded'),
    'sw': ('socket', 'socket'), 'sw-npt': ('socket', 'threaded'), 'npt-sw': ('threaded', 'socket'),
}
EXTREMOS_NIPLE = {
    'sw': ('welded', 'welded'), 'npt': ('threaded', 'threaded'),
    'sw-npt': ('welded', 'threaded'), 'npt-sw': ('threaded', 'welded'),
}


def perfil(c):
    if not c.get('profile'):return None
    p=CATALOGO['profiles'].get(c['profile'])
    if (not p or p['kind']!=c['kind'] or c['nps']>3 and p['exit']!='flanged' or c.get('outletEnd')!='welded' or c.get('branchEnd')!='welded'
        or c['profile']=='BUSH' and c['outNps']>=c['nps'] or c['kind']=='tee' and c['branchNps']!=c['nps']):
        raise ValueError('Perfil de catálogo incompatible.')
    return p

def salida_perfil(c,extremo):
    p=perfil(c)
    salida=p['entry'] if p['exit']=='flanged' and extremo=='flanged' else p['exit']
    return 'threaded' if salida=='female' else salida

def conexion_piping(c,extremo,parent_kind=None):
    p=perfil(c)
    if p:
        entrada='flanged' if extremo=='flanged' and p['exit']=='flanged' else p['entry']
        tipo='threaded' if entrada in ('male','female') else entrada
        if not es_inicio_libre(c['parentPort']):
            if (extremo=='socket' or extremo!=tipo and not (extremo=='plain' and tipo=='socket')
                or extremo=='threaded' and (parent_kind=='pipe')==(entrada=='male')):
                raise ValueError('Conexión incompatible con el perfil.')
        return tipo,tipo=='threaded'
    if c['kind']=='gauge' and (extremo!='threaded' or parent_kind!='pipe'):
        raise ValueError('El manómetro requiere un niple con salida NPT macho.')
    entrada_valvula = EXTREMOS_VALVULA[c.get('valveConnection', 'flanged')][0] if c['kind'] == 'valve' else None
    roscada=(c['kind'] in ('couplingNPT','halfCouplingNPT','gauge') or entrada_valvula == 'threaded' or
             c['kind']=='elbow' and c.get('outletEnd')=='threaded')
    entrada='threaded' if (c['kind']=='pipe' and (c.get('inletEnd')=='threaded' or c.get('inletEnd')!='welded' and extremo=='threaded')) or roscada else entrada_valvula or 'plain'
    if not es_inicio_libre(c['parentPort']):
        if extremo == 'socket' and (c['kind'] != 'pipe' or entrada != 'plain'):
            raise ValueError('La salida SW requiere un tramo recto o niple con extremo liso.')
        if entrada == 'socket' and extremo not in ('plain', 'threaded'):
            raise ValueError('La entrada SW requiere un extremo liso.')
        if extremo=='threaded' and entrada!='threaded':raise ValueError('El extremo NPT requiere un accesorio con conexión roscada NPT compatible.')
        if extremo!='threaded' and entrada=='threaded':raise ValueError('Configura primero una salida roscada NPT en el componente anterior.')
        if extremo=='threaded' and (parent_kind=='pipe')==(c['kind']=='pipe'):raise ValueError('La unión NPT necesita una rosca macho y una hembra.')
    return entrada,roscada


def validar_elementos_externos(objetos):
    if not isinstance(objetos, list) or len(objetos) > 100:
        raise ValueError("Se admiten hasta 100 elementos externos.")
    ids = set()
    for objeto in objetos:
        if not isinstance(objeto, dict):
            raise ValueError("Elemento externo inválido.")
        identificador = objeto.get("id")
        tag = objeto.get("tag")
        if (
            not isinstance(identificador, str)
            or not re.fullmatch(r"[a-zA-Z0-9_-]{1,64}", identificador)
            or identificador in ids
            or objeto.get("kind") not in ("support", "tank", "box", "cylinder")
            or not isinstance(tag, str)
            or not tag.strip()
            or len(tag) > 60
        ):
            raise ValueError("Identificación de elemento externo inválida.")
        ids.add(identificador)
        if objeto['kind'] == 'tank' and objeto.get('tagPlacement', 'top') not in ('top', 'side', 'hidden'):
            raise ValueError('Ubicación del TAG de estanque inválida.')
        if objeto['kind'] == 'support':
            comentario = objeto.get('comment', '')
            if not isinstance(comentario, str) or len(comentario) > 500:
                raise ValueError('El comentario del soporte admite hasta 500 caracteres.')
        for campo, limite in (("position", 10_000_000), ("rotation", 360)):
            valores = objeto.get(campo)
            if not isinstance(valores, list) or len(valores) != 3 or any(
                type(valor) not in (int, float) or not -limite <= valor <= limite
                for valor in valores
            ):
                raise ValueError("Posición o rotación de elemento externo inválida.")
        for campo in ("a", "b", "height"):
            valor = objeto.get(campo)
            if type(valor) not in (int, float) or not 10 <= valor <= 100_000:
                raise ValueError("Las dimensiones del elemento externo deben estar entre 10 y 100.000 mm.")


def validar_piping(diseno):
    if not isinstance(diseno, dict) or type(diseno.get('version')) is not int or diseno['version'] != 1:
        raise ValueError('El archivo no es un diseño de piping versión 1.')
    for campo, maximo in (('id',80),('title',120)):
        if not isinstance(diseno.get(campo),str) or len(diseno[campo]) > maximo:
            raise ValueError('Identificación del diseño inválida.')
    if diseno.get('direction') not in DIRECCIONES:
        raise ValueError('Dirección inicial inválida.')
    if 'referenceProjectKey' in diseno:
        origen = diseno['referenceProjectKey']
        if ('reference' not in diseno or not isinstance(origen, str)
                or not re.fullmatch(r'designs/[^/]+/[a-f0-9]{64}\.json', origen)):
            raise ValueError('Vínculo de referencia inválido.')
    if 'reference' in diseno:
        referencia = diseno['reference']
        if not isinstance(referencia, dict) or 'reference' in referencia:
            raise ValueError('Referencia de piping inválida.')
        validar_piping(referencia)
    componentes = diseno.get('components')
    if not isinstance(componentes,list) or len(componentes)>200:
        raise ValueError('El diseño admite hasta 200 componentes.')
    for c in componentes:
        if isinstance(c,dict) and c.get('kind')=='latrolet' and any(isinstance(host,dict) and host.get('id')==str(c.get('parentPort','')).split(':')[0] and host.get('kind')=='elbow' for host in componentes):c['kind']='elbolet'
    validar_elementos_externos(diseno.get('externalObjects', []))
    ids, usados, puertos = set(), set(), {**puertos_de_inicio(diseno), **validar_equipos(diseno)}
    for c in componentes:
        if not isinstance(c,dict) or not isinstance(c.get('id'),str) or not re.fullmatch(r'[a-zA-Z0-9_-]{1,64}',c['id']) or c['id'] in ids or c.get('kind') not in TIPOS:
            raise ValueError('Componente inválido o repetido.')
        puerto = c.get('parentPort')
        if not isinstance(puerto,str) or puerto not in puertos or (puerto in usados and not puerto.endswith(':tap')) or puerto.endswith(':tap')!=(c['kind'] in OLETS):
            raise ValueError('Existe una conexión ocupada o inexistente.')
        for k in ('nps','outNps','branchNps'):
            if type(c.get(k)) not in (int,float) or c[k] not in MEDIDAS:
                raise ValueError('Medida nominal fuera del catálogo.')
        if c.get('rating') not in CLASES or not isinstance(c.get('tag'),str) or len(c['tag'])>40:
            raise ValueError('TAG o clase inválidos.')
        if c['kind'] == 'valve' and c.get('tagPlacement', 'top') not in ('top', 'side', 'hidden'):
            raise ValueError('Ubicación del TAG de válvula inválida.')
        for k, minimo, maximo in (('lengthMM',10,100000),('radiusMM',10,100000),('branchLengthMM',10,100000),('rollDeg',-3600,3600)):
            value=c.get(k)
            if type(value) not in (int,float) or not math.isfinite(value) or not minimo<=value<=maximo:
                raise ValueError('Dimensión inválida: '+k)
        for key,limit in (('pipeXMM',100000),('pipeYMM',100000),('pipeZMM',100000),('pipeYawDeg',3600),('pipePitchDeg',90),('pipeCurveDeg',170),('pipeCurveRollDeg',3600)):
            value=c.get(key,0)
            if type(value) not in (int,float) or not math.isfinite(value) or abs(value)>limit:raise ValueError('Ángulo del tramo inválido: '+key)
        for key in ('segmentBase','segmentGroup'):
            if key in c and (not isinstance(c[key],str) or len(c[key])>64):raise ValueError('Identificación de segmento inválida.')
        if 'hideInletWeld' in c and type(c['hideInletWeld']) is not bool:raise ValueError('Visibilidad de soldadura inválida.')
        if 'weldTag' in c and (not isinstance(c['weldTag'],str) or len(c['weldTag'])>40):raise ValueError('Identificación de soldadura inválida.')
        if c['kind']=='gauge' and 'gaugeDiameterMM' in c:
            diameter=c['gaugeDiameterMM']
            if type(diameter) not in (int,float) or not math.isfinite(diameter) or not 10<=diameter<=100000:
                raise ValueError('Diámetro exterior del manómetro inválido.')
        if type(c.get('bendAngle')) not in (int,float) or c['bendAngle'] not in (45,90) or c.get('reduction') not in ('concentric','eccentric') or c.get('valveType') not in VALVULAS or c.get('outletRating',c.get('rating')) not in CLASES:
            raise ValueError('Configuración de accesorio inválida.')
        if type(c.get('catalogElbolet',False)) is not bool or c.get('catalogElbolet') and c['kind']!='elbolet':
            raise ValueError('Variante de Elbolet inválida.')
        if type(c.get('longRadius',False)) is not bool or c.get('longRadius') and (c['kind']!='elbow' or c.get('outletEnd')=='threaded'):
            raise ValueError('El codo LR requiere extremos BW.')
        if any(c.get(key,'welded') not in ('welded','flanged','threaded','vent45') for key in ('outletEnd','branchEnd')):raise ValueError('Terminación de extremo inválida.')
        if c.get('inletEnd','auto') not in ('auto','welded','threaded') or c.get('valveConnection','flanged') not in tuple(EXTREMOS_VALVULA) or c.get('outletEnd')=='threaded' and c['kind'] not in ('pipe','elbow') or c.get('branchEnd')=='threaded':raise ValueError('Tipo de conexión inválido.')
        if c['kind'] == 'valve' and c['valveType'] != 'gate' and c.get('valveConnection') in ('sw', 'sw-npt', 'npt-sw'):
            raise ValueError('SW y mixta están disponibles para válvulas de compuerta.')
        if 'nippleType' in c:
            variante = c['nippleType']
            if (c['kind'] != 'pipe' or not isinstance(variante, str) or variante not in EXTREMOS_NIPLE
                    or c['lengthMM'] != 100 or c.get('pipeCurveDeg')
                    or (c.get('inletEnd'), c.get('outletEnd')) != EXTREMOS_NIPLE[variante]):
                raise ValueError('El niple requiere extremos compatibles y un avance de 100 mm.')
        if c.get('outletEnd')=='vent45' and c['kind']!='pipe' or c.get('branchEnd')=='vent45':
            raise ValueError('El corte de venteo solo se admite en la salida de un niple.')
        entrada, extremo, clase=puertos[puerto]
        parent_kind=next((x['kind'] for x in componentes if x['id']==puerto.split(':')[0]),None)
        inlet_type,roscada=conexion_piping(c,extremo,parent_kind)
        inlet_nps=entrada if entrada is not None else c['nps']
        if c.get('outletEnd')=='vent45' and c['lengthMM']<=MEDIDAS[inlet_nps]['odMM']/2:
            raise ValueError('El largo del niple de venteo debe superar el radio exterior.')
        nps=c.get('teeRunNps',inlet_nps) if c['kind']=='tee' and c.get('teeEntry')=='branch' else inlet_nps
        if c['kind']=='pipe' and c.get('pipeCurveDeg',0) and c['lengthMM']/(abs(c['pipeCurveDeg'])*math.pi/180)<=MEDIDAS[nps]['odMM']/2:raise ValueError('Radio de curvatura insuficiente.')
        if c['kind']=='tee' and (c.get('teeEntry','a') not in ('a','b','branch') or type(nps) not in (int,float) or nps not in MEDIDAS):raise ValueError('Entrada o medida principal de tee inválida.')
        rating=clase if extremo=='flanged' else c['rating']
        if perfil(c) and c['nps']!=nps:raise ValueError('Diámetro incompatible.')
        if c['kind']=='flangeSW' and c.get('profile')!='LJ':
            flange=MEDIDAS[nps]['flanges'][rating]
            face=(6.35 if rating=='600#' else 1.5875) if flange.get('raisedFaceMM') and flange.get('face')!='FF' else 0
            if c['lengthMM']<=flange['thicknessMM']+face:
                raise ValueError('El largo de la brida SW debe superar el espesor de la cara.')
        if c['kind']=='tee' and (inlet_nps if c.get('teeEntry')=='branch' else c['branchNps'])>nps:
            raise ValueError('La derivación de la tee no puede superar la medida de entrada.')
        if c['kind']=='elbolet':
            for key,limit in (('branchYawDeg',3600),('branchPitchDeg',90)):
                value=c.get(key,0)
                if type(value) not in (int,float) or not math.isfinite(value) or abs(value)>limit:raise ValueError('Giro de elbolet inválido.')
        if c['kind'] in OLETS:
            run=next(x for x in componentes if x['id']==puerto.split(':')[0])
            offset=c.get('tapOffsetMM')
            if (c['kind']=='elbolet')!=(run['kind']=='elbow') or c.get('branchAngle',45) not in (45,90) or c.get('branchDirection','outlet') not in ('inlet','outlet','+X','-X','+Y','-Y','+Z','-Z','custom') or type(offset) not in (int,float) or not math.isfinite(offset) or not 0<=offset<=(0 if run['kind']=='elbow' else run['lengthMM']) or c['outNps']>nps:raise ValueError('Posición o medida de sockolet inválida.')
            if c['kind']=='weldolet' or c.get('catalogElbolet'):
                fitting=CATALOGO['branchFittings'][c['kind']]['rows'].get(format(c['outNps'],'g'))
                if not fitting or not fitting.get('minRunNps',c['outNps'])<=nps<=fitting.get('maxRunNps',math.inf):
                    raise ValueError('Combinación NPS sin cotas en el catálogo Bonney Forge.')
                if c.get('catalogElbolet'):
                    radius=1.5*nps*25.4
                    actual=radius if run.get('longRadius') else max(run['radiusMM'],MEDIDAS[nps]['odMM']*.6)
                    if run['bendAngle']!=90 or abs(actual-radius)>.01:
                        raise ValueError('El Elbolet de catálogo requiere un codo LR de 90°.')
                else:
                    clearance=fitting['baseMM']/2
                    if not clearance<=offset<=run['lengthMM']-clearance:
                        raise ValueError('La base del Weldolet debe quedar dentro del tramo.')
                    if run.get('pipeCurveDeg'):
                        raise ValueError('El Weldolet de catálogo requiere un tramo recto.')
        if c['kind']=='poncho':
            main_od,branch_od=MEDIDAS[nps]['odMM'],MEDIDAS[c['outNps']]['odMM']
            length,thickness,coverage=c.get('padLengthMM',max(250,branch_od*2)),c.get('padThicknessMM',6),c.get('padCoverageDeg',160)
            for name,value,minimum,maximum in (('largo',length,20,10000),('espesor',thickness,.5,100),('cobertura',coverage,10,170)):
                if type(value) not in (int,float) or not math.isfinite(value) or not minimum<=value<=maximum:raise ValueError('Dimensión de poncho inválida: '+name)
            if c['lengthMM']<=thickness+2:raise ValueError('La altura del ramal debe superar el espesor del poncho.')
            if length/2<=branch_od/2+2 or main_od/2*math.sin(coverage*math.pi/360)<=branch_od/2+2:raise ValueError('Amplía el largo o la cobertura del poncho para rodear el ramal.')
            if offset-length/2<-.001 or offset+length/2>run['lengthMM']+.001:raise ValueError('El poncho completo debe quedar dentro del tramo principal.')
        alivio=c['kind']=='valve' and c['valveType'] in ('psv','rv')
        salida=c['outNps'] if c['kind'] in ('reducer','weldolet','sockolet','thredolet','latrolet','elbolet','poncho') or alivio else nps
        tipo_salida='threaded' if c['kind']=='thredolet' or (roscada and c['kind']!='halfCouplingNPT') or c['kind']=='pipe' and c.get('outletEnd')=='threaded' else 'flanged' if c['kind'] in ('pipe','elbow','tee','reducer') and c.get('outletEnd')=='flanged' or c['kind']=='valve' or c['kind'] in ('flange','flangeSW') and extremo!='flanged' else 'plain'
        if c['kind'] == 'valve':
            tipo_salida = EXTREMOS_VALVULA[c.get('valveConnection', 'flanged')][1]
        if perfil(c):
            tipo_salida=salida_perfil(c,extremo)
            if c['profile']=='BUSH':salida=c['outNps']
        if tipo_salida!='closed' and c['kind'] not in ('cap','gauge') and c.get('outletEnd')!='vent45':puertos[c['id']+':out']=(salida,tipo_salida,c.get('outletRating',rating) if alivio else rating)
        if c['kind']=='tee':puertos[c['id']+':branch']=(nps if c.get('teeEntry')=='branch' else c['branchNps'],salida_perfil(c,extremo) if perfil(c) else 'flanged' if c.get('branchEnd')=='flanged' else 'plain',rating)
        if c['kind'] in ('pipe','elbow'):puertos[c['id']+':tap']=(nps,'run',rating)
        if c['kind'] in ('tee','pipe') and es_inicio_libre(puerto):puertos[c['id']+':in']=(inlet_nps,inlet_type if c['kind']=='pipe' or perfil(c) else 'plain',rating)
        ids.add(c['id']);usados.add(puerto)
    joins=diseno.get('faceJoins',[])
    if not isinstance(joins,list) or len(joins)>len(componentes):
        raise ValueError('Lista de uniones inválida.')
    for joint in joins:
        if not isinstance(joint,dict):raise ValueError('Unión inválida.')
        a,b=joint.get('line'),joint.get('nozzle')
        if (not isinstance(a,str) or not isinstance(b,str) or not a.endswith(':out')
            or not b.startswith(('eq-','shape-')) or a in usados or b in usados
            or a not in puertos or b not in puertos or puertos[a][1]!='flanged' or puertos[a]!=puertos[b]):
            raise ValueError('Unión de bridas incompatible o duplicada.')
        usados.update((a,b))
    validar_detalles(diseno)
    if 'northRose' in diseno:
        n=diseno['northRose']
        if not isinstance(n,dict) or type(n.get('visible')) is not bool or type(n.get('locked')) is not bool or type(n.get('angleDeg')) not in (int,float) or not math.isfinite(n['angleDeg']) or abs(n['angleDeg'])>360:raise ValueError('Orientación de rosa inválida.')
    if 'supportsLocked' in diseno and type(diseno['supportsLocked']) is not bool:raise ValueError('Estado de bloqueo de soportes inválido.')
    return diseno


def materiales_piping(diseno):
    validar_piping(diseno)
    rows=OrderedDict();puertos={**puertos_de_inicio(diseno), **validar_equipos(diseno)}
    def agregar(tipo,nps,rating,salida=None,largo=0,detalle='',terminacion='',etiqueta=None):
        nombre=TIPOS[tipo]
        if tipo=='elbow' and not etiqueta:nombre+=' '+str(int(detalle))+'°'
        if tipo=='reducer':nombre+=' '+('excéntrico' if detalle=='eccentric' else 'concéntrico')
        if tipo=='valve':nombre+=' '+VALVULAS[detalle]
        nombre=etiqueta or nombre+terminacion
        medida=MEDIDAS[nps]['label']+(' × '+MEDIDAS[salida]['label'] if salida is not None else '')
        clase=rating if rating=='NPT' or tipo in ('flange','flangeSW','valve','cap') else '—'
        key=(nombre,medida,clase)
        if key not in rows:rows[key]={'description':nombre,'nps':medida,'rating':clase,'quantity':0,'lengthMM':0}
        rows[key]['quantity']+=1
        if tipo=='pipe':rows[key]['lengthMM']+=largo
    for c in diseno['components']:
        entrada,extremo,clase=puertos[c['parentPort']]
        inlet_nps=c['nps'] if entrada is None else entrada
        nps=c.get('teeRunNps',inlet_nps) if c['kind']=='tee' and c.get('teeEntry')=='branch' else inlet_nps
        branch_nps=inlet_nps if c['kind']=='tee' and c.get('teeEntry')=='branch' else c['branchNps']
        rating=clase if extremo=='flanged' else c['rating']
        parent_kind=next((x['kind'] for x in diseno['components'] if x['id']==c['parentPort'].split(':')[0]),None)
        inlet_type,roscada=conexion_piping(c,extremo,parent_kind)
        adaptador=not roscada and ((c['kind'] not in ('flange','flangeSW','valve','cap') and extremo=='flanged') or ((c['kind']=='cap' or c['kind']=='valve' and inlet_type=='flanged') and not es_inicio_libre(c['parentPort']) and extremo=='plain'))
        if adaptador:agregar('flange',inlet_nps,rating)
        if c['kind'] in ('pipe','elbow','tee','reducer') and c.get('outletEnd')=='flanged':agregar('flange',c['outNps'] if c['kind']=='reducer' else nps,rating)
        if c['kind']=='tee' and c.get('branchEnd')=='flanged':agregar('flange',nps if c.get('teeEntry')=='branch' else branch_nps,rating)
        alivio=c['kind']=='valve' and c['valveType'] in ('psv','rv')
        salida=c['outNps'] if c['kind'] in ('reducer','weldolet','sockolet','thredolet','latrolet','elbolet','poncho') or alivio else branch_nps if c['kind']=='tee' and branch_nps!=nps else None
        end_thread=c['kind']=='pipe' and c.get('outletEnd')=='threaded'
        terminacion=' · roscado NPT hembra' if roscada and c['kind']=='elbow' else ' · roscada NPT' if roscada else ' · NPT '+('ambos extremos' if inlet_type=='threaded' and end_thread else 'entrada' if inlet_type=='threaded' else 'salida') if c['kind']=='pipe' and (inlet_type=='threaded' or end_thread) else ''
        if c.get('nippleType'):
            terminacion = ' · Niple ' + c['nippleType'].upper()
        if c['kind'] == 'valve' and c.get('valveConnection') in ('sw', 'sw-npt', 'npt-sw'):
            terminacion = ' · ' + c['valveConnection'].upper()
        if c.get('catalogElbolet'):terminacion+=' · BW STD/XS · MSS SP-97'
        if c['kind']=='elbow' and c.get('longRadius'):terminacion+=' · LR BW · ASME B16.9'
        if c['kind']=='reducer':terminacion+=' · ASME B16.9'
        if c['kind'] in ('couplingNPT','halfCouplingNPT'):terminacion=''
        if c['kind']=='gauge':terminacion=' · NPT hembra'
        if c.get('outletEnd')=='vent45':terminacion=' · venteo a 45°'+(' · entrada NPT macho' if inlet_type=='threaded' else '')
        if c['kind']=='poncho':
            terminacion+=' · L '+format(c.get('padLengthMM',max(250,MEDIDAS[c['outNps']]['odMM']*2)),'g')+' mm · e '+format(c.get('padThicknessMM',6),'g')+' mm · '+format(c.get('padCoverageDeg',160),'g')+'°'
        if perfil(c):
            p=perfil(c)
            agregar(c['kind'],nps,'NPT' if p['exit']!='flanged' and roscada else rating,c['outNps'] if c['profile']=='BUSH' else None,etiqueta=p['label'])
        else:agregar(c['kind'],nps,'NPT' if roscada and (c['kind'] != 'valve' or c.get('valveConnection') == 'threaded') else rating+' / '+c.get('outletRating',rating) if alivio else rating,salida,c['lengthMM'],c['bendAngle'] if c['kind']=='elbow' else c['valveType'] if c['kind']=='valve' else c['reduction'],terminacion)
        tipo='threaded' if c['kind']=='thredolet' or (roscada and c['kind']!='halfCouplingNPT') or end_thread else 'flanged' if c['kind'] in ('pipe','elbow','tee','reducer') and c.get('outletEnd')=='flanged' or c['kind']=='valve' or c['kind'] in ('flange','flangeSW') and extremo!='flanged' else 'plain'
        if c['kind'] == 'valve':
            tipo = EXTREMOS_VALVULA[c.get('valveConnection', 'flanged')][1]
        if perfil(c):tipo=salida_perfil(c,extremo)
        if tipo!='closed' and c['kind'] not in ('cap','gauge') and c.get('outletEnd')!='vent45':puertos[c['id']+':out']=(c['outNps'] if c.get('profile')=='BUSH' or c['kind'] in ('reducer','weldolet','sockolet','thredolet','latrolet','elbolet','poncho') or alivio else nps,tipo,c.get('outletRating',rating) if alivio else rating)
        if c['kind']=='tee':puertos[c['id']+':branch']=(nps if c.get('teeEntry')=='branch' else c['branchNps'],salida_perfil(c,extremo) if perfil(c) else 'flanged' if c.get('branchEnd')=='flanged' else 'plain',rating)
        if c['kind'] in ('pipe','elbow'):puertos[c['id']+':tap']=(nps,'run',rating)
        if c['kind'] in ('tee','pipe') and es_inicio_libre(c['parentPort']):puertos[c['id']+':in']=(inlet_nps,inlet_type if c['kind']=='pipe' or perfil(c) else 'plain',rating)
    output=list(rows.values())
    for repair in diseno.get('repairs',[]):
        host=next(c for c in diseno['components'] if c['id']==repair['hostId'])
        nps=puertos[host['id']+':out'][0]
        output.append({'description':REPAIRS[repair['type']]+' · '+repair['tag'],'nps':MEDIDAS[nps]['label']+' · e '+format(repair['thicknessMM'],'g')+' mm','rating':'—','quantity':1,'lengthMM':repair['lengthMM']})
    return output
