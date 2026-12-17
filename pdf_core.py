"""Lógica del PDF, separada de la interfaz."""
import re
from pathlib import Path

import pymupdf


def abrir(datos: bytes):
    doc = pymupdf.open(stream=datos, filetype="pdf")
    if doc.needs_pass:
        raise ValueError("El PDF tiene contraseña")
    return doc


def pagina_a_png(doc, num: int, zoom: float = 2) -> bytes:
    pix = doc[num].get_pixmap(matrix=pymupdf.Matrix(zoom, zoom), alpha=False)
    return pix.tobytes("png")


def buscar_texto(doc, num: int, x: float, y: float):
    """Devuelve el fragmento de texto en (x, y), medidos sobre la página visible."""
    page = doc[num]
    punto = pymupdf.Point(x, y) * page.derotation_matrix
    for bloque in page.get_text("dict")["blocks"]:
        for linea in bloque.get("lines", []):
            for span in linea["spans"]:
                if pymupdf.Rect(span["bbox"]).contains(punto):
                    return span


# Fuentes estándar: (normal, negrita, cursiva, negrita cursiva)
FUENTES = {
    "sans": ("helv", "hebo", "heit", "hebi"),
    "serif": ("tiro", "tibo", "tiit", "tibi"),
    "mono": ("cour", "cobo", "coit", "cobi"),
}


# Fuentes extra del paquete pymupdf-fonts, en el mismo orden
FUENTES.update({
    "firago": ("figo", "figbo", "figit", "figbi"),
    "noto": ("notos", "notosbo", "notosit", "notosbi"),
    "ubuntu": ("ubuntu", "ubuntubo", "ubuntuit", "ubuntubi"),
})


def detectar_estilo(span):
    """Devuelve (familia parecida, es negrita, es cursiva)."""
    nombre = span["font"].lower()
    marcas = span["flags"]
    if marcas & 8 or "courier" in nombre or "consol" in nombre:
        familia = "mono"
    elif any(n in nombre for n in ("arial", "helvetica", "calibri", "verdana", "sans")):
        familia = "sans"
    elif marcas & 4 or any(n in nombre for n in ("times", "georgia", "cambria", "garamond")):
        familia = "serif"
    else:
        familia = "sans"
    negrita = bool(marcas & 16) or "bold" in nombre
    cursiva = bool(marcas & 2) or "italic" in nombre or "oblique" in nombre
    return familia, negrita, cursiva


def elegir_fuente(span, familia=None, negrita=None, cursiva=None) -> str:
    """Sin indicaciones, elige la fuente estándar más parecida a la original."""
    auto = detectar_estilo(span)
    negrita = auto[1] if negrita is None else negrita
    cursiva = auto[2] if cursiva is None else cursiva
    return FUENTES[familia or auto[0]][negrita + 2 * cursiva]


def _simple(nombre: str) -> str:
    """Normaliza el nombre: 'Liberation Serif Regular' -> 'liberationserif'."""
    for sobra in (" ", "-", ",", "regular"):
        nombre = nombre.lower().replace(sobra, "")
    return nombre


def fuente_original(doc, num: int, span, texto: str):
    """Devuelve la fuente del PDF si está incluida y tiene todas las letras."""
    for datos in doc[num].get_fonts(full=True):
        xref, nombre = datos[0], datos[3].split("+")[-1]
        if _simple(nombre) != _simple(span["font"].split("+")[-1]):
            continue
        buffer = doc.extract_font(xref)[3]
        if not buffer:
            continue
        try:
            fuente = pymupdf.Font(fontbuffer=buffer)
        except Exception:
            continue
        if all(fuente.has_glyph(ord(letra)) for letra in texto):
            return buffer


def detectar_tamano(span, ruta=None) -> float:
    """Tamaño original, ajustado a lo ancha que es la fuente de reemplazo."""
    texto, tam = span["text"], span["size"]
    if len(texto.strip()) < 4:
        return round(tam, 1)
    r = pymupdf.Rect(span["bbox"])
    if ruta:
        largo = pymupdf.Font(fontfile=str(ruta)).text_length(texto, fontsize=tam)
    else:
        largo = pymupdf.get_text_length(texto, fontname=elegir_fuente(span), fontsize=tam)
    factor = max(r.width, r.height) / largo if largo else 1
    return round(tam * min(max(factor, 0.85), 1.15), 1)


CARPETA_FUENTES = Path(__file__).parent / "fuentes"


_ESTILOS = {"regular": (False, False), "book": (False, False),
            "bold": (True, False), "italic": (False, True), "oblique": (False, True),
            "bolditalic": (True, True), "boldoblique": (True, True)}


def fuentes_propias() -> dict:
    """Letras de la carpeta 'fuentes', agrupadas por familia.

    Devuelve {familia: {(negrita, cursiva): ruta}}. Los archivos se nombran
    'Familia_Nombre-Estilo.ttf' (por ejemplo Roboto-BoldItalic.ttf). Si el
    estilo no es Regular/Bold/Italic/BoldItalic, cuenta como una familia aparte.
    """
    familias = {}
    if not CARPETA_FUENTES.is_dir():
        return familias
    for a in sorted(CARPETA_FUENTES.iterdir()):
        if a.suffix.lower() not in (".ttf", ".otf", ".ttc"):
            continue
        nombre, _, sufijo = a.stem.rpartition("-")
        estilo = _ESTILOS.get(sufijo.lower())
        if nombre and estilo:
            familia = nombre.replace("_", " ")
        else:
            familia, estilo = a.stem.replace("_", " ").replace("-", " "), (False, False)
        familias.setdefault(familia, {}).setdefault(estilo, a)
    return familias


# Letras comunes que no se pueden incluir en la app -> equivalente libre
# (Liberation, Carlito y Caladea tienen las mismas medidas que Arial, Times New
# Roman, Courier New, Calibri y Cambria, así que el texto ocupa el mismo lugar).
EQUIVALENTES = [
    ("arialnarrow", "Liberation Sans"), ("arial", "Liberation Sans"),
    ("helvetica", "Liberation Sans"), ("calibri", "Carlito"), ("cambria", "Caladea"),
    ("timesnewroman", "Liberation Serif"), ("times", "Liberation Serif"),
    ("couriernew", "Liberation Mono"), ("courier", "Liberation Mono"),
    ("consolas", "DejaVu Sans Mono"), ("lucidaconsole", "DejaVu Sans Mono"),
    ("verdana", "DejaVu Sans"), ("tahoma", "DejaVu Sans"),
    ("segoeui", "Open Sans"), ("trebuchet", "Open Sans"),
    ("georgia", "PT Serif"), ("garamond", "EB Garamond"),
    ("palatino", "Gentium Basic"), ("bookantiqua", "Gentium Basic"),
    ("centurygothic", "Montserrat"), ("futura", "Montserrat"),
    ("avenir", "Lato"), ("gillsans", "Lato"),
]


def familia_equivalente(span):
    """Familia de la carpeta 'fuentes' que mejor reemplaza la letra del texto."""
    propias = fuentes_propias()
    nombre = _simple(span["font"].split("+")[-1])
    # 1) la misma familia, si está (se prueba primero el nombre más largo)
    for familia in sorted(propias, key=lambda f: -len(_simple(f))):
        if _simple(familia) in nombre:
            return familia
    # 2) una equivalente conocida
    for clave, familia in EQUIVALENTES:
        if clave in nombre and familia in propias:
            return familia
    return None


def plan_automatico(doc, num: int, span):
    """Qué hará 'Automática': (descripción, tamaño) para mostrarlo antes de editar."""
    _, negrita, cursiva = detectar_estilo(span)
    if fuente_original(doc, num, span, span["text"]):
        return "la letra original del PDF", round(span["size"], 1)
    familia = familia_equivalente(span)
    if familia:
        ruta = elegir_variante(familia, negrita, cursiva)
        return f"{familia} (equivalente)", detectar_tamano(span, ruta)
    return "una estándar parecida", detectar_tamano(span)


def elegir_variante(familia: str, negrita=False, cursiva=False):
    """Archivo de esa familia que mejor coincide con el estilo pedido."""
    estilos = fuentes_propias().get(familia)
    if not estilos:
        return None
    for clave in ((bool(negrita), bool(cursiva)), (bool(negrita), False),
                  (False, bool(cursiva)), (False, False)):
        if clave in estilos:
            return estilos[clave]
    return next(iter(estilos.values()))


def comprobar_fuente(familia, texto: str, negrita=False, cursiva=False):
    """Falla con un mensaje claro si la letra elegida no sirve para este texto."""
    if not (familia and familia.startswith("archivo:")):
        return
    ruta = elegir_variante(familia[8:], negrita, cursiva)
    if not ruta:
        raise ValueError("No se encontró esa letra en la carpeta 'fuentes'.")
    try:
        fuente = pymupdf.Font(fontfile=str(ruta))
    except Exception:
        raise ValueError("No se pudo leer ese archivo de letra.")
    faltan = sorted({c for c in texto if not c.isspace() and not fuente.has_glyph(ord(c))})
    if faltan:
        raise ValueError("Esa letra no tiene estos caracteres: " + " ".join(faltan))


def _insertar_propia(page, familia: str, negrita=False, cursiva=False) -> str:
    ruta = elegir_variante(familia[8:], negrita, cursiva)
    nombre = "p" + re.sub(r"\W", "", ruta.stem)
    page.insert_font(fontname=nombre, fontfile=str(ruta))
    return nombre


def reemplazar_texto(doc, num: int, span, nuevo: str, tam: float = None,
                     familia: str = None, negrita: bool = None, cursiva: bool = None,
                     grosor: int = 0):
    page = doc[num]
    auto = detectar_estilo(span)
    negrita = auto[1] if negrita is None else negrita
    cursiva = auto[2] if cursiva is None else cursiva
    sin_cambios = not familia and (negrita, cursiva) == (auto[1], auto[2])
    # la original solo sirve si no se pidió otra letra o estilo (se lee antes de borrar)
    original = fuente_original(doc, num, span, nuevo) if sin_cambios else None
    if not familia and not original:  # Automática: probar con la equivalente
        equivalente = familia_equivalente(span)
        if equivalente:
            try:
                comprobar_fuente("archivo:" + equivalente, nuevo, negrita, cursiva)
                familia = "archivo:" + equivalente
            except ValueError:
                pass  # le falta algún carácter: se usa una estándar
    comprobar_fuente(familia, nuevo, negrita, cursiva)  # antes de modificar nada
    ruta = elegir_variante(familia[8:], negrita, cursiva) if (
        familia and familia.startswith("archivo:")) else None
    tam = tam or (span["size"] if original else detectar_tamano(span, ruta))
    r = pymupdf.Rect(span["bbox"])
    margen = r.height * 0.15  # evita borrar los renglones vecinos
    page.add_redact_annot(r + (0, margen, 0, -margen), fill=False)
    page.apply_redactions(images=pymupdf.PDF_REDACT_IMAGE_NONE,
                          graphics=pymupdf.PDF_REDACT_LINE_ART_NONE)
    c = span["color"]
    color = ((c >> 16 & 255) / 255, (c >> 8 & 255) / 255, (c & 255) / 255)
    if original:
        fuente = f"orig{len(original)}"
        page.insert_font(fontname=fuente, fontbuffer=original)
    elif familia and familia.startswith("archivo:"):
        fuente = _insertar_propia(page, familia, negrita, cursiva)
    else:
        fuente = elegir_fuente(span, familia, negrita, cursiva)
        if familia in ("firago", "noto", "ubuntu"):
            codigo, fuente = fuente, "x" + fuente
            page.insert_font(fontname=fuente,
                             fontbuffer=pymupdf.Font(codigo).buffer)
        elif fuente not in sum(FUENTES.values(), ()):
            raise ValueError("Fuente desconocida")
    page.insert_text(span["origin"], nuevo, fontsize=tam, fontname=fuente,
                     color=color, fill=color, rotate=page.rotation,
                     # grosor extra: además de rellenar, dibuja el contorno
                     render_mode=2 if grosor else 0, border_width=grosor * 0.015)

def foto_a_pdf(datos: bytes):
    """Convierte una foto en un PDF de una página, con ancho A4."""
    with pymupdf.open(stream=datos) as imagen:
        origen = pymupdf.open("pdf", imagen.convert_to_pdf())
    r = origen[0].rect
    doc = pymupdf.open()
    page = doc.new_page(width=595, height=595 * r.height / r.width)
    page.show_pdf_page(page.rect, origen, 0)
    return abrir(doc.tobytes(deflate=True))


def colores_de_zona(doc, num: int, zona):
    """Estima (color de fondo, color de la letra) de una zona (x0, y0, x1, y1)."""
    pix = doc[num].get_pixmap(clip=pymupdf.Rect(zona), alpha=False)
    puntos = [pix.pixel(x, y) for y in range(pix.height) for x in range(pix.width)]
    puntos.sort(key=sum)

    def color(p):
        return tuple(v / 255 for v in p)

    # el fondo suele ser lo más claro y la letra lo más oscuro
    return color(puntos[int(len(puntos) * 0.75)]), color(puntos[int(len(puntos) * 0.03)])


def tapar_y_escribir(doc, num: int, zona, texto: str, tam: float, familia="sans",
                     negrita=False, cursiva=False, grosor=0):
    page = doc[num]
    comprobar_fuente(familia, texto, negrita, cursiva)  # antes de modificar nada
    fondo, tinta = colores_de_zona(doc, num, zona)
    visible = pymupdf.Rect(zona)
    page.add_redact_annot(visible * page.derotation_matrix, fill=fondo)
    page.apply_redactions(images=pymupdf.PDF_REDACT_IMAGE_PIXELS)  # borra de verdad
    if not texto:
        return
    if familia.startswith("archivo:"):
        fuente = _insertar_propia(page, familia, negrita, cursiva)
    else:
        fuente = codigo = FUENTES[familia][negrita + 2 * cursiva]
        if familia in ("firago", "noto", "ubuntu"):
            fuente = "x" + codigo
            page.insert_font(fontname=fuente, fontbuffer=pymupdf.Font(codigo).buffer)
    base = pymupdf.Point(visible.x0, visible.y1 - visible.height * 0.22)
    page.insert_text(base * page.derotation_matrix, texto, fontsize=tam,
                     fontname=fuente, color=tinta, fill=tinta, rotate=page.rotation,
                     render_mode=2 if grosor else 0, border_width=grosor * 0.015)


FILTROS = {"color": "Color mejorado", "gris": "Escala de grises", "bn": "Blanco y negro"}


def _tabla(negro: int, blanco: int, umbral: bool = False) -> bytes:
    """Tabla de 256 valores: lleva 'negro' a 0 y 'blanco' a 255."""
    salida = bytearray(256)
    for v in range(256):
        x = (v - negro) / max(blanco - negro, 1)
        x = min(max(x, 0), 1)
        salida[v] = (255 if x > 0.62 else 0) if umbral else round(x * 255)
    return bytes(salida)


def _escanear_pagina(doc, num: int, filtro: str, dpi: int):
    from collections import Counter

    page = doc[num]
    ancho, alto = page.rect.width, page.rect.height
    pix = page.get_pixmap(dpi=dpi, alpha=False)
    gris = pymupdf.Pixmap(pymupdf.csGRAY, pix)
    cuenta, total = Counter(gris.samples), gris.width * gris.height

    def percentil(p):
        acumulado = 0
        for valor in range(256):
            acumulado += cuenta.get(valor, 0)
            if acumulado >= total * p:
                return valor
        return 255

    # el papel es el tono que más abunda; la tinta, lo más oscuro
    blanco = int(max(cuenta, key=cuenta.get) * 0.93)
    negro = min(percentil(0.005), blanco - 40)
    base = pix if filtro == "color" else gris
    datos = base.samples.translate(_tabla(negro, blanco, umbral=filtro == "bn"))
    nuevo = pymupdf.Pixmap(base.colorspace, base.width, base.height, datos, False)
    imagen = nuevo.tobytes("png" if filtro == "bn" else "jpg")

    doc.new_page(num, width=ancho, height=alto)  # queda antes de la original
    doc[num].insert_image(doc[num].rect, stream=imagen)
    doc.delete_page(num + 1)


def escanear(doc, num: int, filtro: str, todas: bool = False, dpi: int = 200):
    """Convierte la página (o todas) en una imagen con aspecto de escaneo."""
    for n in (range(len(doc)) if todas else [num]):
        _escanear_pagina(doc, n, filtro, dpi)