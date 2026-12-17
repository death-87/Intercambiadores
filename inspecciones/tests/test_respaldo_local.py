import unittest
from datetime import date
from io import BytesIO

from PIL import Image
from docx import Document
from inspecciones.respaldo_local import crear, leer, clave_foto
from inspecciones.normalizar import extraer


class Copia(unittest.TestCase):
    def test_portable(self):
        buf = BytesIO()
        Image.new("RGB", (24,32)).save(buf,"PNG")
        b = buf.getvalue()
        e = dict(num_informe="1779", fecha=date.today(), usuario_actual="privado",
                 cant_subpuntos_sec_1=1, tit_1_1="Equipo", cont_1_1="Hallazgo",
                 imagenes_cargadas_resguardo=[(b,"Anterior")], img_resguardada_0="Nuevo",
                 esquemas_cargados_resguardo=[(b,"Plano")],
                 marcas_visuales={clave_foto(0,b):{"giro":1}})
        r = leer(crear(e))
        self.assertNotIn("usuario_actual",r)
        self.assertEqual(r["imagenes_cargadas_resguardo"],[(b,"Nuevo")])
        for k in ("fecha","cont_1_1","esquemas_cargados_resguardo","marcas_visuales"):
            self.assertEqual(r[k],e[k])

    def test_texto(self):
        doc = Document()
        doc.add_paragraph("Registro fotográfico")
        for i in range(1,19):
            doc.add_paragraph(f"{i}. Vista general")
        buf = BytesIO()
        doc.save(buf)
        _, fotos, _, pies, _ = extraer(buf.getvalue(),"docx",bytes)
        self.assertFalse(fotos)
        self.assertEqual(len(pies),18)
