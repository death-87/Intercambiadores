from datetime import date
from io import BytesIO
import unittest

from docx import Document
from pypdf import PdfReader

from inspecciones import clasico


class TestTablasClasicas(unittest.TestCase):
    def exportar(self, puntos):
        datos = dict(num_informe="123", fecha=date(2026, 12, 18), ot="", unidad="ALPG2",
                     tag="C904", descripcion="Equipo", aca="C", motivo="Prueba", alcance="Exterior")
        args = datos, {3: {"subpuntos": puntos}}, [], [], "Inspector", (None, None, None)
        doc = Document(BytesIO(clasico.word(*args)))
        pdf = PdfReader(BytesIO(clasico.pdf(*args)))
        return doc, "\n".join(p.extract_text() for p in pdf.pages)

    def test_tablas_y_orden(self):
        t = dict(titulo="Detalle", columnas=["Lugar", "Material"],
                 filas=[[f"Ubicacion{i:03d}", "Acero"] for i in range(100)])
        doc, pdf = self.exportar([dict(titulo="Inicio", contenido="Antes", tabla=t),
                                  dict(titulo="Despues", tabla=dict(t, titulo="", filas=[["Sur", "Bronce"]]))])
        tablas = doc._element.xpath("//w:tbl//w:tbl")
        self.assertEqual([len(t.tr_lst) for t in tablas], [101, 2])
        self.assertGreater(pdf.count("Lugar"), 2)
        for texto in (pdf, "".join(doc._element.xpath("//w:t/text()"))):
            claves = ["Antes", "Detalle", "Ubicacion000", "Ubicacion099", "Despues", "Bronce"]
            indices = [texto.index(k) for k in claves]
            self.assertEqual(indices, sorted(indices))
            self.assertEqual(texto.count("Ubicacion"), 100)

    def test_sin_tablas(self):
        doc, pdf = self.exportar([dict(titulo="Inspeccion", contenido="SinTabla")])
        self.assertFalse(doc._element.xpath("//w:tbl//w:tbl"))
        self.assertIn("SinTabla", pdf)
