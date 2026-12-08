import flet as ft

import pdf_core


def main(page: ft.Page):
    page.title = "Editor PDF"
    estado = {"doc": None, "num": 0}
    contador = ft.Text("Abrí un PDF para empezar")
    visor = ft.Column(expand=True, scroll=ft.ScrollMode.AUTO,
                      horizontal_alignment=ft.CrossAxisAlignment.CENTER)

    def mostrar():
        doc, num = estado["doc"], estado["num"]
        visor.controls = [ft.Image(src=pdf_core.pagina_a_png(doc, num), width=page.width,
                                   fit=ft.BoxFit.CONTAIN)]
        contador.value = f"Página {num + 1} de {len(doc)}"
        anterior.disabled = num == 0
        siguiente.disabled = num == len(doc) - 1
        page.update()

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
        mostrar()

    def mover(paso):
        estado["num"] += paso
        mostrar()

    anterior = ft.IconButton(ft.Icons.CHEVRON_LEFT, disabled=True, on_click=lambda e: mover(-1))
    siguiente = ft.IconButton(ft.Icons.CHEVRON_RIGHT, disabled=True, on_click=lambda e: mover(1))

    page.add(
        ft.SafeArea(
            expand=True,
            content=ft.Column(
                expand=True,
                horizontal_alignment=ft.CrossAxisAlignment.STRETCH,
                controls=[
                    ft.Button("Abrir PDF", icon=ft.Icons.FOLDER_OPEN, on_click=abrir_pdf),
                    visor,
                    ft.Row([anterior, contador, siguiente],
                           alignment=ft.MainAxisAlignment.CENTER),
                ],
            ),
        )
    )


ft.run(main)