import unittest
from io import BytesIO
from zipfile import ZipFile
from PIL import Image
from inspecciones import fotos_visuales as fv, respaldo_local as rl, lectura_visual, archivo_visual
from inspecciones.anotaciones import clave_foto


class Titulos(unittest.TestCase):
    def test_referencias(self):
        secciones = {3: {"subpuntos":[dict(contenido="Ver foto N.º 2.", temas=[dict(contenido="Ver fotografía número 3")])]}}
        self.assertEqual(fv.referencias(secciones), {2:{"3.1"}, 3:{"3.1.1"}})

    def test_respaldo_mixto(self):
        b = BytesIO()
        Image.new("RGB",(8,8)).save(b, "JPEG")
        img = b.getvalue()
        fotos = [(b"", "A"), (img, "B"), (b"", "C")]
        capa = {clave_foto(1,img):{"giro":1}}
        z = rl.crear({fv.FOTOS:fotos, "marcas_visuales":capa, "img_resguardada_2":"Sur"})
        with ZipFile(BytesIO(z)) as archivo:
            self.assertEqual(set(archivo.namelist()), {"informe.json", "img_resguardada/1.img"})
        e = rl.leer(z)
        self.assertEqual(e[fv.FOTOS], fotos[:2]+[(b"", "Sur")])
        self.assertEqual(e["marcas_visuales"][clave_foto(1,img)], {"giro":1})
        self.assertEqual(e["fotos_manuales"], {fv.huella(img)})
        self.assertFalse(lectura_visual.requiere_drive({"fotos":[{"pendiente":True}], "esquemas":[]}))
        with ZipFile(BytesIO(fv.respaldo_zip(fotos,fotos))) as archivo:
            self.assertIn("Foto_002.jpeg",archivo.namelist())
            self.assertIn(b"pendiente",archivo.read("Titulos.txt"))
        self.assertEqual([x[0] for x in archivo_visual.archivos("1",{},fotos,fotos,[])],
                         ["Foto_002.jpeg","Titulos.txt"])
