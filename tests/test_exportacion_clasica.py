from datetime import date
from io import BytesIO
import unittest

from docx import Document
from PIL import Image
from pypdf import PdfReader

from inspecciones import archivo_visual, exportacion


class ExportacionClasica(unittest.TestCase):
    def setUp(self):
        self.datos = dict(num_informe="123", tag="Varios", unidad="URA-3",
                          fecha=date(2026, 8, 20), descripcion="Inspección & control",
                          ot="", aca="", motivo="Inspección", alcance="Varios",
                          envio=dict(fecha_envio="02/09/2026", revision_informe=2))
        buf = BytesIO()
        Image.new("RGB", (90, 120), "white").save(buf, "PNG")
        self.imagen = buf.getvalue()

    def test_clasico_sin_fotos(self):
        args = (self.datos, {}, [], [], "Inspector")
        resultado = exportacion.preparar(exportacion.CLASICO, "", args, None, None)
        self.assertEqual(list(resultado), ["clasico"])
        datos = resultado["clasico"]
        self.assertEqual(datos["nombre"], "IV_123_Varios_URA-3_02092026_Rev.2")
        documento = Document(BytesIO(datos["word"]))
        self.assertEqual(len(documento.inline_shapes), 1)
        cabecera = documento.tables[0].cell(0, 0)
        self.assertTrue(cabecera.paragraphs[0]._p.xpath(".//w:drawing"))
        self.assertEqual(cabecera.paragraphs[1].text, "INFORME DE INSPECCIÓN VISUAL")
        paginas = PdfReader(BytesIO(datos["pdf"])).pages
        self.assertEqual(len(paginas[0].images), 1)
        self.assertNotIn("C-707", documento._element.xml)
        self.assertIn("20/08/2026", documento._element.xml)

    def test_ambos_con_anexos(self):
        fotos = [(self.imagen, f"Sector {i}") for i in range(1, 8)]
        bloques = {1: dict(titulo="Antecedentes", subpuntos=[
            dict(titulo="Origen", contenido="Texto largo. " * 600 + "Fin del bloque")])}
        planos = [(self.imagen, "Plano")]
        args = (self.datos, bloques, fotos, planos, "Inspector", (self.imagen, None, None))
        res = exportacion.preparar(exportacion.AMBOS, "PLANTA", args,
                                   lambda *a: BytesIO(b"PDF"), lambda *a: BytesIO(b"Word"))
        self.assertEqual(res["word"], b"Word")
        clasico = res["clasico"]
        self.assertIn("_PLANTA_", clasico["nombre"])
        paginas = [p.extract_text() for p in PdfReader(BytesIO(clasico["pdf"])).pages]
        inicio = next(i for i, pagina in enumerate(paginas) if "Sector 1" in pagina)
        self.assertIn("Sector 6", paginas[inicio])
        self.assertIn("Sector 7", paginas[inicio+1])
        self.assertIn("Fin del bloque", " ".join(" ".join(paginas).split()))
        self.assertEqual(len(Document(BytesIO(clasico["word"])).inline_shapes), 10)
        nombres = [n for n, _, _ in archivo_visual.archivos("123", res, fotos, fotos, planos)]
        self.assertEqual(sum(n.endswith((".pdf", ".docx")) for n in nombres), 4)

    def test_plantilla_empresa(self):
        fotos = [(self.imagen, f"Vista {i}") for i in range(1, 15)]
        args = (self.datos, {}, fotos, [(self.imagen, "")], "Inspector")
        datos = exportacion.preparar(exportacion.CLASICO, "", args, None, None)["clasico"]
        doc = Document(BytesIO(datos["word"]))
        self.assertEqual(doc.styles["Normal"].font.name, "Calibri Light")
        self.assertEqual(doc.styles["Normal"].font.size.pt, 11)
        self.assertEqual(len(doc.inline_shapes), 16)
        self.assertEqual(len(doc.tables[0].rows), 9)
        self.assertIn("1. Antecedentes:", doc.tables[0].rows[5].cells[0].text)
        self.assertIn("Esquema de equipo", doc.tables[-2].rows[-1].cells[0].text)
        self.assertEqual(doc.tables[-1].cell(0, 0).text, "Elaborado Por:")
        paginas = [p.extract_text() for p in PdfReader(BytesIO(datos["pdf"])).pages]
        self.assertIn("Vista 6", paginas[-3])
        self.assertIn("Vista 12", paginas[-2])
        self.assertIn("Vista 14", paginas[-1])
        self.assertIn("Esquema de equipo", paginas[-1])
        self.assertIn("Inspector", paginas[-1])

    def test_antecedentes_continuan_desde_alcance(self):
        secciones = {1: dict(titulo="Antecedentes", subpuntos=[
            dict(titulo="Origen", contenido="Primer texto.\n" + "Detalle. " * 900),
            dict(titulo="Referencia", contenido="Fin de antecedentes.")])}
        args = (self.datos, secciones, [], [], "Inspector")
        datos = exportacion.preparar(exportacion.CLASICO, "", args, None, None)["clasico"]
        tabla = Document(BytesIO(datos["word"])).tables[0]
        self.assertEqual(tabla.cell(4, 0).text, "Alcance:")
        self.assertEqual(tabla.cell(5, 0).text, "1. Antecedentes:")
        self.assertEqual(tabla.cell(8, 0).text, "Primer texto.")
        self.assertFalse(tabla.cell(8, 0).paragraphs[0].paragraph_format.keep_with_next)
        for fila in tabla.rows[5:10]:
            self.assertEqual(fila._tr.xpath("./w:trPr/w:cantSplit/@w:val"),
                             ["0" if len(fila.cells[0].text) > 1200 else "1"])
            self.assertFalse(fila.cells[0].paragraphs[0].paragraph_format.page_break_before)
        self.assertFalse(tabla.rows[5]._tr.xpath(".//w:tcBorders/w:bottom"))
        self.assertFalse(tabla.rows[6]._tr.xpath(".//w:tcBorders/w:top"))
        marco = "./w:tblPr/w:tblBorders/"
        self.assertEqual(tabla._tbl.xpath(marco + "w:top/@w:sz"), ["24"])
        self.assertEqual(tabla._tbl.xpath(marco + "w:bottom/@w:sz"), ["4"])
        self.assertEqual(tabla._tbl.xpath(marco + "w:insideH/@w:val"), ["nil"])
        self.assertIn("1. Antecedentes:", PdfReader(BytesIO(datos["pdf"])).pages[0].extract_text())

    def test_linea_libre_despues_de_titulo_y_subpuntos(self):
        secciones = {1: dict(titulo="Antecedentes", subpuntos=[
            dict(titulo="Origen", contenido="Primer texto.\n\n"),
            dict(titulo="Referencia", contenido="Segundo texto.")])}
        args = (self.datos, secciones, [], [], "Inspector")
        datos = exportacion.preparar(exportacion.CLASICO, "", args, None, None)["clasico"]
        tabla = Document(BytesIO(datos["word"])).tables[0]
        for i in (6, 9, 12):
            fila = tabla.rows[i]
            self.assertEqual(fila.cells[0].text, "")
            self.assertEqual(fila._tr.xpath("./w:trPr/w:trHeight/@w:val"), ["270"])
            self.assertFalse(fila._tr.xpath(".//w:hideMark"))
        self.assertEqual(tabla.cell(7, 0).text, "1.1 Origen")
        self.assertEqual(tabla.cell(8, 0).text, "Primer texto.")
        self.assertEqual(tabla.cell(10, 0).text, "1.2 Referencia")
        self.assertEqual(tabla.cell(13, 0).text, "2. Conclusiones:")
