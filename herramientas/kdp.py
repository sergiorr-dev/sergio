#!/usr/bin/env python3
"""Fábrica de libros para colorear para Amazon KDP.

  kdp.py hoy                      qué toca hacer ahora
  kdp.py descargar LIBRO          baja las imágenes listadas en LIBRO/urls.json
  kdp.py montar LIBRO             crea interior.pdf, cubierta.pdf, vista-previa.png y ficha.md
  kdp.py validar LIBRO            comprueba el libro contra las normas de KDP
  kdp.py casa LIBRO               crea para-imprimir-A4.pdf para la impresora de casa
  kdp.py bolso LIBRO              crea el librito A6 de bolso (4 páginas por A4)
  kdp.py enviado LIBRO [FECHA]    anota que lo has enviado a KDP (AAAA-MM-DD, hoy por defecto)

LIBRO es una carpeta de libros/ con un libro.json. Formato: 8,5 x 11 pulgadas,
tinta negra, papel blanco, interior sin sangrado, dibujos a una cara.
"""
import csv
import json
import sys
import urllib.request
from io import BytesIO
from concurrent.futures import ProcessPoolExecutor
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

from PIL import Image, ImageFilter, ImageOps
from reportlab.lib.utils import ImageReader, simpleSplit
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfgen import canvas

RAIZ = Path(__file__).resolve().parent.parent
LIBROS = RAIZ / "libros"
REGISTRO = LIBROS / "registro.csv"

# --- Normas de KDP (revisadas el 24-12-2026; fuentes en GUIA.md) ---
IN = 72
ANCHO, ALTO = 8.5, 11.0
SANGRADO = 0.125
LOMO_POR_PAGINA = 0.002252      # papel blanco
PAG_MIN, PAG_MAX = 24, 590
PAG_TEXTO_LOMO = 80             # KDP: solo con más de 79 páginas
PAG_TARIFA_PLANA = 108          # hasta aquí imprimir cuesta lo mismo
LIMITE_SEMANAL = 2              # títulos nuevos por formato; la semana empieza el domingo UTC
IMPRESION_USD = 2.84            # tapa blanda, tinta negra, formato grande, 24-108 páginas
UMBRAL_60_USD = 9.99            # por debajo, la regalía baja al 50 %
CODIGO_BARRAS = (2.0, 1.2)

# --- Decisiones propias ---
MARGEN = 0.5                    # KDP pide 0,375 interior y 0,25 exterior
DPI = 600
LAMINAS_OBJETIVO = 40

pdfmetrics.registerFont(TTFont("Titulo", str(RAIZ / "herramientas/fuentes/LilitaOne-Regular.ttf")))
pdfmetrics.registerFont(TTFont("Texto", str(RAIZ / "herramientas/fuentes/PatrickHand-Regular.ttf")))

TEXTOS = {
    "es": {"dueno": "Este libro pertenece a:", "colores": "Prueba aquí tus colores",
           "derechos": "Todos los derechos reservados.", "libre": "Dibuja aquí tu aventura"},
    "en": {"dueno": "This book belongs to:", "colores": "Test your colors here",
           "derechos": "All rights reserved.", "libre": "Draw your own adventure"},
}


def cargar(nombre):
    carpeta = LIBROS / Path(nombre).name
    ruta = carpeta / "libro.json"
    if not ruta.exists():
        sys.exit(f"No existe {ruta}")
    return carpeta, json.loads(ruta.read_text(encoding="utf-8"))


def lamina(carpeta, i):
    return carpeta / "originales" / f"{i:02d}.png"


def autor(libro):
    return "" if libro["autor"] == "PENDIENTE" else libro["autor"]


def paginas_totales(libro):
    # 4 iniciales + cada dibujo con su dorso en blanco + prueba de colores y dorso
    return 4 + 2 * len(libro["laminas"]) + 2


def descargar(carpeta, libro):
    """urls.json: {"01": "https://...", ..., "portada": "https://..."}"""
    urls = json.loads((carpeta / "urls.json").read_text(encoding="utf-8"))
    destino = carpeta / "originales"
    destino.mkdir(exist_ok=True)
    for clave, url in urls.items():
        archivo = destino / f"{clave}.png"
        if archivo.exists():
            continue
        with urllib.request.urlopen(url, timeout=120) as r:
            archivo.write_bytes(r.read())
        with Image.open(archivo) as im:
            print(f"{archivo.name}: {im.width}x{im.height}")


def a_linea_pura(ruta, ancho_in, alto_in):
    """Escala a 600 ppp y convierte a blanco y negro puro: bordes nítidos y sin grises."""
    im = ImageOps.contain(Image.open(ruta).convert("L"),
                          (round(ancho_in * DPI), round(alto_in * DPI)), Image.LANCZOS)
    im = im.filter(ImageFilter.GaussianBlur(2))
    return im.point(lambda v: 255 if v > 140 else 0).convert("1")


def ajustar(texto, fuente, maximo, ancho, minimo=10):
    talla = maximo
    while talla > minimo and pdfmetrics.stringWidth(texto, fuente, talla) > ancho:
        talla -= 1
    return talla


def parrafo(c, texto, x, y, ancho, fuente, talla, centrado=False, salto=1.25):
    for linea in simpleSplit(texto, fuente, talla, ancho):
        c.setFont(fuente, talla)
        if centrado:
            c.drawCentredString(x + ancho / 2, y, linea)
        else:
            c.drawString(x, y, linea)
        y -= talla * salto
    return y


def comprimir(ruta, imagenes):
    """Guarda cada dibujo como 1 bit CCITT G4: misma nitidez, una fracción del peso."""
    from pypdf import PdfReader, PdfWriter
    from pypdf.generic import (BooleanObject, DictionaryObject, NameObject,
                               NumberObject, StreamObject)
    doc = PdfWriter(clone_from=PdfReader(ruta))
    paginas = [p for p in doc.pages if "/XObject" in p["/Resources"]]
    for pagina, im in zip(paginas, imagenes, strict=True):
        buf = BytesIO()
        im.save(buf, "TIFF", compression="group4", tiffinfo={278: im.height})
        tif = Image.open(buf)
        ini, largo = tif.tag_v2[273][0], tif.tag_v2[279][0]
        obj = StreamObject()
        obj._data = buf.getvalue()[ini:ini + largo]
        N = NameObject
        obj.update({
            N("/Type"): N("/XObject"), N("/Subtype"): N("/Image"),
            N("/Width"): NumberObject(im.width), N("/Height"): NumberObject(im.height),
            N("/BitsPerComponent"): NumberObject(1), N("/ColorSpace"): N("/DeviceGray"),
            N("/Filter"): N("/CCITTFaxDecode"),
            N("/DecodeParms"): DictionaryObject({
                N("/K"): NumberObject(-1), N("/Columns"): NumberObject(im.width),
                N("/Rows"): NumberObject(im.height),
                N("/BlackIs1"): BooleanObject(tif.tag_v2[262] == 1)}),
        })
        xobj = pagina["/Resources"]["/XObject"]
        xobj[next(iter(xobj))] = doc._add_object(obj)
    doc.compress_identical_objects(remove_unreferenced=True)
    doc.write(ruta)


def montar_interior(carpeta, libro):
    t = TEXTOS[libro["idioma"]]
    W, H, M = ANCHO * IN, ALTO * IN, MARGEN * IN
    util = W - 2 * M
    c = canvas.Canvas(str(carpeta / "interior.pdf"), pagesize=(W, H))
    c.setTitle(libro["titulo"])
    c.setAuthor(autor(libro))

    # 1 portadilla
    y = parrafo(c, libro["titulo"], M, H * 0.62, util, "Titulo", 44, True)
    y = parrafo(c, libro["subtitulo"], M, y - 12, util, "Texto", 22, True)
    c.setFont("Texto", 18)
    c.drawCentredString(W / 2, M + 40, autor(libro))
    c.showPage()
    # 2 créditos
    parrafo(c, f"© {date.today().year} {autor(libro)}. {t['derechos']}", M, M + 40, util, "Texto", 12)
    c.showPage()
    # 3 dueño del libro
    c.setFont("Titulo", 32)
    c.drawCentredString(W / 2, H * 0.6, t["dueno"])
    c.setLineWidth(2)
    c.line(W * 0.2, H * 0.48, W * 0.8, H * 0.48)
    c.showPage()
    c.showPage()  # 4 en blanco

    pie = 0.9 * IN
    alto = H - 2 * M - pie
    n = len(libro["laminas"])
    with ProcessPoolExecutor() as grupo:
        imagenes = list(grupo.map(a_linea_pura, [lamina(carpeta, i) for i in range(1, n + 1)],
                                  [util / IN] * n, [alto / IN] * n))
    for lam, im in zip(libro["laminas"], imagenes):
        w, h = im.width / DPI * IN, im.height / DPI * IN
        c.drawImage(ImageReader(im), (W - w) / 2, M + pie + (alto - h) / 2, w, h)
        if lam.get("texto"):
            talla = 26
            while len(simpleSplit(lam["texto"], "Texto", talla, util)) > 1 and talla > 20:
                talla -= 1
            parrafo(c, lam["texto"], M, M + pie - 34, util, "Texto", talla, True)
        c.showPage()
        c.showPage()  # dorso en blanco: el rotulador no estropea otro dibujo

    c.setFont("Titulo", 28)
    c.drawCentredString(W / 2, H - M - 40, t["colores"])
    c.setLineWidth(2.5)
    for fila in range(5):
        for col in range(4):
            c.circle(W / 2 + (col - 1.5) * 1.7 * IN, H - M - 125 - fila * 1.75 * IN, 0.65 * IN)
    c.showPage()
    c.showPage()
    c.save()
    comprimir(carpeta / "interior.pdf", imagenes)


def montar_cubierta(carpeta, libro):
    pag = paginas_totales(libro)
    lomo = pag * LOMO_POR_PAGINA
    S = SANGRADO * IN
    W, H = (2 * SANGRADO + 2 * ANCHO + lomo) * IN, (2 * SANGRADO + ALTO) * IN
    fx = (SANGRADO + ANCHO + lomo) * IN      # inicio de la portada
    fw = (ANCHO + SANGRADO) * IN
    col = libro["colores"]
    c = canvas.Canvas(str(carpeta / "cubierta.pdf"), pagesize=(W, H))
    c.setTitle(libro["titulo"])
    c.setFillColor(col["fondo"])
    c.rect(0, 0, W, H, stroke=0, fill=1)

    # portada: se conserva la base del dibujo y se recorta por arriba
    arte = Image.open(carpeta / "originales/portada.png").convert("RGB")
    arte = ImageOps.fit(arte, (round(fw / IN * 300), round(H / IN * 300)), Image.LANCZOS, centering=(0.5, 1))
    tmp = carpeta / "originales/_portada.jpg"
    arte.save(tmp, quality=93, dpi=(300, 300))
    c.drawImage(str(tmp), fx, 0, fw, H)

    centro, ancho = fx + ANCHO * IN / 2, (ANCHO - 1.0) * IN
    y = H - S - 0.45 * IN
    for linea in libro["titulo_portada"]:
        talla = ajustar(linea, "Titulo", 92, ancho)
        y -= talla * 0.8
        c.setLineJoin(1)
        for modo, grosor, color in ((1, talla * 0.17, col["borde"]), (0, 0, col["titulo"])):
            c.saveState()  # reportlab no repone el modo de texto por sí solo
            t = c.beginText(centro - pdfmetrics.stringWidth(linea, "Titulo", talla) / 2, y)
            t.setFont("Titulo", talla)
            t.setTextRenderMode(modo)
            c.setLineWidth(grosor)
            c.setStrokeColor(color)
            c.setFillColor(color)
            t.textOut(linea)
            c.drawText(t)
            c.restoreState()
        y -= talla * 0.24
    y -= 0.35 * IN  # deja sitio a los rabillos de g, y, p
    faja = libro["faja"]
    talla = ajustar(faja, "Titulo", 24, ancho - 40)
    w = pdfmetrics.stringWidth(faja, "Titulo", talla) + 40
    c.setFillColor(col["borde"])
    c.roundRect(centro - w / 2, y - talla * 1.1, w, talla * 1.7, talla * 0.8, stroke=0, fill=1)
    c.setFillColor("#ffffff")
    c.setFont("Titulo", talla)
    c.drawCentredString(centro, y - talla * 0.6, faja)
    c.drawCentredString(centro, S + 0.4 * IN, autor(libro))

    # lomo
    if pag >= PAG_TEXTO_LOMO:
        c.saveState()
        c.translate((SANGRADO + ANCHO + lomo / 2) * IN, H / 2)
        c.rotate(-90)
        talla = min(12, (lomo - 0.125) * IN)
        c.setFillColor(col["borde"])
        c.setFont("Titulo", talla)
        c.drawCentredString(0, -talla * 0.35, libro["titulo"])
        c.restoreState()

    # contraportada
    x0, bw = S + 0.5 * IN, (ANCHO - 1) * IN
    c.setFillColor(col["borde"])
    y = parrafo(c, libro["contraportada"]["gancho"], x0, H - S - 0.95 * IN, bw, "Titulo", 28, True)
    y = parrafo(c, libro["contraportada"]["texto"], x0, y - 6, bw, "Texto", 20, True)
    muestras = libro["contraportada"]["muestras"]
    mw, mh = 2.35 * IN, 3.15 * IN
    hueco = (bw - mw * len(muestras)) / (len(muestras) + 1)
    y -= mh + 6
    for k, n in enumerate(muestras):
        x = x0 + hueco + k * (mw + hueco)
        c.setFillColor("#ffffff")
        c.setStrokeColor(col["borde"])
        c.setLineWidth(3)
        c.roundRect(x, y, mw, mh, 8, stroke=1, fill=1)
        mini = ImageOps.contain(Image.open(lamina(carpeta, n)).convert("L"), (800, 1067), Image.LANCZOS)
        w, h = (mw - 16), (mw - 16) * mini.height / mini.width
        c.drawImage(ImageReader(mini), x + 8, y + (mh - h) / 2, w, h)
    y -= 34
    for punto in libro["contraportada"]["puntos"]:
        c.setFillColor(col["borde"])
        c.circle(x0 + 8, y + 5, 4, stroke=0, fill=1)
        y = parrafo(c, punto, x0 + 22, y, bw - 22, "Texto", 20) - 6
    # hueco para el código de barras que imprime Amazon
    c.setFillColor("#ffffff")
    bwid, bhei = (v * IN for v in CODIGO_BARRAS)
    bx, by = S + ANCHO * IN - 0.25 * IN - bwid, S + 0.25 * IN
    c.rect(bx, by, bwid, bhei, stroke=0, fill=1)
    if y < by + bhei:
        print("AVISO: el texto de la contraportada llega a la altura del código de barras; acórtalo.")
    c.showPage()
    c.save()


def casa(carpeta, libro):
    """PDF en A4 para la impresora de casa: portada, dueño, dibujos y prueba de colores, sin dorsos en blanco."""
    from pypdf import PdfReader, PdfWriter, Transformation
    from pypdf.generic import RectangleObject
    interior = PdfReader(carpeta / "interior.pdf").pages
    portada = PdfReader(carpeta / "cubierta.pdf").pages[0]
    n = len(libro["laminas"])
    x0 = (SANGRADO + ANCHO + paginas_totales(libro) * LOMO_POR_PAGINA) * IN
    w, h, aw, ah = ANCHO * IN, ALTO * IN, 595.28, 841.89
    origen = [(portada, x0, SANGRADO * IN, 0.92)]       # margen para que la impresora no recorte
    origen += [(interior[i], 0, 0, aw / w) for i in [2, *range(4, 4 + 2 * n, 2), 4 + 2 * n]]
    doc = PdfWriter()
    for pag, x, y, esc in origen:
        pag.cropbox = pag.trimbox = pag.mediabox = RectangleObject((x, y, x + w, y + h))
        hoja = doc.add_blank_page(aw, ah)
        hoja.merge_transformed_page(pag, Transformation().translate(-x, -y).scale(esc).translate(
            (aw - w * esc) / 2, (ah - h * esc) / 2))
    doc.compress_identical_objects(remove_unreferenced=True)
    doc.write(carpeta / "para-imprimir-A4.pdf")
    print(f"para-imprimir-A4.pdf: {len(doc.pages)} hojas")


def bolso(carpeta, libro):
    """Librito A6 con 4 páginas por A4, a una y a doble cara.

    Las páginas van repartidas para cortar todas las hojas juntas en cuatro montones
    y apilarlos (arriba izq., arriba der., abajo izq., abajo der.) sin reordenar nada.
    """
    from pypdf import PdfReader, PdfWriter, Transformation
    from pypdf.generic import RectangleObject
    interior = PdfReader(carpeta / "interior.pdf").pages
    portada = PdfReader(carpeta / "cubierta.pdf").pages[0]
    n = len(libro["laminas"])
    x0 = (SANGRADO + ANCHO + paginas_totales(libro) * LOMO_POR_PAGINA) * IN
    w, h, aw, ah = ANCHO * IN, ALTO * IN, 595.28, 841.89
    cw, ch = aw / 2, ah / 2
    dibujos = [4 + 2 * i for i in range(n)]
    colores = 4 + 2 * n
    LIBRE = "libre"  # página "Dibuja aquí tu aventura"

    def generar(nombre, paginas, caras):
        por_hoja = 4 * caras
        paginas = paginas + [LIBRE] * (-len(paginas) % por_hoja)
        hojas = len(paginas) // por_hoja
        # capa con guías de corte, números y páginas libres
        capa_pdf = BytesIO()
        c = canvas.Canvas(capa_pdf, pagesize=(aw, ah))
        plan = []
        for hoja in range(hojas):
            for cara in range(caras):
                puestos = []
                for q in range(4):
                    k = (q * hojas + hoja) * caras + cara
                    fila, col = divmod(q, 2)
                    if cara:
                        col = 1 - col      # el reverso va en espejo (giro por el lado largo)
                    x, y = col * cw, (1 - fila) * ch
                    lomo = 8 if cara == 0 else -8   # sitio para la grapa
                    puestos.append((paginas[k], x, y, lomo))
                    if paginas[k] == LIBRE:
                        c.setFont("Titulo", 13)
                        c.drawCentredString(x + cw / 2 + lomo, y + ch - 45, TEXTOS[libro["idioma"]]["libre"])
                        c.setLineWidth(1)
                        c.roundRect(x + 24 + lomo, y + 32, cw - 48, ch - 92, 10)
                    if k and paginas[k] is not None:
                        c.setFont("Texto", 9)
                        c.drawCentredString(x + cw / 2 + lomo, y + 15, str(k + 1))
                c.setStrokeGray(0.6)
                c.setLineWidth(0.4)
                c.setDash(3, 4)
                c.line(cw, 0, cw, ah)
                c.line(0, ch, aw, ch)
                c.setDash()
                c.setStrokeGray(0)
                c.showPage()
                plan.append(puestos)
        c.save()
        capas = PdfReader(capa_pdf).pages
        doc = PdfWriter()
        for puestos, capa in zip(plan, capas, strict=True):
            a4 = doc.add_blank_page(aw, ah)
            for que, x, y, lomo in puestos:
                if que in (None, LIBRE):
                    continue
                if que == "portada":
                    pag, ox, oy, esc, lomo = portada, x0, SANGRADO * IN, 0.45, 0
                else:
                    pag, ox, oy, esc = interior[que], 0, 0, 0.475
                pag.cropbox = pag.trimbox = pag.mediabox = RectangleObject((ox, oy, ox + w, oy + h))
                a4.merge_transformed_page(pag, Transformation().translate(-ox, -oy).scale(esc).translate(
                    x + (cw - w * esc) / 2 + lomo, y + (ch - h * esc) / 2))
            a4.merge_page(capa)
        doc.compress_identical_objects(remove_unreferenced=True)
        doc.write(carpeta / nombre)
        print(f"{nombre}: {hojas} hojas A4, {len(paginas)} páginas")

    generar("bolso-una-cara.pdf", ["portada", 2, *dibujos, colores], 1)
    # a doble cara: el dorso de la portada y el de la última hoja quedan en blanco
    cuerpo = ["portada", None, 2, *dibujos, colores]
    cuerpo += [LIBRE] * ((-len(cuerpo) - 1) % 8) + [None]
    generar("bolso-doble-cara.pdf", cuerpo, 2)


def vista_previa(carpeta, libro):
    import pypdfium2 as pdfium
    cub = pdfium.PdfDocument(str(carpeta / "cubierta.pdf"))[0].render(scale=0.9).to_pil()
    doc = pdfium.PdfDocument(str(carpeta / "interior.pdf"))
    ind = [0, 2] + [4 + 2 * i for i in range(len(libro["laminas"]))] + [len(doc) - 2]
    minis = [ImageOps.expand(doc[i].render(scale=0.45).to_pil().convert("RGB"), 1, "#999") for i in ind]
    mw, mh = minis[0].size
    cols = max(1, cub.width // (mw + 10))
    filas = -(-len(minis) // cols)
    hoja = Image.new("RGB", (max(cub.width, cols * (mw + 10)) + 20, cub.height + 30 + filas * (mh + 10)), "#ddd")
    hoja.paste(cub, (10, 10))
    for k, m in enumerate(minis):
        hoja.paste(m, (10 + k % cols * (mw + 10), cub.height + 20 + k // cols * (mh + 10)))
    hoja.save(carpeta / "vista-previa.png")


def ficha(carpeta, libro):
    pag = paginas_totales(libro)
    p = libro["precio_usd"]
    tasa = 0.6 if p >= UMBRAL_60_USD else 0.5
    claves = "\n".join(f"{i}. `{k}`" for i, k in enumerate(libro["palabras_clave"], 1))
    cats = "\n".join(f"- {k}" for k in libro["categorias"])
    if PAG_MIN <= pag <= PAG_TARIFA_PLANA:
        margen = (f"Regalía estimada en Amazon.com: {p} × {tasa:.0%} − {IMPRESION_USD} = "
                  f"**{p * tasa - IMPRESION_USD:.2f} USD** por copia, antes de impuestos.")
    else:
        margen = "Regalía: consulta la calculadora de KDP (fuera del tramo de tarifa plana)."
    (carpeta / "ficha.md").write_text(f"""# Ficha para KDP: {libro['titulo']}

En kdp.amazon.com: **Crear > Tapa blanda**. Copia cada campo.

## 1. Detalles
- **Idioma:** {'Español' if libro['idioma'] == 'es' else 'Inglés'}
- **Título:** {libro['titulo']}
- **Subtítulo:** {libro['subtitulo']}
- **Serie:** {libro.get('serie', '-')}
- **Autor:** {libro['autor']}
- **Derechos:** poseo los derechos de autor
- **Contenido para adultos:** No
- **Edad de lectura:** {libro['edad'][0]} a {libro['edad'][1]}

**Descripción**

{libro['descripcion']}

**Palabras clave**

{claves}

**Categorías** (elige las más parecidas)

{cats}

## 2. Contenido
- **ISBN:** gratuito de KDP
- **Impresión:** interior en blanco y negro, papel blanco
- **Tamaño:** 8,5 x 11 pulgadas (21,59 x 27,94 cm)
- **Sangrado:** sin sangrado
- **Acabado:** mate
- **Manuscrito:** `interior.pdf` ({pag} páginas)
- **Cubierta:** `cubierta.pdf` (sin marcar que incluye código de barras)
- **Contenido generado por IA:** **Sí.** Imágenes: sí. Textos: sí. Traducciones: no.
- Abre el **previsualizador** y mira todas las páginas antes de aprobar.

## 3. Precio
- **Territorios:** todos
- **Precio en Amazon.com:** {p} USD. En los demás países, no bajes del umbral que mantiene la regalía del 60 % (9,99 € en la zona euro).
- {margen}

Después de pulsar **Publicar**: `python3 herramientas/kdp.py enviado {carpeta.name}`
""", encoding="utf-8")


def montar(carpeta, libro):
    montar_interior(carpeta, libro)
    montar_cubierta(carpeta, libro)
    vista_previa(carpeta, libro)
    ficha(carpeta, libro)
    print(f"Montado en {carpeta}")


def huella(ruta):
    im = Image.open(ruta).convert("L").resize((17, 16), Image.LANCZOS)
    p = im.tobytes()
    return sum(1 << (f * 16 + k) for f in range(16) for k in range(16) if p[f * 17 + k] > p[f * 17 + k + 1])


def validar(carpeta, libro):
    from pypdf import PdfReader
    errores, avisos = [], []
    pag = paginas_totales(libro)
    if not PAG_MIN <= pag <= PAG_MAX:
        errores.append(f"{pag} páginas: KDP exige entre {PAG_MIN} y {PAG_MAX}")
    if len(libro["laminas"]) < LAMINAS_OBJETIVO:
        avisos.append(f"{len(libro['laminas'])} láminas; el objetivo es {LAMINAS_OBJETIVO}")
    if pag > PAG_TARIFA_PLANA:
        avisos.append(f"{pag} páginas: por encima de {PAG_TARIFA_PLANA} sube el coste de impresión")
    if len(libro["titulo"]) + len(libro["subtitulo"]) >= 200:
        errores.append("título y subtítulo deben sumar menos de 200 caracteres")
    if len(libro["palabras_clave"]) > 7:
        errores.append("máximo 7 palabras clave")
    if any(len(k) > 50 for k in libro["palabras_clave"]):
        avisos.append("hay palabras clave de más de 50 caracteres")
    if "PENDIENTE" in json.dumps(libro, ensure_ascii=False):
        errores.append("quedan campos PENDIENTE en libro.json")

    huellas = {}
    for i in range(1, len(libro["laminas"]) + 1):
        ruta = lamina(carpeta, i)
        if not ruta.exists():
            errores.append(f"falta la lámina {i}")
            continue
        im = Image.open(ruta).convert("RGB")
        if im.width < 1500:
            errores.append(f"lámina {i}: {im.width} px de ancho, muy pequeña para imprimir")
        peq = im.resize((300, 400), Image.BOX)
        px = [peq.getpixel((x, y)) for x in range(300) for y in range(400)]
        n = len(px)
        if sum(max(p) - min(p) > 40 for p in px) / n > 0.005:
            errores.append(f"lámina {i}: contiene color")
        hist = im.convert("L").histogram()
        tot = sum(hist)
        if sum(hist[90:200]) / tot > 0.08:
            errores.append(f"lámina {i}: demasiado gris o sombreado")
        negro = sum(hist[:90]) / tot
        if negro > 0.22:
            avisos.append(f"lámina {i}: {negro:.0%} de negro, revisa si hay manchas sólidas")
        if negro < 0.02:
            avisos.append(f"lámina {i}: casi vacía")
        huellas[f"{carpeta.name}/{i}"] = huella(ruta)
    claves = list(huellas)
    for a in range(len(claves)):
        for b in range(a + 1, len(claves)):
            if (huellas[claves[a]] ^ huellas[claves[b]]).bit_count() < 25:
                avisos.append(f"{claves[a]} y {claves[b]} parecen casi iguales")

    for nombre, ancho, alto, n in (
        ("interior.pdf", ANCHO, ALTO, pag),
        ("cubierta.pdf", 2 * SANGRADO + 2 * ANCHO + pag * LOMO_POR_PAGINA, ALTO + 2 * SANGRADO, 1),
    ):
        ruta = carpeta / nombre
        if not ruta.exists():
            errores.append(f"falta {nombre}: ejecuta montar")
            continue
        doc = PdfReader(ruta)
        caja = doc.pages[0].mediabox
        if len(doc.pages) != n:
            errores.append(f"{nombre}: {len(doc.pages)} páginas, se esperaban {n}")
        if abs(float(caja.width) - ancho * IN) > 1 or abs(float(caja.height) - alto * IN) > 1:
            errores.append(f"{nombre}: tamaño incorrecto")
        if ruta.stat().st_size > 650 * 2**20:
            errores.append(f"{nombre}: supera 650 MB")
    for a in avisos:
        print("AVISO:", a)
    for e in errores:
        print("ERROR:", e)
    print("NO PUBLICABLE" if errores else "Listo para revisión humana y subida a KDP")
    return not errores


def registro():
    if not REGISTRO.exists():
        return []
    with REGISTRO.open(encoding="utf-8") as f:
        return list(csv.DictReader(f))


def inicio_semana(d):
    return d - timedelta(days=(d.weekday() + 1) % 7)


def enviados_semana(d):
    ini = inicio_semana(d)
    return sum(ini <= date.fromisoformat(r["fecha"]) < ini + timedelta(days=7) for r in registro())


def enviado(carpeta, libro, fecha=None):
    d = date.fromisoformat(fecha) if fecha else datetime.now(timezone.utc).date()
    filas = registro()
    if any(r["libro"] == carpeta.name for r in filas):
        sys.exit("Ese libro ya estaba anotado")
    filas.append({"fecha": d.isoformat(), "libro": carpeta.name, "titulo": libro["titulo"]})
    with REGISTRO.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, ["fecha", "libro", "titulo"])
        w.writeheader()
        w.writerows(filas)
    print(f"Anotado. Esta semana: {enviados_semana(d)}/{LIMITE_SEMANAL}")


def hoy():
    d = datetime.now(timezone.utc).date()
    usados = enviados_semana(d)
    prox = inicio_semana(d) + timedelta(days=7)
    print(f"{d}: {usados}/{LIMITE_SEMANAL} títulos de tapa blanda enviados esta semana (se reinicia el {prox})")
    hechos = {r["libro"] for r in registro()}
    pendientes = [p.parent for p in sorted(LIBROS.glob("*/libro.json")) if p.parent.name not in hechos]
    listos = 0
    for carpeta in pendientes:
        _, libro = cargar(carpeta.name)
        con_id = sum(bool(l.get("id")) for l in libro["laminas"])
        total = len(libro["laminas"])
        if total < LAMINAS_OBJETIVO:
            paso = f"ampliar el guion: {total}/{LAMINAS_OBJETIVO} láminas"
        elif con_id < total or not libro["portada"].get("id"):
            paso = f"generar ilustraciones: {con_id}/{total} hechas, portada {'sí' if libro['portada'].get('id') else 'no'}"
        elif not (carpeta / "interior.pdf").exists():
            paso = "descargar, montar y validar"
        else:
            listos += 1
            paso = "revisar y subir a KDP" + ("" if usados < LIMITE_SEMANAL else f" a partir del {prox}")
        print(f"- {carpeta.name}: {paso}")
    if listos >= 4:
        print("Hay 4 o más libros en cola: no generes más, dedica el día a mejorar los que tienes.")
    elif not pendientes:
        print("- No hay libros en marcha: crea el guion del siguiente")


def main():
    a = sys.argv[1:]
    if a == ["hoy"]:
        return hoy()
    ordenes = {"descargar": descargar, "montar": montar, "validar": validar, "casa": casa, "bolso": bolso, "enviado": enviado}
    if len(a) < 2 or a[0] not in ordenes:
        sys.exit(__doc__)
    if ordenes[a[0]](*cargar(a[1]), *a[2:]) is False:
        sys.exit(1)


if __name__ == "__main__":
    main()
