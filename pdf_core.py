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