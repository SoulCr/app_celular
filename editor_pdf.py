"""Editor de PDF - versión 1.  Instalar: pip install pymupdf"""
import tkinter as tk
from tkinter import filedialog, messagebox, simpledialog

import pymupdf

ZOOM = 1.5


def reemplazar_texto(page, span, nuevo):
    """Borra un fragmento de texto y escribe otro en el mismo lugar."""
    r = pymupdf.Rect(span["bbox"])
    margen = r.height * 0.15  # evita borrar los renglones vecinos
    page.add_redact_annot(r + (0, margen, 0, -margen), fill=False)
    page.apply_redactions(images=pymupdf.PDF_REDACT_IMAGE_NONE,
                          graphics=pymupdf.PDF_REDACT_LINE_ART_NONE)
    c = span["color"]
    color = ((c >> 16 & 255) / 255, (c >> 8 & 255) / 255, (c & 255) / 255)
    page.insert_text(span["origin"], nuevo, fontsize=span["size"],
                     fontname="helv", color=color, rotate=page.rotation)


def buscar_span(page, punto):
    for bloque in page.get_text("dict")["blocks"]:
        for linea in bloque.get("lines", []):
            for span in linea["spans"]:
                if pymupdf.Rect(span["bbox"]).contains(punto):
                    return span


class Editor:
    def __init__(self, root):
        self.root, self.doc, self.num, self.cambios = root, None, 0, False
        barra = tk.Frame(root)
        barra.pack(fill="x")
        for texto, accion in [("Abrir", self.abrir), ("Guardar como", self.guardar),
                              ("◀", lambda: self.mover(-1)), ("▶", lambda: self.mover(1)),
                              ("Rotar", self.rotar), ("Borrar página", self.borrar),
                              ("Unir PDF", self.unir)]:
            tk.Button(barra, text=texto, command=accion).pack(side="left", padx=2, pady=4)
        self.modo = tk.StringVar(value="editar")
        for texto, valor in [("Editar texto", "editar"), ("Agregar texto", "agregar")]:
            tk.Radiobutton(barra, text=texto, variable=self.modo, value=valor).pack(side="left")

        marco = tk.Frame(root)
        marco.pack(fill="both", expand=True)
        self.lienzo = tk.Canvas(marco, bg="gray")
        sy = tk.Scrollbar(marco, orient="vertical", command=self.lienzo.yview)
        sx = tk.Scrollbar(root, orient="horizontal", command=self.lienzo.xview)
        self.lienzo.configure(yscrollcommand=sy.set, xscrollcommand=sx.set)
        sy.pack(side="right", fill="y")
        self.lienzo.pack(side="left", fill="both", expand=True)
        sx.pack(fill="x")
        self.lienzo.bind("<Button-1>", self.clic)
        root.protocol("WM_DELETE_WINDOW", self.salir)

    def confirmar_descarte(self):
        return not self.cambios or messagebox.askyesno(
            "Cambios sin guardar", "¿Descartar los cambios?")

    def abrir(self):
        ruta = filedialog.askopenfilename(filetypes=[("PDF", "*.pdf")])
        if not ruta or not self.confirmar_descarte():
            return
        doc = pymupdf.open(ruta)
        if doc.needs_pass:
            messagebox.showwarning("PDF protegido", "Este PDF tiene contraseña.")
            return
        self.doc, self.ruta, self.num, self.cambios = doc, ruta, 0, False
        self.mostrar()

    def mostrar(self):
        pix = self.doc[self.num].get_pixmap(matrix=pymupdf.Matrix(ZOOM, ZOOM), alpha=False)
        self.imagen = tk.PhotoImage(data=pix.tobytes("ppm"))
        self.lienzo.delete("all")
        self.lienzo.create_image(0, 0, image=self.imagen, anchor="nw")
        self.lienzo.configure(scrollregion=(0, 0, pix.width, pix.height))
        self.root.title(f"Editor PDF - página {self.num + 1} de {len(self.doc)}")

    def modificado(self):
        self.cambios = True
        self.mostrar()

    def mover(self, paso):
        if self.doc:
            self.num = max(0, min(len(self.doc) - 1, self.num + paso))
            self.mostrar()

    def clic(self, e):
        if not self.doc:
            return
        page = self.doc[self.num]
        punto = pymupdf.Point(self.lienzo.canvasx(e.x), self.lienzo.canvasy(e.y)) / ZOOM
        punto = punto * page.derotation_matrix
        if self.modo.get() == "agregar":
            texto = simpledialog.askstring("Agregar", "Texto:")
            if texto:
                page.insert_text(punto, texto, fontsize=12, rotate=page.rotation)
                self.modificado()
            return
        span = buscar_span(page, punto)
        if not span:
            return
        nuevo = simpledialog.askstring("Editar", "Texto:", initialvalue=span["text"])
        if nuevo is not None and nuevo != span["text"]:
            reemplazar_texto(page, span, nuevo)
            self.modificado()

    def rotar(self):
        if self.doc:
            page = self.doc[self.num]
            page.set_rotation((page.rotation + 90) % 360)
            self.modificado()

    def borrar(self):
        if self.doc and len(self.doc) > 1 and messagebox.askyesno("Borrar", "¿Borrar esta página?"):
            self.doc.delete_page(self.num)
            self.num = min(self.num, len(self.doc) - 1)
            self.modificado()

    def unir(self):
        if not self.doc:
            return
        ruta = filedialog.askopenfilename(filetypes=[("PDF", "*.pdf")])
        if ruta:
            with pymupdf.open(ruta) as otro:
                self.doc.insert_pdf(otro)
            self.modificado()

    def guardar(self):
        if not self.doc:
            return
        ruta = filedialog.asksaveasfilename(defaultextension=".pdf", filetypes=[("PDF", "*.pdf")])
        if not ruta:
            return
        try:
            self.doc.save(ruta, garbage=3, deflate=True)
            self.cambios = False
        except Exception as error:
            messagebox.showerror("No se pudo guardar",
                                 f"Elegí un nombre distinto al original.\n\n{error}")

    def salir(self):
        if self.confirmar_descarte():
            self.root.destroy()


if __name__ == "__main__":
    ventana = tk.Tk()
    ventana.geometry("1000x700")
    Editor(ventana)
    ventana.mainloop()