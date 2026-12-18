"""Consulta de resguardos sin descargar el contenido de otros informes."""
from .capacidad_visual import desempaquetar
from .tablas_excel import plano
from .temas import numerados


def historial(hoja):
    return [(i, f[0].strip(), f[4].strip() if len(f) > 4 else "")
            for i, f in enumerate(hoja.get("A2:E"), 2) if f and f[0].strip()]


def leer(hoja, indice, numero):
    posiciones = [i for i, n, _ in indice if n.casefold() == numero.casefold()]
    if len(posiciones) != 1:
        raise ValueError("El número no identifica un único informe en el historial.")
    i = posiciones[0]
    filas = hoja.get(f"A{i}:L{i}")
    if not filas or not filas[0] or filas[0][0].strip().casefold() != numero.casefold():
        raise ValueError("El historial cambió. Vuelve a seleccionar el informe.")
    f = filas[0]
    if len(f) < 10 or not f[9]:
        raise ValueError("El resguardo no contiene la columna de secciones. Revisa la copia original.")
    datos = desempaquetar(f[9])
    media = datos.pop("_media", {})
    return f, {int(k): v for k, v in datos.items()}, media


def requiere_drive(media):
    return any(media.get(k) is None or any(not m.get("pendiente") and not m.get("manual") for m in media[k])
               for k in ("fotos", "esquemas"))


def vista(fila, secciones, media):
    lineas = [f"Informe {fila[0]} · {fila[2]} · {fila[3]} · {fila[4]}", fila[5],
              "Motivo", fila[7], "Alcance", fila[8]]
    for n, sec in sorted(secciones.items()):
        lineas.append(f"\n{n}. {sec.get('titulo', '')}")
        for num, p in numerados(n, sec.get("subpuntos", [])):
            lineas.extend([f"{num} {p.get('titulo', '')}", p.get("contenido", "")])
            if p.get("tabla"):
                lineas.append(plano(p["tabla"]))
    for k in ("fotos", "esquemas"):
        if media.get(k):
            lineas.append("\n" + k.capitalize())
            lineas.extend(f"{i}. {m.get('leyenda', '')}" + (" (pendiente)" if m.get("pendiente") else "") for i, m in enumerate(media[k], 1))
    return "\n".join(lineas)
