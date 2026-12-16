from datetime import date
from io import BytesIO
import json
import unittest

from docx import Document
from pypdf import PdfReader
from streamlit.testing.v1 import AppTest

from inspecciones import clasico
from inspecciones.agregar_equipo import anexar, planificar
from inspecciones.importar_informe import analizar, aplicar, PLANTILLA
from inspecciones.temas import restaurar, leer_punto

EJEMPLO = """4. Recomendaciones
4.1 Planta
Acción común
4.2 C-904
4.2.1 Soportes
Detalle A
4.2.2 Roscas
Detalle B"""


class Temas(unittest.TestCase):
    def test_importar_y_agregar(self):
        analizar(PLANTILLA)
        e = {}
        aplicar(e, [], *analizar(EJEMPLO))
        _, sec = analizar(EJEMPLO.replace("C-904","C-908 A"), agregar=True)
        anexar(e, planificar(e, sec))
        self.assertEqual(e["cant_subpuntos_sec_4"], 3)
        self.assertEqual(e["tit_4_3_2"], "Roscas")
        self.assertFalse(planificar(e, sec))
        aplicar(e, [], *analizar("4. Recomendaciones\n4.1 A\nTexto\n4.2 B\nTexto"))
        self.assertNotIn("temas", leer_punto(e,4,2))

    def test_numeracion_invalida(self):
        for dato in ("4.2.3 Falta uno\nDato","4.1.1 Otro\nDato","4.2.2 Vacío"):
            with self.assertRaises(ValueError):
                analizar(EJEMPLO.split("4.2.2")[0]+dato)

    def test_resguardo_y_clasico(self):
        _, sec = analizar(EJEMPLO)
        datos = json.loads(json.dumps(sec))
        e = {}
        for i,p in enumerate(datos["4"],1):
            restaurar(e,4,i,p)
        puntos = [leer_punto(e,4,i) for i in [1,2]]
        self.assertEqual(puntos,sec[4])
        args = (dict(num_informe="123", fecha=date.today(), ot="", unidad="LPG2", tag="VARIOS", descripcion="Inspección", aca="", motivo="", alcance=""),{4:dict(titulo="Recomendaciones",subpuntos=puntos)},[],[],"Inspector",(None,)*3)
        doc = Document(BytesIO(clasico.word(*args)))
        pdf = PdfReader(BytesIO(clasico.pdf(*args)))
        for texto in (doc._element.xml, ' '.join(p.extract_text() for p in pdf.pages)):
            for t in ("4.2.1", "4.2.2", "Detalle A", "Detalle B"):
                self.assertIn(t,texto)

    def test_editor(self):
        app = AppTest.from_string("""
from inspecciones.temas import editar_temas
editar_temas(1,1)
editar_temas(1,2)
""").run()
        app.button(key="tema_add_1_1").click().run()
        app.text_input(key="tit_1_1_1").set_value("Soportes").run()
        app.button(key="tema_add_1_1").click().run()
        app.button(key="tema_add_1_2").click().run()
        self.assertEqual([i.label for i in app.text_input], ["Tema (1.1.1)", "Tema (1.1.2)", "Tema (1.2.1)"])
        app.button(key="tema_del_1_1").click().run()
        self.assertEqual(app.text_input[0].value,"Soportes")
        self.assertFalse(app.exception)
