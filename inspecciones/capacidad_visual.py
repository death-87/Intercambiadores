"""Almacenamiento compatible con el JSON histórico de la hoja de informes."""
import base64
import binascii
import json
import zlib

PREFIJO = "JNIV1:"
MAX_CELDA = 50000
MAX_DATOS = 2_000_000


def empaquetar(datos):
    texto = json.dumps(datos, ensure_ascii=False, separators=(",", ":"))
    if len(texto.encode("utf-16-le")) <= 2 * MAX_CELDA:
        return texto
    bruto = texto.encode("utf-8")
    if len(bruto) <= MAX_DATOS:
        salida = PREFIJO + base64.b64encode(zlib.compress(bruto, 9)).decode("ascii")
        if len(salida) <= MAX_CELDA:
            return salida
    raise ValueError("El informe excede la capacidad incluso comprimido. Conserva el borrador y revisa el volumen de texto y marcas.")


def desempaquetar(texto):
    if not texto.startswith(PREFIJO):
        return json.loads(texto)
    try:
        if len(texto) > MAX_CELDA:
            raise ValueError
        bloque = base64.b64decode(texto[len(PREFIJO):], validate=True)
        lector = zlib.decompressobj()
        bruto = lector.decompress(bloque, MAX_DATOS + 1)
        if len(bruto) > MAX_DATOS or not lector.eof or lector.unused_data:
            raise ValueError
        datos = json.loads(bruto.decode("utf-8"))
        if not isinstance(datos, dict):
            raise ValueError
        return datos
    except (ValueError, binascii.Error, zlib.error) as exc:
        raise ValueError("Resguardo comprimido incompleto o dañado. Revisa la copia original.") from exc
