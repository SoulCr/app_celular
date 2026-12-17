import flet as ft

import pdf_core

AZUL = "#1F3A5F"
LETRAS = [("auto", "Automática"), ("sans", "Helvetica"), ("serif", "Times"),
          ("mono", "Courier"), ("firago", "FiraGO"), ("noto", "Noto Sans"),
          ("ubuntu", "Ubuntu")]


def letras(con_auto: bool):
    """Menú de letras: las de la app más las de la carpeta 'fuentes'."""
    propias = [(f"archivo:{n}", n) for n in pdf_core.fuentes_propias()]
    return [x for x in LETRAS if con_auto or x[0] != "auto"] + propias


def main(page: ft.Page):
    page.title = "Editor PDF"
    page.theme = ft.Theme(color_scheme_seed=AZUL)
    page.bgcolor = ft.Colors.SURFACE_CONTAINER_HIGHEST
    estado = {"doc": None, "num": 0, "historial": [], "cambios": False,
              "nombre": "Editor PDF", "zona": False}

    def avisar(mensaje):
        page.show_dialog(ft.SnackBar(ft.Text(mensaje)))

    # ---------- Pantalla ----------
    def mostrar():
        doc, num = estado["doc"], estado["num"]
        rect = doc[num].rect
        ancho = min((page.width or 400) - 30, 800)
        escala = ancho / rect.width
        imagen = ft.Image(src=pdf_core.pagina_a_png(doc, num), width=ancho,
                          height=rect.height * escala, fit=ft.BoxFit.FILL,
                          gapless_playback=True)
        if estado["zona"]:
            hoja = selector(imagen, escala)
            ayuda = "Arrastrá para marcar la zona"
        else:
            hoja = ft.GestureDetector(content=imagen,
                                      on_tap_down=lambda e: tocar(e, escala))
            ayuda = "Tocá un texto para editarlo"
        # al marcar zonas se desactiva el desplazamiento para que no compita
        cuerpo.scroll = None if estado["zona"] else ft.ScrollMode.AUTO
        modo.content = "Volver a editar texto" if estado["zona"] else "Tapar y escribir"
        cuerpo.controls = [modo, ft.Text(ayuda, size=13), hoja]
        titulo.value = ("• " if estado["cambios"] else "") + estado["nombre"]
        deshacer_btn.disabled = not estado["historial"]
        guardar_btn.disabled = False
        escanear_btn.disabled = False
        contador.value = f"Página {num + 1} de {len(doc)}"
        anterior.disabled = num == 0
        siguiente.disabled = num == len(doc) - 1
        abajo.visible = True
        page.update()

    def intentar(accion) -> bool:
        """Ejecuta la edición; si la letra no sirve, avisa y deshace el paso."""
        try:
            accion()
            return True
        except ValueError as error:
            estado["historial"].pop()
            avisar(str(error))
            return False

    # ---------- Tapar y escribir ----------
    def selector(imagen, escala):
        marco = ft.Container(visible=False, border=ft.Border.all(2, ft.Colors.RED))
        puntos = []

        def empezar(e):
            puntos[:] = [e.local_position, e.local_position]

        def arrastrar(e):
            puntos[1] = e.local_position
            a, b = puntos
            marco.left, marco.top = min(a.x, b.x), min(a.y, b.y)
            marco.width, marco.height = abs(a.x - b.x), abs(a.y - b.y)
            marco.visible = True
            marco.update()

        def soltar(e):
            if not marco.visible or marco.width < 8 or marco.height < 8:
                return
            pedir_texto((marco.left / escala, marco.top / escala,
                         (marco.left + marco.width) / escala,
                         (marco.top + marco.height) / escala))

        return ft.GestureDetector(
            content=ft.Stack([imagen, marco], width=imagen.width, height=imagen.height),
            on_pan_start=empezar, on_pan_update=arrastrar, on_pan_end=soltar)

    def pedir_texto(zona):
        campo = ft.TextField(label="Texto nuevo (vacío solo borra)", autofocus=True)
        campo_tam = ft.TextField(label="Tamaño",
                                 value=str(round((zona[3] - zona[1]) * 0.7, 1)),
                                 keyboard_type=ft.KeyboardType.NUMBER)
        letra = ft.Dropdown(label="Letra", value="sans", options=[
            ft.DropdownOption(key=c, text=n) for c, n in letras(False)])
        negrita = ft.Checkbox(label="Negrita", value=False)
        cursiva = ft.Checkbox(label="Cursiva", value=False)
        grosor = ft.Slider(min=0, max=3, divisions=3, value=0, label="{value}")

        def cancelar(e):
            page.pop_dialog()
            mostrar()

        def aplicar(e):
            try:
                tam = float(campo_tam.value.replace(",", "."))
            except ValueError:
                tam = 0
            if not 1 <= tam <= 200:
                campo_tam.error = "Escribí un número entre 1 y 200"
                page.update()
                return
            page.pop_dialog()
            doc, num = estado["doc"], estado["num"]
            estado["historial"] = estado["historial"][-19:] + [(doc.tobytes(), num)]
            if not intentar(lambda: pdf_core.tapar_y_escribir(
                    doc, num, zona, campo.value, tam, letra.value,
                    negrita.value, cursiva.value, int(grosor.value))):
                mostrar()
                return
            estado["cambios"] = True
            mostrar()

        page.show_dialog(ft.AlertDialog(
            modal=True, title=ft.Text("Tapar y escribir"),
            content=ft.Column(
                [campo, campo_tam, letra, ft.Row([negrita, cursiva]),
                 ft.Text("Grosor extra"), grosor],
                tight=True, scroll=ft.ScrollMode.AUTO),
            actions=[ft.TextButton("Cancelar", on_click=cancelar),
                     ft.FilledButton("Aplicar", on_click=aplicar)]))

    def pedir_escaneo(e):
        filtro = ft.Dropdown(label="Filtro", value="color", options=[
            ft.DropdownOption(key=c, text=n) for c, n in pdf_core.FILTROS.items()])
        todas = ft.Checkbox(label="Todas las páginas", value=False)

        def aplicar(e):
            page.pop_dialog()
            doc, num = estado["doc"], estado["num"]
            estado["historial"] = estado["historial"][-19:] + [(doc.tobytes(), num)]
            avisar("Procesando…")
            pdf_core.escanear(doc, num, filtro.value, todas.value)
            estado["cambios"] = True
            mostrar()

        page.show_dialog(ft.AlertDialog(
            title=ft.Text("Aspecto de escaneo"),
            content=ft.Column(
                [ft.Text("La página se convierte en una imagen. Después ya no se "
                         "puede editar su texto (sí podés usar Deshacer).", size=12),
                 filtro, todas], tight=True),
            actions=[ft.TextButton("Cancelar", on_click=lambda e: page.pop_dialog()),
                     ft.FilledButton("Aplicar", on_click=aplicar)]))

    def cambiar_modo(e):
        estado["zona"] = not estado["zona"]
        mostrar()

    # ---------- Edición ----------
    def tocar(e, escala):
        doc, num = estado["doc"], estado["num"]
        span = pdf_core.buscar_texto(doc, num, e.local_position.x / escala,
                                     e.local_position.y / escala)
        if not span:
            avisar("Ahí no hay texto editable")
            return
        original = pdf_core.fuente_original(doc, num, span, span["text"])
        tam = round(span["size"], 1) if original else pdf_core.detectar_tamano(span)
        _, es_negrita, es_cursiva = pdf_core.detectar_estilo(span)

        campo = ft.TextField(label="Texto", value=span["text"], autofocus=True)
        campo_tam = ft.TextField(label="Tamaño", value=str(tam),
                                 keyboard_type=ft.KeyboardType.NUMBER)
        letra = ft.Dropdown(label="Letra", value="auto", options=[
            ft.DropdownOption(key=clave, text=nombre) for clave, nombre in letras(True)])
        negrita = ft.Checkbox(label="Negrita", value=es_negrita)
        cursiva = ft.Checkbox(label="Cursiva", value=es_cursiva)
        grosor = ft.Slider(min=0, max=3, divisions=3, value=0, label="{value}")

        def aplicar(e):
            try:
                nuevo_tam = float(campo_tam.value.replace(",", "."))
            except ValueError:
                nuevo_tam = 0
            if not 1 <= nuevo_tam <= 200:
                campo_tam.error = "Escribí un número entre 1 y 200"
                page.update()
                return
            page.pop_dialog()
            familia = None if letra.value == "auto" else letra.value
            if (campo.value == span["text"] and nuevo_tam == tam and not familia
                    and negrita.value == es_negrita and cursiva.value == es_cursiva
                    and not grosor.value):
                return
            # copia del documento antes de cambiarlo (máximo 20)
            estado["historial"] = estado["historial"][-19:] + [(doc.tobytes(), num)]
            if not intentar(lambda: pdf_core.reemplazar_texto(
                    doc, num, span, campo.value, nuevo_tam, familia,
                    negrita.value, cursiva.value, int(grosor.value))):
                return
            estado["cambios"] = True
            mostrar()

        page.show_dialog(ft.AlertDialog(
            title=ft.Text("Editar texto"),
            content=ft.Column(
                [ft.Text(f"Letra original: {span['font']}", size=12), campo,
                 campo_tam, letra, ft.Row([negrita, cursiva]),
                 ft.Text("Grosor extra"), grosor],
                tight=True, scroll=ft.ScrollMode.AUTO),
            actions=[ft.TextButton("Cancelar", on_click=lambda e: page.pop_dialog()),
                     ft.FilledButton("Aplicar", on_click=aplicar)]))

    def deshacer(e):
        if estado["historial"]:
            datos, estado["num"] = estado["historial"].pop()
            estado["doc"] = pdf_core.abrir(datos)
            estado["cambios"] = True
            mostrar()

    # ---------- Archivos ----------
    async def guardar_pdf(e):
        datos = estado["doc"].tobytes(garbage=3, deflate=True)
        try:
            ruta = await ft.FilePicker().save_file(
                file_name="editado_" + estado["nombre"],
                file_type=ft.FilePickerFileType.CUSTOM,
                allowed_extensions=["pdf"], src_bytes=datos)
            if ruta and not page.web and page.platform.is_desktop():
                with open(ruta, "wb") as archivo:
                    archivo.write(datos)
        except Exception as error:
            avisar(f"No se pudo guardar: {error}")
            return
        if ruta:
            estado["cambios"] = False
            mostrar()
            avisar("Copia guardada")

    async def elegir(es_foto):
        if es_foto:
            archivos = await ft.FilePicker().pick_files(
                file_type=ft.FilePickerFileType.IMAGE, with_data=True)
        else:
            archivos = await ft.FilePicker().pick_files(
                file_type=ft.FilePickerFileType.CUSTOM,
                allowed_extensions=["pdf"], with_data=True)
        if not archivos:
            return
        try:
            convertir = pdf_core.foto_a_pdf if es_foto else pdf_core.abrir
            doc = convertir(archivos[0].bytes)
        except Exception as error:
            avisar(f"No se pudo abrir: {error}")
            return
        nombre = archivos[0].name
        if es_foto:
            nombre = nombre.rsplit(".", 1)[0] + ".pdf"
        estado.update(doc=doc, num=0, historial=[], cambios=es_foto,
                      nombre=nombre, zona=es_foto)
        mostrar()

    async def abrir_pdf(e):
        await confirmar_y_elegir(False)

    async def abrir_foto(e):
        await confirmar_y_elegir(True)

    async def confirmar_y_elegir(es_foto):
        if not estado["cambios"]:
            await elegir(es_foto)
            return

        async def descartar(e):
            page.pop_dialog()
            await elegir(es_foto)

        page.show_dialog(ft.AlertDialog(
            title=ft.Text("Hay cambios sin guardar"),
            content=ft.Text("Si abrís otro archivo, se pierden."),
            actions=[ft.TextButton("Cancelar", on_click=lambda e: page.pop_dialog()),
                     ft.TextButton("Descartar y abrir", on_click=descartar)]))

    def mover(paso):
        estado["num"] += paso
        mostrar()

    # ---------- Controles ----------
    titulo = ft.Text(estado["nombre"], max_lines=1, overflow=ft.TextOverflow.ELLIPSIS)
    deshacer_btn = ft.IconButton(ft.Icons.UNDO, tooltip="Deshacer", disabled=True,
                                 icon_color=ft.Colors.WHITE, on_click=deshacer)
    guardar_btn = ft.IconButton(ft.Icons.SAVE, tooltip="Guardar copia", disabled=True,
                                icon_color=ft.Colors.WHITE, on_click=guardar_pdf)
    escanear_btn = ft.IconButton(ft.Icons.DOCUMENT_SCANNER, tooltip="Aspecto de escaneo",
                                 disabled=True, icon_color=ft.Colors.WHITE,
                                 on_click=pedir_escaneo)
    page.appbar = ft.AppBar(
        title=titulo, bgcolor=AZUL, color=ft.Colors.WHITE,
        actions=[ft.IconButton(ft.Icons.ADD_PHOTO_ALTERNATE, tooltip="Foto a PDF",
                               icon_color=ft.Colors.WHITE, on_click=abrir_foto),
                 ft.IconButton(ft.Icons.FOLDER_OPEN, tooltip="Abrir PDF",
                               icon_color=ft.Colors.WHITE, on_click=abrir_pdf),
                 escanear_btn, deshacer_btn, guardar_btn])

    anterior = ft.IconButton(ft.Icons.CHEVRON_LEFT, on_click=lambda e: mover(-1))
    siguiente = ft.IconButton(ft.Icons.CHEVRON_RIGHT, on_click=lambda e: mover(1))
    contador = ft.Text()
    abajo = ft.Row([anterior, contador, siguiente], visible=False,
                   alignment=ft.MainAxisAlignment.CENTER)

    modo = ft.OutlinedButton("Tapar y escribir", icon=ft.Icons.CROP,
                             on_click=cambiar_modo)
    modo.content = "Tapar y escribir"

    cuerpo = ft.Column(
        expand=True, scroll=ft.ScrollMode.AUTO,
        horizontal_alignment=ft.CrossAxisAlignment.CENTER,
        controls=[
            ft.Container(height=80),
            ft.Icon(ft.Icons.PICTURE_AS_PDF, size=80, color=AZUL),
            ft.Text("Editá el texto de tus PDF", size=20, weight=ft.FontWeight.BOLD),
            ft.FilledButton("Abrir PDF", icon=ft.Icons.FOLDER_OPEN, height=52,
                            width=220, on_click=abrir_pdf),
            ft.OutlinedButton("Foto a PDF", icon=ft.Icons.ADD_PHOTO_ALTERNATE,
                              height=52, width=220, on_click=abrir_foto),
        ])

    page.add(ft.SafeArea(expand=True, content=ft.Column(
        [cuerpo, abajo], expand=True,
        horizontal_alignment=ft.CrossAxisAlignment.STRETCH)))


ft.run(main)