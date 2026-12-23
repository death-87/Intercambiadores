"""Conexiones, catálogo compartido y exportaciones del editor de piping."""
import copy
import io
import json
from pathlib import Path
import shutil
import subprocess
import unittest
from piping_core import CATALOGO, MEDIDAS, validar_piping, materiales_piping

ROOT=Path(__file__).resolve().parents[1]


class PipingTests(unittest.TestCase):
    def setUp(self):
        self.design=json.loads((ROOT/'visor_piping'/'ejemplo.json').read_text())

    def test_lineas_independientes_y_conexion_a_forma(self):
        salida = subprocess.check_output(['node', str(ROOT / 'tests' / 'piping_multiple_starts.mjs')], text=True)
        resultado = json.loads(salida)
        diseno = validar_piping(resultado['design'])
        self.assertEqual(materiales_piping(diseno), resultado['materials'])
        brida_invalida = copy.deepcopy(diseno)
        brida_invalida['lineStarts'][-1]['flange']['rating'] = 'BAD'
        with self.assertRaisesRegex(ValueError, 'clase'):
            validar_piping(brida_invalida)
        sin_forma = copy.deepcopy(diseno)
        sin_forma['externalObjects'] = []
        with self.assertRaisesRegex(ValueError, 'existente'):
            validar_piping(sin_forma)

    def test_inclinacion_curva_y_soldaduras(self):
        subprocess.run(['node',str(ROOT/'tests'/'pipe_shape.mjs')],check=True,capture_output=True,text=True)
        self.design['components']=self.design['components'][:1]
        pipe=self.design['components'][0]
        pipe.update(pipeYawDeg=30,pipePitchDeg=-20,pipeCurveDeg=15,pipeCurveRollDeg=90,pipeZMM=500,weldTag='W001')
        validar_piping(self.design)
        pipe['pipePitchDeg']=float('nan')
        with self.assertRaises(ValueError):validar_piping(self.design)

    def test_insercion_de_puntos_por_distancia(self):
        subprocess.run(['node', str(ROOT/'tests'/'point_edit.mjs')], check=True, capture_output=True, text=True)

    def test_perfil_reducciones_bw(self):
        subprocess.run(['node',str(ROOT/'tests'/'reducer_profile.mjs')],check=True,capture_output=True,text=True)

    def test_poncho_refuerzo(self):
        result=json.loads(subprocess.check_output(['node',str(ROOT/'tests'/'poncho.mjs')],text=True))
        design=result['design']
        validar_piping(design)
        self.assertEqual(materiales_piping(design),result['materials'])
        for change in ({'padThicknessMM':-1},{'padCoverageDeg':1},{'padLengthMM':20},{'tapOffsetMM':40},{'outNps':8},{'outNps':6}):
            invalid=copy.deepcopy(design);invalid['components'][1].update(change)
            with self.subTest(change=change),self.assertRaises(ValueError):validar_piping(invalid)

    def test_reemplazo_componentes(self):
        subprocess.run(['node',str(ROOT/'tests'/'replace_component.mjs')],check=True,capture_output=True,text=True)

    def test_soportes_anclados(self):
        subprocess.run(['node',str(ROOT/'tests'/'support_anchor.mjs')],check=True,capture_output=True,text=True)

    def test_catalogo_compartido(self):
        self.assertEqual(len(CATALOGO['items']),18)
        self.assertEqual(MEDIDAS[1.25]['odMM'],42.2)
        self.assertEqual(MEDIDAS[2]['odMM'],60.3)
        self.assertEqual(MEDIDAS[2.5]['odMM'],73)
        self.assertEqual(MEDIDAS[2]['flanges']['300#']['diameterMM'],165.1)
        self.assertEqual(MEDIDAS[2]['flanges']['300#']['boltCount'],8)
        self.assertEqual(set(MEDIDAS[2]['flanges']),{'150#','300#','600#'})

    def test_accesorios_asme(self):
        component = self.design['components'][0]
        component.update(nps=2, outNps=1, lengthMM=65)
        for kind, standard in (
            ('elbow', 'B16.9'), ('reducer', 'B16.9'), ('flangeSW', 'B16.5'),
            ('couplingSW', 'B16.11'), ('halfCouplingSW', 'B16.11'),
            ('couplingNPT', 'B16.11'), ('halfCouplingNPT', 'B16.11'),
        ):
            with self.subTest(kind=kind):
                component.update(kind=kind, longRadius=kind == 'elbow')
                self.design['components'] = [component]
                script = """
                    import fs from 'node:fs';
                    import {compute, materialRows} from './visor_piping/model.mjs';
                    const catalog = JSON.parse(fs.readFileSync('visor_piping/catalogo.json'));
                    const design = JSON.parse(fs.readFileSync(0));
                    const model = compute(design, catalog);
                    console.log(JSON.stringify({
                        rows: materialRows(model, catalog),
                        length: model.nodes[0].length,
                        endType: model.nodes[0].endType,
                    }));
                """
                result = json.loads(subprocess.check_output(
                    ['node', '--input-type=module', '-e', script],
                    input=json.dumps(self.design), text=True, cwd=ROOT,
                ))
                self.assertEqual(materiales_piping(self.design), result['rows'])
                self.assertIn(standard, result['rows'][0]['description'])
                if kind == 'elbow':
                    self.assertAlmostEqual(result['length'], 76.2 * 3.141592653589793 / 2)
                if kind.endswith('NPT'):
                    self.assertEqual(result['endType'], 'threaded' if kind == 'couplingNPT' else 'plain')

    def test_derivaciones_de_catalogo(self):
        host, fitting = self.design['components'][:2]
        host.update(nps=2, lengthMM=500, outletEnd='welded')
        fitting.update(parentPort=host['id'] + ':tap', outNps=0.5, kind='weldolet', tapOffsetMM=250)
        self.design['components'] = [host, fitting]
        script = """
            import fs from 'node:fs';
            import {compute, materialRows} from './visor_piping/model.mjs';
            const catalog = JSON.parse(fs.readFileSync('visor_piping/catalogo.json'));
            const design = JSON.parse(fs.readFileSync(0));
            const model = compute(design, catalog);
            console.log(JSON.stringify({length: model.nodes[1].length, rows: materialRows(model, catalog)}));
        """
        for kind, height in [('weldolet', 19.05), ('elbolet', 40.48125)]:
            if kind == 'elbolet':
                host.update(kind='elbow', bendAngle=90, longRadius=True)
                fitting.update(kind=kind, tapOffsetMM=0, catalogElbolet=True)
            result = json.loads(subprocess.check_output(
                ['node', '--input-type=module', '-e', script],
                input=json.dumps(self.design), text=True, cwd=ROOT,
            ))
            self.assertAlmostEqual(result['length'], height)
            self.assertEqual(materiales_piping(self.design), result['rows'])
        host['bendAngle'] = 45
        with self.assertRaisesRegex(ValueError, 'LR de 90'):
            validar_piping(self.design)

    def test_materiales_incluyen_contrapartes(self):
        rows=materiales_piping(self.design)
        self.assertEqual(sum(r['quantity'] for r in rows if r['description']=='Brida WN'),5)
        pipes=next(r for r in rows if r['description']=='Tramo recto' and r['nps']=='2"')
        self.assertEqual((pipes['quantity'],pipes['lengthMM']),(2,1500))
        valves=next(r for r in rows if r['description'].startswith('Válvula'))
        self.assertEqual((valves['rating'],valves['quantity']),('300#',1))

    def test_rechaza_conexiones_rotas_o_duplicadas(self):
        for parent in ['inexistente:out','p1:out','bc1:out']:
            design=copy.deepcopy(self.design)
            node=copy.deepcopy(design['components'][0]);node.update(id='otro',parentPort=parent)
            design['components'].append(node)
            with self.subTest(parent=parent),self.assertRaises(ValueError):validar_piping(design)
        design=copy.deepcopy(self.design);design['components'][0]['lengthMM']=float('nan')
        with self.assertRaises(ValueError):validar_piping(design)
        design=copy.deepcopy(self.design);design['components'][4]['branchNps']=24
        with self.assertRaises(ValueError):validar_piping(design)

    @unittest.skipUnless(shutil.which('node'),'Node no está instalado')
    def test_materiales_coinciden_con_motor_3d(self):
        code='''import fs from 'node:fs';import {compute,materialRows} from MODEL;const d=JSON.parse(fs.readFileSync(DESIGN,'utf8')),c=JSON.parse(fs.readFileSync(CATALOG,'utf8'));console.log(JSON.stringify(materialRows(compute(d,c),c)));'''
        code=code.replace('MODEL',json.dumps((ROOT/'visor_piping'/'model.mjs').as_uri())).replace('DESIGN',json.dumps(str(ROOT/'visor_piping'/'ejemplo.json'))).replace('CATALOG',json.dumps(str(ROOT/'visor_piping'/'catalogo.json')))
        actual=json.loads(subprocess.check_output(['node','--input-type=module','-e',code],text=True))
        self.assertEqual(actual,materiales_piping(self.design))

    @unittest.skipUnless(shutil.which('node'),'Node no está instalado')
    def test_equipo_valvulas_y_acoplamiento(self):
        result=json.loads(subprocess.check_output(['node',str(ROOT/'tests'/'piping_equipment.mjs')],text=True))
        design=result['design']
        self.assertEqual(validar_piping(design),design)
        self.assertEqual(materiales_piping(design),result['materials'])
        self.assertEqual(materiales_piping(result['endDesign']),result['endMaterials'])
        self.assertEqual(materiales_piping(result['socketDesign']),result['socketMaterials'])
        self.assertEqual(materiales_piping(result['oletDesign']),result['oletMaterials'])
        self.assertEqual(materiales_piping(result['latroletDesign']),result['latroletMaterials'])
        validar_piping(result['orientedDesign'])
        self.assertEqual(materiales_piping(result['teeDesign']),result['teeMaterials'])
        self.assertEqual(materiales_piping(result['threadedDesign']),result['threadedMaterials'])
        self.assertEqual(materiales_piping(result['convertedDesign']),result['convertedMaterials'])
        self.assertEqual(materiales_piping(result['detailsDesign']),result['detailsMaterials'])
        invalid_detail=copy.deepcopy(result['detailsDesign']);invalid_detail['annotations'][0]['hostId']='missing'
        with self.assertRaises(ValueError):validar_piping(invalid_detail)
        bad_thread=copy.deepcopy(result['threadedDesign']);bad_thread['components'][3]['valveConnection']='flanged'
        with self.assertRaises(ValueError):validar_piping(bad_thread)
        self.assertEqual(materiales_piping(result['teeBranchDesign']),result['teeBranchMaterials'])
        invalid=copy.deepcopy(result['orientedDesign']);invalid['components'][3]['branchPitchDeg']=91
        with self.assertRaises(ValueError):validar_piping(invalid)
        legacy=copy.deepcopy(result['oletDesign']);legacy['components'][3]['kind']='latrolet'
        self.assertEqual(materiales_piping(legacy),result['oletMaterials'])
        self.assertEqual(legacy['components'][3]['kind'],'elbolet')
        broken=copy.deepcopy(result['socketDesign']);broken['components'][1]['tapOffsetMM']=2100
        with self.assertRaises(ValueError):validar_piping(broken)
        self.assertEqual(sum(r['quantity'] for r in result['endMaterials'] if r['description']=='Brida WN'),5)
        plate_design=copy.deepcopy(design);plate_design['equipments'][0]['nameplate']={'matrix':[1,0,0,0,0,1,0,0,0,0,1,0,0,0,0,1]}
        validar_piping(plate_design)
        for plate in ({'matrix':[1]},'invalid',{'matrix':[float('nan')]*16}):
            plate_design['equipments'][0]['nameplate']=plate
            with self.assertRaises(ValueError):validar_piping(plate_design)
        broken=copy.deepcopy(design);broken['equipments'][0]['ports']=[]
        with self.assertRaises(ValueError):validar_piping(broken)
        broken=copy.deepcopy(design);broken['equipments'][0]['asset']['data']['images']=[{'url':'https://example.com/image'}]
        with self.assertRaises(ValueError):validar_piping(broken)

    def test_pdf_omite_registros_de_inspeccion(self):
        from PIL import Image
        from pypdf import PdfReader
        from piping import pdf_piping
        design=copy.deepcopy(self.design)
        design['repairs']=[{'id':'r1','hostId':'p1','type':'type_b','tag':'RB-01','comment':'Refuerzo soldado','startMM':100,'lengthMM':300,'thicknessMM':6,'coverageDeg':90,'rollDeg':0}]
        design['annotations']=[{'id':'a1','hostType':'component','hostId':'p1','coordinates':[.5,1,0],'number':'12','text':'Verificar pérdida de espesor','style':'both','color':'#c74336','offsetX':100,'offsetY':-70}]
        buf=io.BytesIO();Image.new('RGB',(100,60),'white').save(buf,format='PNG')
        reader=PdfReader(io.BytesIO(pdf_piping(design,buf.getvalue())))
        text='\n'.join(page.extract_text() for page in reader.pages)
        self.assertNotIn('Reparaciones y marcas de inspección', text)
        self.assertNotIn('Registro de reparaciones', text)
        self.assertNotIn('Verificar pérdida de espesor', text)

    def test_pdf_detalles_y_cotas_soportes(self):
        from PIL import Image
        from pypdf import PdfReader
        from piping import pdf_piping
        subprocess.run(['node',str(ROOT/'tests'/'support_dimensions.mjs')],check=True,capture_output=True,text=True)
        design=copy.deepcopy(self.design)
        design['northRose']={'visible':True,'locked':True,'angleDeg':35}
        design['externalObjects']=[{'id':str(i),'tag':'SOP-'+str(i),'kind':'support','a':200,'b':400,'height':100,'position':[i*100,0,0],'rotation':[0,0,0],'seatPipe':'p1','seatMM':i*100} for i in (1,2)]
        buf=io.BytesIO();Image.new('RGB',(3200,1800),'white').save(buf,format='PNG')
        reader=PdfReader(io.BytesIO(pdf_piping(design,buf.getvalue(),'2x2')))
        text='\n'.join(page.extract_text() for page in reader.pages)
        self.assertEqual(len(reader.pages),6)
        self.assertIn('Detalle 4 / 4',text)
        self.assertIn('SOP-1',text)
        self.assertIn('100.0',text)
        with self.assertRaises(ValueError):pdf_piping(design,buf.getvalue(),'invalid')
        invalid=copy.deepcopy(design);invalid['northRose']['angleDeg']=float('nan')
        with self.assertRaises(ValueError):validar_piping(invalid)

    def test_pdf_tabla_de_soportes_debajo_del_isometrico(self):
        from PIL import Image, ImageDraw
        from pypdf import PdfReader
        from piping import filas_distancias_soportes, pdf_piping

        design = copy.deepcopy(self.design)
        primero = design['components'][0]
        segundo = {**primero, 'id': 'p1b', 'tag': 'Tubo B', 'parentPort': 'p1:out',
                   'lengthMM': primero['lengthMM'] - 250, 'weldTag': 'W001', 'inletEnd': 'welded'}
        primero.update(lengthMM=250, outletEnd='welded')
        for componente in design['components'][1:]:
            if componente['parentPort'] == 'p1:out':
                componente['parentPort'] = 'p1b:out'
        design['components'].insert(1, segundo)
        design['externalObjects'] = [
            {'id': str(i), 'tag': f'SP{i}', 'kind': 'support', 'a': 200, 'b': 400,
             'height': 100, 'position': [i * 100, 0, 0], 'rotation': [0, 0, 0],
             'seatPipe': 'p1b' if i == 3 else 'p1', 'seatMM': 50 if i == 3 else i * 100, 'comment': f'Comentario del SP{i}'}
            for i in (3, 1, 2)
        ]
        design['externalObjects'][0].update(inletGuides=True, inletGuideSide='left', guides=True)
        design['externalObjects'].insert(0, {
            'id': 'bloque', 'tag': 'Bloque', 'kind': 'support', 'a': 200, 'b': 400,
            'height': 100, 'position': [0, 0, 0], 'rotation': [0, 0, 0],
        })
        filas = filas_distancias_soportes(design)
        self.assertEqual(filas, [
            ['SP1', 'SP2', '100.0'], ['SP2', 'SP3', '100.0'],
        ])
        buf = io.BytesIO()
        capture = Image.new('RGB', (3200, 1800), 'white')
        ImageDraw.Draw(capture).rectangle((600, 450, 2600, 1350), fill='black')
        capture.save(buf, format='PNG')
        reader = PdfReader(io.BytesIO(pdf_piping(design, buf.getvalue(), '2x1')))
        first_page = reader.pages[0].extract_text()
        self.assertLess(reader.pages[0].images[0].image.width, capture.width)
        self.assertIn('Distancias entre soportes', first_page)
        self.assertNotIn('Comentario del SP3', first_page.split('Observaciones del estado de soportes')[0])
        text = '\n'.join(page.extract_text() for page in reader.pages)
        self.assertIn('Comentario del SP3', text)
        self.assertIn('Guías perfil L', text)
        self.assertIn('Comentario del SP3\nSí\n', text)
        self.assertIn('Comentario del SP1\nNo\n', text)
        self.assertLess(text.index('Comentario del SP3'), text.index('Bloque'))
        self.assertLess(text.index('Distancias entre soportes'), text.index('Observaciones del estado de soportes'))
        self.assertIn('Isométrico ampliado', text)
        self.assertNotIn('Vistas interrumpidas', text)

    def test_pdf_distancias_en_dos_columnas_y_varias_hojas(self):
        from PIL import Image
        from pypdf import PdfReader
        from piping import pdf_piping

        self.design['externalObjects'] = [
            {'id': str(i), 'tag': f'SP-{i:03}', 'kind': 'support', 'a': 200, 'b': 400,
             'height': 100, 'position': [i * 10, 0, 0], 'rotation': [0, 0, 0],
             'seatPipe': 'p1', 'seatMM': i * 10}
            for i in range(1, 101)
        ]
        buf = io.BytesIO()
        Image.new('RGB', (3200, 1800), 'white').save(buf, format='PNG')
        reader = PdfReader(io.BytesIO(pdf_piping(self.design, buf.getvalue())))
        texts = [page.extract_text() for page in reader.pages]
        distance_pages = [text for text in texts if 'Distancias entre soportes' in text]
        self.assertGreaterEqual(len(distance_pages), 2)
        self.assertEqual(distance_pages[0].count('Desde'), 2)
        self.assertEqual(sum(text.count('10.0') for text in distance_pages), 99)
        text = '\n'.join(texts)
        self.assertLess(text.rindex('Distancias entre soportes'), text.index('Observaciones del estado de soportes'))
        self.assertIn('SP-100', text)

    def test_exportacion_pdf(self):
        from PIL import Image
        from pypdf import PdfReader
        from piping import pdf_piping
        buf=io.BytesIO();Image.new('RGB',(100,60),'white').save(buf,format='PNG')
        data=pdf_piping(self.design,buf.getvalue());reader=PdfReader(io.BytesIO(data))
        text='\n'.join(page.extract_text() for page in reader.pages)
        self.assertTrue(reader.pages[0].images)
        self.assertNotIn('Listado de materiales', text)
        self.assertIn('Jndigital',text)
        self.assertNotIn('Codo 45',text)
        with self.assertRaises(ValueError):pdf_piping(self.design,b'invalid')


if __name__=='__main__':unittest.main()
