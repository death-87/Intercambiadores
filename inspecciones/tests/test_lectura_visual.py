import unittest
from unittest.mock import Mock, call

from inspecciones import lectura_visual as lectura
from inspecciones.capacidad_visual import empaquetar


class Lectura(unittest.TestCase):
    def test_consulta_y_vista(self):
        hoja = Mock()
        datos = {3: {"titulo": "Resultados", "subpuntos": [
            {"titulo": "Superior", "temas": [{"titulo": "Roscas", "contenido": "PTFE"}]}]},
            "_media": {"fotos": [{"manual": True, "leyenda": "Venteo"}], "esquemas": []}}
        hoja.get.side_effect = [[[], ["1779", "", "", "", "VARIOS"]],
                                [["1779"] + [""] * 8 + [empaquetar(datos)]]]
        fila, sec, media = lectura.leer(hoja, lectura.historial(hoja), "1779")
        self.assertEqual(hoja.get.call_args_list, [call("A2:E"), call("A3:L3")])
        self.assertFalse(lectura.requiere_drive(media))
        texto = lectura.vista(fila, sec, media)
        self.assertIn("3.1.1 Roscas", texto)
        self.assertIn("1. Venteo", texto)

    def test_drive(self):
        self.assertTrue(lectura.requiere_drive({}))
        self.assertTrue(lectura.requiere_drive({"fotos": [{}], "esquemas": []}))

    def test_fila_movida(self):
        hoja = Mock()
        hoja.get.return_value = [["1780"]]
        with self.assertRaises(ValueError):
            lectura.leer(hoja, [(3, "1779", "")], "1779")
