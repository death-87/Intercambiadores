import unittest
from base64 import b64encode
from unittest.mock import Mock, patch

from gspread.exceptions import APIError
from gspread.http_client import HTTPClient
from requests import Response

from inspecciones import fotos_visuales as fotos, lectura_visual as lectura
from inspecciones.cuota_sheets import ClienteLecturas, fila_actual


def fallo(estado):
    respuesta = Response()
    respuesta.status_code = estado
    respuesta._content = b'{"error":{"code":429,"message":"quota"}}'
    return APIError(respuesta)


class Cuota(unittest.TestCase):
    def setUp(self):
        self.cliente = ClienteLecturas(None, session=Mock())

    @patch("inspecciones.cuota_sheets.time.sleep")
    def test_espera_progresiva(self, pausa):
        error = fallo(429)
        error.response.headers["Retry-After"] = "3"
        with patch.object(HTTPClient, "request", side_effect=[error, fallo(429), fallo(429), "ok"]):
            self.assertEqual(self.cliente.request("get", "url"), "ok")
        self.assertEqual([int(x.args[0]) for x in pausa.call_args_list], [3, 2, 4])

    @patch("inspecciones.cuota_sheets.time.sleep")
    def test_limite_y_escrituras_sin_reintentos(self, pausa):
        for verbo, codigo, veces in [("get", 429, 7), ("get", 403, 1), ("post", 429, 1),
                                     ("put", 429, 1), ("delete", 429, 1)]:
            with patch.object(HTTPClient, "request", side_effect=fallo(codigo)) as enviar:
                with self.assertRaises(APIError):
                    self.cliente.request(verbo, "url")
                self.assertEqual(enviar.call_count, veces)
        self.assertEqual(pausa.call_count, 6)

    def test_fila_sin_cache_y_duplicados(self):
        hoja = Mock()
        hoja.get.side_effect = [[[], [" A "]], [["A"]], [], [["A"], ["a"]]]
        self.assertEqual(fila_actual(hoja, "a"), 3)
        self.assertEqual(fila_actual(hoja, "a"), 2)
        self.assertIsNone(fila_actual(hoja, "a"))
        with self.assertRaises(ValueError):
            fila_actual(hoja, "a")
        self.assertTrue(all(x.args == ("A2:A",) for x in hoja.get.call_args_list))

    def test_indice_antiguo_no_abre_otro_informe(self):
        hoja = Mock()
        hoja.get.return_value = [["B"]]
        with self.assertRaises(ValueError):
            lectura.leer(hoja, [(2, "A", "tag")], "A")

    def test_verificar_cinco_fotos_sin_releer_indice(self):
        libro = Mock()
        hoja = libro.worksheet.return_value
        datos = [bytes([j]) for j in range(5)]
        mapa = {fotos.huella(b): b for b in datos}
        hoja.col_values.return_value = ["sha256", *sorted(mapa)]
        hoja.batch_get.return_value = [[[b64encode(mapa[k]).decode()]] for k in sorted(mapa)]
        fotos.guardar_fotos(libro, [(b, "") for b in datos], set(mapa))
        libro.worksheet.assert_called_once()
        hoja.col_values.assert_called_once()
        hoja.batch_get.assert_called_once()
        hoja.append_rows.assert_not_called()
        hoja.batch_get.return_value[0] = [["YWJj"]]
        with self.assertRaises(ValueError):
            fotos.guardar_fotos(libro, [(b, "") for b in datos], set(mapa))

    def test_verificar_foto_nueva_despues_de_insertar(self):
        libro = Mock()
        hoja = libro.worksheet.return_value
        clave = fotos.huella(b"abc")
        hoja.col_values.side_effect = [["sha256"], ["sha256", clave]]
        hoja.batch_get.return_value = [[["YWJj"]]]
        fotos.guardar_fotos(libro, [(b"abc", "")], {clave})
        hoja.append_rows.assert_called_once()
        self.assertEqual(hoja.col_values.call_count, 2)
        hoja.batch_get.assert_called_once_with(["B2:Z2"])
