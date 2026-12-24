---
name: libro-colorear
description: Avanza un paso en la fábrica de libros infantiles para colorear (Amazon KDP). Úsala cuando el usuario pida el trabajo del día, un libro nuevo para colorear, revisar o montar uno, o anotar que ya lo ha subido.
---

# Fábrica de libros para colorear

Habla en español. Herramienta: `herramientas/kdp.py` (dependencias en `herramientas/requirements.txt`).

## 1. Decide el paso
Ejecuta `python3 herramientas/kdp.py hoy` y haz el siguiente paso del libro más avanzado. Si el usuario pide un tema concreto, ese tema manda. KDP admite 2 títulos nuevos por semana y formato: con 4 o más libros en cola no generes otro; propón mejorar los que hay.

## 2. Libro nuevo: guion
Copia la estructura de `libros/princesa-vera/libro.json`.
- Personajes propios. Nada de marcas, películas, famosos ni "al estilo de". Busca en la web el título y el nombre del protagonista; si ya existe algo parecido, cámbialo.
- 40 láminas que cuenten una historia con principio, nudo y final. Una frase por lámina, de 15 palabras como máximo.
- Varía encuadre y lugar: no más de 2 láminas seguidas con los personajes de pie y de frente.
- Descripción y palabras clave honestas: sin "bestseller", marcas ajenas ni promesas que el libro no cumple.
- `autor`: pregunta al usuario si está en `PENDIENTE`. No lo inventes.

## 3. Ilustraciones (Magnific)
1. Comprueba el saldo. Un libro cuesta unos 2.750 créditos más repeticiones. Si es una ejecución programada y el usuario no ha aprobado el guion, para aquí y pídeselo.
2. Crea la lámina 1 con los protagonistas de cuerpo entero. Es la referencia; guárdala en `referencia`.
3. Genera el resto con `images_generate`, modelo `imagen-nano-banana-3`, 3:4, 2k y esa referencia (24 a la vez como máximo). Plantilla:
   > Children's coloring book page, pure black line art on pure white. Same [personajes] as the reference image (identical [rasgos], line weight). Scene: [escena]. Thick clean closed outlines, large simple areas, ages 3 to 6. No shading, grey, color, hatching, solid black areas, text or border.
4. La referencia arrastra su fondo: si la escena ocurre en otro lugar, escribe "absolutely no castle" (o lo que toque).
5. Portada en 4k y a color, con el 42 % superior de cielo vacío para el título. Personajes por debajo de esa línea, corona o sombrero incluidos.
6. Guarda cada identificador en `id` y las direcciones de descarga en `urls.json` (`"01"`, `"02"`... y `"portada"`). Caducan; no se suben al repositorio.

## 4. Montaje y revisión
```
python3 herramientas/kdp.py descargar LIBRO
python3 herramientas/kdp.py montar LIBRO
python3 herramientas/kdp.py validar LIBRO
```
`descargar` no repite archivos que ya existen: borra el original de la lámina que cambies.

Mira **todas** las láminas y la cubierta. Busca manos o patas de más, rasgos que cambian, láminas repetidas, objetos que contradicen el texto, letras inventadas y títulos tapados. Repite las que fallen y vuelve a montar.

## 5. Entrega
Envía al usuario `interior.pdf`, `cubierta.pdf` y `ficha.md`. La subida a KDP la hace él. No automatices su cuenta. En la ficha, la declaración de contenido generado por IA es siempre **Sí**.

Cuando confirme que lo ha enviado: `python3 herramientas/kdp.py enviado LIBRO`. Haz commit y push.
