import unittest
from io import BytesIO

from docx import Document
from PIL import Image
from reportlab.pdfgen.canvas import Canvas
from reportlab.lib.utils import ImageReader

from inspecciones.normalizar import construir, extraer, SECCIONES


class TestNormalizar(unittest.TestCase):
    def test_word(self):
        doc = Document()
        doc.add_heading("1. Antecedentes", 1)
        doc.add_paragraph("Origen")
        doc.add_heading("Resultados de la inspección", 1)
        doc.add_heading("Bomba", 2)
        doc.add_heading("Anclajes", 3)
        doc.add_paragraph("Se observa corrosión.")
        doc.add_heading("4. Recomendaciones", 1)
        doc.add_paragraph("Revisar.")
        doc.add_paragraph("Registro fotográfico")
        buf = BytesIO()
        Image.new("RGB", (150, 110), "green").save(buf, "PNG")
        doc.add_picture(buf)
        doc.add_paragraph("Foto 1. Apoyo norte")
        out = BytesIO()
        doc.save(out)
        filas, fotos, *_ = extraer(out.getvalue(), "docx", lambda f:f.getvalue())
        self.assertEqual(fotos[0]["pie"], "Apoyo norte")
        s = construir(filas)
        self.assertEqual(list(s), [1,3,4])
        self.assertEqual(s[3][0]["temas"][0]["titulo"], "Anclajes")
        self.assertEqual(s[3][0]["temas"][0]["contenido"], "Se observa corrosión.")

    def test_pdf(self):
        b = BytesIO()
        c = Canvas(b)
        c.drawString(30,750,"3. Resultados de la inspección")
        c.drawString(30,730,"3.1 Equipo")
        c.drawString(30,710,"Revisado.")
        c.drawString(30,690,"Registro fotográfico")
        for n, x in enumerate([30,310],1):
            img = Image.new("RGB", (220,150), ("red","green")[n-1])
            c.drawImage(ImageReader(img), x, 490, 220,150)
            c.drawString(x, 474, f"{n}. Apoyo {n}")
        c.save()
        filas, fotos, *_ = extraer(b.getvalue(), "pdf", lambda f:f.getvalue())
        self.assertEqual([x["pie"] for x in fotos],["Apoyo 1","Apoyo 2"])
        self.assertEqual(construir(filas)[3][0]["contenido"],"Revisado.")

    def test_orden(self):
        rows = [{"Sección": SECCIONES[0], "Título":str(n), "Orden":n} for n in [5,1]]
        self.assertEqual(construir(rows)[1][0]["titulo"],"1")
        rows[-1]["Tipo"] = "Tema"
        with self.assertRaises(ValueError):
            construir(rows)
