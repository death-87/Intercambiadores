import unittest

from inspecciones import referencias_fotos as refs


class TestReferenciasFotos(unittest.TestCase):
    def test_formatos(self):
        for referencia in ("Ver foto N.º 1", "foto número 1234", "Foto 12",
                           "VER FOTOS 2, 5 y 8", "ver la fotografía N° 007",
                           "Fotos 10–14", "Ver fotos N° 2 y N° 30", "foto #55"):
            with self.subTest(referencia=referencia):
                texto = f"A < B ({referencia})."
                self.assertEqual(list(refs.fragmentos(texto)),
                                 [("A < B (", False), (referencia, True), (").", False)])
                self.assertEqual(refs.pdf(texto), f"A &lt; B (<b>{referencia}</b>).")

    def test_varias(self):
        self.assertEqual(refs.pdf("Foto 15. Daño & óxido (ver foto 6)."),
                         "<b>Foto 15</b>. Daño &amp; óxido (<b>ver foto 6</b>).")
        self.assertEqual(refs.pdf("Registro fotográfico del C-904. Tabla 1."),
                         "Registro fotográfico del C-904. Tabla 1.")
