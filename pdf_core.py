"""Lógica del PDF, separada de la interfaz."""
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


def reemplazar_texto(doc, num: int, span, nuevo: str):
    page = doc[num]
    r = pymupdf.Rect(span["bbox"])
    margen = r.height * 0.15  # evita borrar los renglones vecinos
    page.add_redact_annot(r + (0, margen, 0, -margen), fill=False)
    page.apply_redactions(images=pymupdf.PDF_REDACT_IMAGE_NONE,
                          graphics=pymupdf.PDF_REDACT_LINE_ART_NONE)
    c = span["color"]
    color = ((c >> 16 & 255) / 255, (c >> 8 & 255) / 255, (c & 255) / 255)
    page.insert_text(span["origin"], nuevo, fontsize=span["size"],
                     fontname="helv", color=color, rotate=page.rotation)