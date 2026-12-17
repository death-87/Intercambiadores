import json
import unittest

from inspecciones.capacidad_visual import empaquetar, desempaquetar, PREFIJO


class TestCapacidadVisual(unittest.TestCase):
    def test_legacy(self):
        datos = {"1": [{"titulo": "Inspección"}]}
        self.assertEqual(desempaquetar(json.dumps(datos)), datos)
        self.assertEqual(json.loads(empaquetar(datos)), datos)

    def test_media_and_text(self):
        datos = {"3": [{"contenido": "Revisión de apoyos. " * 4000}],
                 "_media": {"fotos": [{"titulo": "Perno"}], "marcas": {"x": 1}}}
        value = empaquetar(datos)
        self.assertTrue(value.startswith(PREFIJO))
        self.assertLessEqual(len(value), 50000)
        self.assertEqual(desempaquetar(value), datos)
        with self.assertRaises(ValueError):
            desempaquetar(value[:-4])

    def test_invalid(self):
        with self.assertRaises(ValueError):
            desempaquetar(PREFIJO + "!")
        with self.assertRaises(ValueError):
            empaquetar({"1": "a" * 2000001})
