"""Lecturas de Sheets para informes visuales. Nunca repetir escrituras."""
import random
import time

from gspread.exceptions import APIError
from gspread.http_client import HTTPClient


class ClienteLecturas(HTTPClient):
    def request(self, method, endpoint, *args, **kwargs):
        if method.lower() != "get":
            return super().request(method, endpoint, *args, **kwargs)

        # Seis esperas cubren una ventana de cuota sin sincronizar a los usuarios.
        for intento in range(7):
            try:
                return super().request(method, endpoint, *args, **kwargs)
            except APIError as exc:
                if exc.response.status_code != 429 or intento == 6:
                    raise
                segundos = exc.response.headers.get("Retry-After", "")
                demora = max(2**intento, int(segundos) if segundos.isdigit() else 0)
                if demora > 65:
                    raise
                time.sleep(demora + random.random())


def fila_actual(hoja, numero):
    """Consultar solo identificadores. Nunca escribir usando posiciones en caché."""
    clave = numero.strip().casefold()
    if not clave:
        raise ValueError("Falta el número de informe.")
    filas = [i for i, fila in enumerate(hoja.get("A2:A"), 2)
             if fila and fila[0].strip().casefold() == clave]
    if len(filas) > 1:
        raise ValueError("Hay números de informe duplicados. Revisa el historial antes de continuar.")
    return filas[0] if filas else None
