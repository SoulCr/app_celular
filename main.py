import flet as ft

import pdf_core


def main(page: ft.Page):
    page.title = "Editor PDF"
    estado = {"doc": None, "num": 0, "historial": []}
    contador = ft.Text("Abrí un PDF para empezar")
    visor = ft.Column(expand=True, scroll=ft.ScrollMode.AUTO,
                      horizontal_alignment=ft.CrossAxisAlignment.CENTER)

    def mostrar():
        doc, num = estado["doc"], estado["num"]
        rect = doc[num].rect
        ancho = min((page.width or 400) - 30, 800)
        escala = ancho / rect.width
        imagen = ft.Image(src=pdf_core.pagina_a_png(doc, num), width=ancho,
                          height=rect.height * escala, fit=ft.BoxFit.FILL)
        visor.controls = [ft.GestureDetector(
            content=imagen, on_tap_down=lambda e: tocar(e, escala))]
        deshacer_btn.disabled = not estado["historial"]
        contador.value = f"Página {num + 1} de {len(doc)}"
        anterior.disabled = num == 0
        siguiente.disabled = num == len(doc) - 1
        page.update()

    def tocar(e, escala):
        doc, num = estado["doc"], estado["num"]
        span = pdf_core.buscar_texto(doc, num, e.local_position.x / escala,
                                     e.local_position.y / escala)
        if not span:
            return
        campo = ft.TextField(value=span["text"], autofocus=True)

        def aplicar(e):
            page.pop_dialog()
            if campo.value != span["text"]:
                # copia del documento antes de cambiarlo (máximo 20)
                estado["historial"] = estado["historial"][-19:] + [(doc.tobytes(), num)]
                pdf_core.reemplazar_texto(doc, num, span, campo.value)
                mostrar()

        page.show_dialog(ft.AlertDialog(
            title=ft.Text("Editar texto"), content=campo,
            actions=[ft.TextButton("Cancelar", on_click=lambda e: page.pop_dialog()),
                     ft.TextButton("Aplicar", on_click=aplicar)]))

    def deshacer(e):
        if estado["historial"]:
            datos, estado["num"] = estado["historial"].pop()
            estado["doc"] = pdf_core.abrir(datos)
            mostrar()

    async def guardar_pdf(e):
        if not estado["doc"]:
            return
        datos = estado["doc"].tobytes(garbage=3, deflate=True)
        ruta = await ft.FilePicker().save_file(
            file_name="editado.pdf", file_type=ft.FilePickerFileType.CUSTOM,
            allowed_extensions=["pdf"], src_bytes=datos)
        if ruta and not page.web and page.platform.is_desktop():
            with open(ruta, "wb") as archivo:
                archivo.write(datos)

    async def abrir_pdf(e):
        archivos = await ft.FilePicker().pick_files(
            file_type=ft.FilePickerFileType.CUSTOM,
            allowed_extensions=["pdf"], with_data=True)
        if not archivos:
            return
        try:
            estado["doc"] = pdf_core.abrir(archivos[0].bytes)
        except Exception as error:
            page.show_dialog(ft.SnackBar(ft.Text(f"No se pudo abrir: {error}")))
            return
        estado["num"] = 0
        estado["historial"] = []
        mostrar()

    def mover(paso):
        estado["num"] += paso
        mostrar()

    anterior = ft.IconButton(ft.Icons.CHEVRON_LEFT, disabled=True, on_click=lambda e: mover(-1))
    siguiente = ft.IconButton(ft.Icons.CHEVRON_RIGHT, disabled=True, on_click=lambda e: mover(1))

    deshacer_btn = ft.Button("Deshacer", icon=ft.Icons.UNDO, disabled=True,
                             on_click=deshacer)

    page.add(
        ft.SafeArea(
            expand=True,
            content=ft.Column(
                expand=True,
                horizontal_alignment=ft.CrossAxisAlignment.STRETCH,
                controls=[
                    ft.Button("Abrir PDF", icon=ft.Icons.FOLDER_OPEN, on_click=abrir_pdf),
                    ft.Button("Guardar copia", icon=ft.Icons.SAVE, on_click=guardar_pdf),
                    deshacer_btn,
                    visor,
                    ft.Row([anterior, contador, siguiente],
                           alignment=ft.MainAxisAlignment.CENTER),
                ],
            ),
        )
    )


ft.run(main)