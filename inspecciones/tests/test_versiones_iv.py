import unittest
from inspecciones import versiones_iv as iv


class Hoja:
    col_count = 20

    def __init__(self):
        self.rows = [iv.COLUMNAS.copy()]

    def row_values(self, n):
        return self.rows[n-1]

    def append_row(self, fila, **kwargs):
        self.rows.append(fila)
        n = len(self.rows)
        return {"updates": {"updatedRange": f"VERSIONES_IV!A{n}:H{n}"}}

    def get(self, rango):
        return [self.rows[int(rango.split(":")[0][1:])-1]]


class PruebaVersiones(unittest.TestCase):
    def setUp(self):
        self.h = Hoja()
        self.v = {"datos": {"num_informe": "1779"}, "fotos": [{"leyenda": "Tapón"}],
                  "esquemas": [], "secciones": {"1": {"titulo": "Antecedentes", "subpuntos": [
                      {"titulo": "A", "contenido": "", "temas": [{"titulo": "Roscas", "contenido": "Revisar"}]}]}}}

    def guardar(self):
        iv.guardar(self.h, iv.codificar(self.v), "test", "Edición")

    def test_no_sobrescribe(self):
        self.guardar()
        self.v["datos"]["tag"] = "Otro"
        self.guardar()
        self.assertNotIn("tag", iv.leer(self.h, 2, self.h.rows[1][0])["datos"])
        self.assertEqual(self.v, iv.leer(self.h, 3, self.h.rows[2][0]))

    def test_fragmentos(self):
        self.v["datos"]["descripcion"] = "á" * 90000
        self.guardar()
        self.h.rows[1].pop()
        with self.assertRaises(ValueError):
            iv.leer(self.h, 2, self.h.rows[1][0])

    def test_alteracion(self):
        self.guardar()
        self.h.rows[1][-1] += " "
        with self.assertRaises(ValueError):
            iv.leer(self.h, 2, self.h.rows[1][0])

    def test_txt(self):
        self.assertIn("1.1.1 Roscas\nRevisar", iv.texto(self.v))
        self.assertIn("1. Tapón", iv.texto(self.v))

    def test_sin_conexion(self):
        from unittest.mock import Mock
        st = Mock(session_state={"usuario_actual": "test"})
        st.expander.return_value = unittest.mock.MagicMock()
        st.button.return_value = False
        iv.panel(st, Mock(side_effect=OSError), iv.codificar(self.v), False)
        self.assertEqual(st.download_button.call_count, 2)
        st.success.assert_not_called()
