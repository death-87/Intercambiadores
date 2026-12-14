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
        self.assertFalse(documento.inline_shapes)
        self.assertNotIn("C-707", documento._element.xml)
        self.assertIn("20-08-2026", documento._element.xml)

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
        self.assertEqual(len(Document(BytesIO(clasico["word"])).inline_shapes), 9)
        nombres = [n for n, _, _ in archivo_visual.archivos("123", res, fotos, fotos, planos)]
        self.assertEqual(sum(n.endswith((".pdf", ".docx")) for n in nombres), 4)
