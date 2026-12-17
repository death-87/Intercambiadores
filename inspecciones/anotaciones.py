import base64
import io
import hashlib
import math
import re
from pathlib import Path
from uuid import uuid4

import streamlit as st
import streamlit.components.v1 as components
from PIL import Image, ImageDraw, ImageFont, ImageOps

_editor = components.declare_component("marcas_foto", path=str(Path(__file__).with_name("editor_fotos")))


def validar_marcas(marcas):
    if not isinstance(marcas, list) or len(marcas) > 250:
        raise ValueError("Se admiten hasta 250 marcas por foto.")
    for marca in marcas:
        if marca.get("giro", 0) not in (0, 1, 2, 3):
            raise ValueError("Rotación inválida.")
        tipo = marca["tipo"]
        puntos = marca["p"]
        if tipo not in ("Flecha", "Lápiz", "Marcador", "Texto", "Círculo") or not re.fullmatch(r"#[0-9a-fA-F]{6}", marca["color"]):
            raise ValueError("Marca de foto no válida.")
        if not 1 <= marca["g"] <= 20 or not 1 <= len(puntos) <= 10000:
            raise ValueError("Tamaño de marca no válido.")
        if any(len(p) != 2 or any(not isinstance(v, (int, float)) or not 0 <= v <= 1000 for v in p) for p in puntos):
            raise ValueError("Coordenadas de marca no válidas.")
        if tipo == "Texto" and not (isinstance(marca["texto"], str) and 1 <= len(marca["texto"]) <= 160):
            raise ValueError("El texto debe tener entre 1 y 160 caracteres.")


def clave_foto(indice, original):
    return f"{indice}_{hashlib.sha256(original).hexdigest()}"


def recuperar_capas(fotos, capas):
    """Recupera sólo marcas válidas, asociadas al original y su posición."""
    if not isinstance(capas, dict):
        return {}
    resultado = {}
    for indice, (original, _) in enumerate(fotos):
        clave = clave_foto(indice, original)
        entrada = capas.get(clave)
        if not isinstance(entrada, dict):
            continue
        marcas = entrada.get("marcas", [])
        giro = entrada.get("giro", 0)
        if giro not in (0, 1, 2, 3):
            continue
        try:
            validar_marcas(marcas)
        except (IndexError, KeyError, TypeError, ValueError, OverflowError):
            continue
        if marcas or giro:
            resultado[clave] = {"marcas": marcas}
            if giro:
                resultado[clave]["giro"] = giro
    return resultado


def foto_marcada(original, marcas):
    if not marcas:
        return original
    validar_marcas(marcas)
    with Image.open(io.BytesIO(original)) as fuente:
        foto = ImageOps.exif_transpose(fuente).convert("RGB")
    escala = max(foto.size) / 1000
    for marca in marcas:
        puntos = [(round(x * escala), round(y * escala)) for x, y in marca["p"]]
        tipo, color = marca["tipo"], marca["color"]
        grosor = max(1, round(marca["g"] * escala * (4 if tipo == "Marcador" else 1)))
        capa = Image.new("RGBA", foto.size)
        dibujo = ImageDraw.Draw(capa)
        if tipo == "Círculo":
            (x, y), (u, v) = puntos[0], puntos[-1]
            dibujo.ellipse((min(x, u), min(y, v), max(x, u), max(y, v)), outline=color, width=grosor)
        elif tipo == "Texto":
            tam = max(1, round((18 + 2 * marca["g"]) * escala))
            try:
                fuente = ImageFont.truetype("DejaVuSans.ttf", tam)
            except OSError:
                fuente = ImageFont.load_default(size=tam)
            giro = marca.get("giro", 0)
            x, y = puntos[0]
            if giro:
                capa = capa.rotate(90 * giro, expand=True)
                x, y = [(x, y), (y, foto.width - x), (foto.width - x, foto.height - y),
                        (foto.height - y, x)][giro]
                dibujo = ImageDraw.Draw(capa)
            dibujo.text((x, y), marca["texto"], fill=color, font=fuente, anchor="lt")
            if giro:
                capa = capa.rotate(-90 * giro, expand=True)
        else:
            if tipo == "Marcador":
                color += "55"
            dibujo.line(puntos, fill=color, width=grosor, joint="curve")
            radio = grosor / 2
            for x, y in (puntos[0], puntos[-1]):
                dibujo.ellipse((x-radio, y-radio, x+radio, y+radio), fill=color)
            if tipo == "Flecha" and puntos[0] != puntos[-1]:
                x, y = puntos[-1]
                ang = math.atan2(y-puntos[0][1], x-puntos[0][0])
                largo = max(14 * escala, 4 * grosor)
                dibujo.polygon([(x, y)] + [(x-largo*math.cos(ang+d), y-largo*math.sin(ang+d)) for d in (-0.5, 0.5)], fill=color)
        foto.paste(capa, mask=capa.getchannel("A"))
    salida = io.BytesIO()
    foto.save(salida, "JPEG", quality=94)
    return salida.getvalue()


@st.dialog("Marcar imagen", width="large")
def _dialogo(original, registro, clave):
    with Image.open(io.BytesIO(original)) as imagen:
        vista = ImageOps.exif_transpose(imagen).convert("RGB")
        vista.thumbnail((1600, 1600))
        flujo = io.BytesIO()
        vista.save(flujo, "JPEG", quality=90)
    resultado = _editor(imagen=base64.b64encode(flujo.getvalue()).decode(),
                        marcas=registro.get("marcas", []), key=clave, default=None)
    if resultado is not None:
        try:
            validar_marcas(resultado)
        except (IndexError, KeyError, TypeError, ValueError, OverflowError) as exc:
            st.error(f"No se pudieron guardar las marcas: {exc}")
            return
        registro["marcas"] = resultado
        st.rerun()


def boton_marcar(original, registro, clave, etiqueta="✏️ Marcar foto", **opciones):
    if st.button(etiqueta, key=clave, **opciones):
        _dialogo(original, registro, uuid4().hex)
