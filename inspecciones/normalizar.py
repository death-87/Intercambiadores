"""Lectura pasiva de informes. No ejecutar macros ni resolver vínculos externos."""
import re
import posixpath
import struct
from threading import Lock

_PDF_LOCK = Lock()
import unicodedata
from collections import Counter
from io import BytesIO
from zipfile import ZipFile

SECCIONES = ["Antecedentes", "Conclusiones", "Resultados de la inspección", "Recomendaciones"]
PIE = re.compile(r"^(?:(?:foto(?:graf[ií]a)?|imagen|figura)\s*(?:n[.°º ]*)?)?(\d{1,3})\s*[.:\-)]\s*(.+)", re.I)


def normal(t):
    return "".join(c for c in unicodedata.normalize("NFD", t.lower()) if not unicodedata.combining(c))


def _docx(data):
    from defusedxml.ElementTree import fromstring
    lineas, fotos = [], []
    with ZipFile(BytesIO(data)) as z:
        if len(z.infolist()) > 4000 or sum(x.file_size for x in z.infolist()) > 160_000_000:
            raise ValueError("El documento descomprimido supera la capacidad de lectura.")
        rel = {i.get("Id"): posixpath.normpath(posixpath.join("word", i.get("Target", ""))).lstrip("/")
               for i in fromstring(z.read("word/_rels/document.xml.rels"))
               if i.get("TargetMode") != "External" and i.get("Type", "").endswith("/image")}
        root = fromstring(z.read("word/document.xml"))
        styles = {}
        if "word/styles.xml" in z.namelist():
            for el in fromstring(z.read("word/styles.xml")).findall("{*}style"):
                name = el.find("{*}name")
                if name is not None:
                    styles[attr(el, "styleId")] = attr(name, "val")
        for p in root.iterfind(".//{*}p"):
            estilo = attr(p.find("./{*}pPr/{*}pStyle"), "val")
            estilo = normal(styles.get(estilo, estilo))
            nivel = re.search(r"(?:titulo|heading)\s*(\d)", estilo)
            txt = "".join(e.text or "" if e.tag.endswith("}t") else " " if e.tag.endswith(("}br", "}tab")) else "" for e in p.iter()).strip()
            for el in p.iter():
                if el.tag.endswith(("}blip", "}imagedata")):
                    path = rel.get(attr(el, "embed") or attr(el, "id"), "")
                    if path.startswith("word/media/") and path in z.namelist():
                        if len(fotos) >= 120:
                            raise ValueError("Se admiten hasta 120 imágenes.")
                        fotos.append((path, z, len(lineas)))
            if txt and ("caption" in estilo or "epigrafe" in estilo or "leyenda" in estilo):
                txt = "Foto "+str(len(fotos))+". "+txt if not PIE.match(txt) else txt
            if txt:
                lineas.append((txt, int(nivel[1]) if nivel else 0))
        imagenes = []
        cache = {}
        for path, _, idx in fotos:
            if path not in cache:
                cache[path] = z.read(path)
            pie = ""
            if idx < len(lineas):
                txt = lineas[idx][0]
                if re.match(r"^(foto|imagen|figura)", txt, re.I) or PIE.match(txt):
                    pie = txt
            imagenes.append((cache[path], pie, "Word"))
    return lineas, imagenes


def attr(e, nombre):
    return next((v for k, v in e.attrib.items() if k.split("}")[-1] == nombre), "") if e is not None else ""


def _doc(data):
    import olefile
    with olefile.OleFileIO(BytesIO(data)) as ole:
        w = ole.openstream("WordDocument").read()
        flags = struct.unpack_from("<H", w, 10)[0]
        if flags & 0x100:
            raise ValueError("Guarda una copia de Word sin contraseña.")
        table = ole.openstream("1Table" if flags & 512 else "0Table").read()
        off, size = struct.unpack_from("<II", w, 418)
        clx = table[off:off+size]
        while clx and clx[0] == 1:
            clx = clx[3+struct.unpack_from("<H", clx, 1)[0]:]
        if not clx or clx[0] != 2:
            raise ValueError("Guarda este Word antiguo en formato DOCX e inténtalo de nuevo.")
        n = (struct.unpack_from("<I", clx, 1)[0]-4)//12
        fin = struct.unpack_from("<I", w, 76)[0]
        if not 0 < n <= 50000 or fin > 500000:
            raise ValueError("La tabla de texto de Word es demasiado grande.")
        cp = struct.unpack_from(f"<{n+1}I", clx, 5)
        partes = []
        for i in range(n):
            if cp[i] >= fin:
                break
            count = min(fin, cp[i+1])-cp[i]
            if count < 0:
                raise ValueError("Índice de Word inválido.")
            pos = struct.unpack_from("<I", clx, 5+4*(n+1)+8*i+2)[0]
            if pos & 0x40000000:
                pos = (pos & 0x3fffffff)//2
                partes.append(w[pos:pos+count].decode("cp1252", "replace"))
            else:
                partes.append(w[pos:pos+2*count].decode("utf-16le", "replace"))
        t = re.sub(r"\x13[^\x14\x15]*[\x14\x15]", "", "".join(partes))
        lineas = [(l.strip(), 0) for l in re.split(r"[\r\n\x07\x0b\x0c]+", t) if l.strip()]
        fotos = []
        for stream in ("Data", "1Table", "0Table", "WordDocument"):
            if not ole.exists(stream):
                continue
            raw = ole.openstream(stream).read()
            start = 0
            for m in re.finditer(b"\x89PNG\r\n\x1a\n|\xff\xd8\xff", raw):
                if m.start() < start:
                    continue
                end = b"IEND\xaeB\x60\x82" if raw[m.start()] == 137 else b"\xff\xd9"
                j = raw.find(end, m.end())
                if j >= 0:
                    start = j+len(end)
                    fotos.append((raw[m.start():start], "", "DOC · revisar orden"))
                    if len(fotos) > 120:
                        raise ValueError("Demasiadas imágenes en el DOC.")
    return lineas, fotos


def _pdf(data):
    import pdfplumber
    import pypdfium2 as pdfium
    pages, fotos, estilos = [], [], set()
    with _PDF_LOCK, pdfplumber.open(BytesIO(data)) as pdf, pdfium.PdfDocument(data) as render:
        if len(pdf.pages) > 120:
            raise ValueError("Divide el informe en archivos de hasta 120 páginas.")
        for i, page in enumerate(pdf.pages):
            lines = (page.extract_text() or "").splitlines()
            for line in page.extract_text_lines():
                if (line["chars"] and len(line["text"]) < 100
                        and all("bold" in c.get("fontname", "").lower() for c in line["chars"])):
                    estilos.add(line["text"])
            for j in range(1, len(lines)):
                if lines[j].strip().lower() in ("motivo:", "alcance:") and ":" not in lines[j-1]:
                    lines[j-1], lines[j] = lines[j], lines[j-1]
            pages.append(lines)
            images = [x for x in page.images if x["width"] >= 45 and x["height"] >= 38]
            if not images:
                continue
            if len(images)+len(fotos) > 120:
                raise ValueError("Se admiten hasta 120 imágenes.")
            w, h = page.width, page.height
            scale = min(3, 2400/max(w, h))
            bmp = render[i].render(scale=scale).to_pil().convert("RGB")
            while images:
                y = min(x["top"] for x in images)
                fila = sorted([x for x in images if x["top"] <= y+35], key=lambda x:x["x0"])
                images = [x for x in images if x["top"] > y+35]
                for j, im in enumerate(fila):
                    x0, x1 = max(0, im["x0"]), min(w, im["x1"])
                    top, bottom = max(0, im["top"]), min(h, im["bottom"])
                    if bottom <= top or x1 <= x0:
                        continue
                    pic = bmp.crop(tuple(round(v*scale) for v in (x0, top, x1, bottom)))
                    out = BytesIO()
                    pic.save(out, "JPEG", quality=94)
                    left = (fila[j-1]["x1"]+x0)/2 if j else 0
                    right = (x1+fila[j+1]["x0"])/2 if j+1<len(fila) else w
                    end = min([h, bottom+66]+[x["top"] for x in images if x["top"]>bottom])
                    pie = ""
                    if end > bottom+2 and 0 <= left < right <= w:
                        sub = page.within_bbox((left, bottom-1, right, end))
                        pie = (sub.extract_text() or "").strip()
                        if not PIE.match(pie) and not re.match(r"^(foto|imagen|figura)", pie, re.I):
                            pie = ""
                    fotos.append((out.getvalue(), " ".join(pie.split()), f"Pág. {i+1}"))
            if hasattr(page, "close"):
                page.close()
    freq = Counter(l for p in pages for l in set(p[:3]+p[-2:]))
    return [(l, -1 if l in estilos else 0) for p in pages for l in p if not (freq[l] >= max(3, len(pages)*.6)
             and l in p[:3]+p[-2:])], fotos


def _estructura(lineas, pdf):
    filas, cabecera, pies = [], [], []
    sec = 0
    anexo = False
    titulo = ""
    pending = ""
    for raw, level in lineas:
        t = " ".join(re.sub(r"[\x00-\x1f]", " ", raw).split())
        if not t:
            continue
        k = normal(t).strip(" :.-")
        if re.match(r"^(elaborado por|firmas responsables|aprobado por|firma del inspector)\b", k):
            break
        if re.match(r"^(?:\d+[.) -]+)?(?:anexos?|registro fotografico|registros fotograficos|esquemas?)(?:$|:| -)", k):
            anexo = True
            continue
        if anexo:
            if PIE.match(t) and not re.match(r"^\d+\.\d", t):
                pies.append(t)
            continue
        if re.match(r"^(?:foto(?:grafia)?|imagen|figura)\s*(?:n[.°º ]*)?\d+\s*[.:-]", k):
            pies.append(t)
            continue
        if pending:
            t = pending+" "+t
            pending = ""
        if re.fullmatch(r"\d+(?:\.\d+){1,2}\.?", t):
            pending = t
            continue
        k = re.sub(r"^\d+(?:\.0)?[.)\s:-]+", "", normal(t)).strip(" .:-")
        nuevo = next((i for i, pattern in enumerate((
            r"antecedentes(?: generales| del equipo)?|generalidades",
            r"conclusiones?(?: generales)?",
            r"resultados?(?: de (?:la |las )?inspeccion(?:es)?)?|hallazgos|observaciones de terreno|desarrollo de la inspeccion",
            r"recomendaciones?(?: generales| y trabajos ejecutados)?|acciones recomendadas"
        ), 1) if re.fullmatch(pattern, k)), 0)
        if nuevo:
            sec = nuevo
            titulo = ""
            continue
        if k == "abreviaturas" or t.startswith("B = Buen estado"):
            continue
        if level == -1:
            level = 2 if sec else 0
        if not sec and not level and not re.match(r"^\d+\.\d+\s+", t):
            cabecera.append(t)
            continue
        sec = sec or 3
        if k in ("item", "estado", "observaciones", "descripcion") and sec == 3 and not titulo:
            continue
        if t in ("-", "–") or (not titulo and t in ("B", "R", "M")):
            continue
        if t in ("B", "R", "M") and sec == 3 and filas:
            t = "Estado registrado: "+t
        heading = re.match(r"^(\d+(?:\.\d+){1,2})[.)-]?\s+(.+)", t)
        if sec == 3 and titulo and not level and re.fullmatch(
                r"condicion general(?: del equipo)?|conexiones roscadas|(?:sistema de )?puesta a tierra|"
                r"(?:sistemas de apoyo|soportes estructurales|placas de asiento|apoyo fijo|apoyo deslizante).{0,44}", k):
            level = 3
        if heading or level:
            depth = heading[1].count(".") if heading else max(1, level-1)
            nombre = heading[2] if heading else t
            tema = depth >= 2 and bool(titulo)
            if not tema:
                titulo = nombre
            filas.append(dict(Orden=len(filas)+1, Sección=SECCIONES[sec-1],
                              Tipo="Tema" if tema else "Título", Título=nombre, Texto=""))
            continue
        if not titulo:
            titulo = "General"
            filas.append(dict(Orden=len(filas)+1, Sección=SECCIONES[sec-1],
                              Tipo="Título", Título=titulo, Texto=""))
        prev = filas[-1]["Texto"]
        sep = " " if pdf and prev and not prev.endswith((".",":","!","?")) else "\n"
        filas[-1]["Texto"] = prev+sep+t if prev else t
    if pending and filas:
        filas[-1]["Texto"] += "\n"+pending
    if not filas and cabecera:
        filas.append(dict(Orden=1, Sección=SECCIONES[2], Tipo="Título", Título="Texto por clasificar",
                          Texto="\n".join(cabecera)))
    return filas, cabecera, pies


def extraer(data, extension, optimizar):
    from PIL import Image
    if len(data) > 40*1024**2:
        raise ValueError("El tamaño máximo es de 40 MB.")
    lineas, imgs = {"pdf": _pdf, "docx": _docx, "doc": _doc}[extension](data)
    filas, cab, pies = _estructura(lineas, extension == "pdf")
    fotos, avisos = [], []
    total = 0
    if extension == "doc":
        avisos.append("Word antiguo puede almacenar imágenes en otro orden. Contrasta cada miniatura con su pie original.")
    if not filas or filas[0]["Título"] == "Texto por clasificar":
        avisos.append("Sin secciones reconocidas. Clasifica el texto manualmente. Para páginas escaneadas aplica OCR antes de subir el PDF.")
    if extension == "pdf":
        avisos.append("Comprueba las columnas, saltos de línea y pies. Las páginas sin capa de texto no se transcriben.")
    omitidas = 0
    for raw, pie, origen in imgs:
        try:
            with Image.open(BytesIO(raw)) as im:
                w, h = im.size
            if min(w,h) < 80:
                omitidas += 1
                continue
            f = BytesIO(raw)
            f.size = len(raw)
            f.name = "foto.jpg"
            blob = optimizar(f)
        except (ValueError, OSError, Image.DecompressionBombError):
            omitidas += 1
            continue
        total += len(blob)
        if total > 65*1024**2:
            raise ValueError("Demasiadas fotos para una sola carga. Divide el informe.")
        fotos.append(dict(datos=blob, pie=pie, origen=origen, probable=.46 <= w/h <= 2.1))
    candidatos = [f for f in fotos if f["probable"]]
    if len(candidatos) == len(pies) and extension != "pdf":
        for f, pie in zip(candidatos, pies):
            f["pie"] = pie
    for f in fotos:
        f["pie"] = re.sub(r"^(?:(?:foto(?:graf[ií]a)?|imagen|figura)\s*(?:n[.°º ]*)?)?\d{1,3}\s*[.:\-)]\s*", "", f["pie"], flags=re.I)
    if omitidas:
        avisos.append(f"Se omitieron {omitidas} imágenes pequeñas o incompatibles. Revisa el original.")
    if not fotos:
        avisos.append("No se encontraron fotos compatibles. Puedes agregarlas manualmente.")
    return filas, fotos, "\n".join(cab), pies, avisos


def construir(filas):
    secciones = {}
    for fila in sorted(filas, key=lambda f: float(f.get("Orden") or 99999)):
        nombre = str(fila.get("Título") or "").strip()
        texto = str(fila.get("Texto") or "").strip()
        if not nombre and not texto:
            continue
        if fila.get("Sección") not in SECCIONES or not nombre:
            raise ValueError("Completa la sección y el título de cada fila.")
        n = SECCIONES.index(fila["Sección"])+1
        lista = secciones.setdefault(n, [])
        punto = dict(titulo=nombre, contenido=texto)
        if fila.get("Tipo") == "Tema":
            if not lista:
                raise ValueError(f"Hay un tema sin título principal en la sección {n}.")
            lista[-1].setdefault("temas", []).append(punto)
        else:
            lista.append(punto)
    return secciones
