import unittest
from io import BytesIO
from openpyxl import Workbook
from inspecciones import tablas_excel as excel
from inspecciones.temas import leer_punto, restaurar
from inspecciones.capacidad_visual import empaquetar, desempaquetar


class TablasExcel(unittest.TestCase):
    def test_filtro_orden_y_resguardo(self):
        w = Workbook()
        for r in [["Título"], ["TAG", "Interno", "Valor", "Valor"], ["A", "oculto", 0, "Sí"], ["B", "otro", 3, "No"]]:
            w.active.append(r)
        b = BytesIO()
        w.save(b)
        libro = excel.abrir(b.getvalue())
        filas = excel.filas(libro.active)
        libro.close()
        self.assertEqual(excel.encabezado(filas), 2)
        df = excel.preparar(filas, 2)
        t = excel.seleccionar(df[df.TAG=="A"], ["Valor (2)", "Valor"], "Prueba")
        self.assertEqual(t["filas"], [["Sí", "0"]])
        p = dict(titulo="Título", contenido="", tabla=t)
        estado = {}
        restaurar(estado, 3, 1, desempaquetar(empaquetar(p)))
        self.assertEqual(leer_punto(estado, 3, 1), p)
        restaurar(estado, 3, 1, {})
        self.assertNotIn("tabla", leer_punto(estado, 3, 1))

    def test_fila_incompleta(self):
        with self.assertRaises(ValueError):
            excel.validar(dict(titulo="", columnas=["A","B"], filas=[["A"]]))
