# Libros para colorear en Amazon KDP: guía paso a paso

## Lo que dice el vídeo y lo que hay que corregir

| El vídeo | La realidad (comprobado el 24-12-2026) |
|---|---|
| «Un libro al día, 30 al mes» | KDP admite **2 títulos nuevos por semana y formato**. Son unos 8 o 9 al mes en tapa blanda. [KDP, Create a Book](https://kdp.amazon.com/en_US/help/topic/G202172740) |
| Un cuento de 10 páginas | El mínimo en tapa blanda es de 24 páginas. Aquí hacemos 86 (40 dibujos a una cara). |
| «Ganas el 60 %» | Es el 60 % **menos la impresión**, y solo desde 9,99 € o 9,99 USD. Por debajo es el 50 %. [KDP, Paperback Royalty](https://kdp.amazon.com/en_US/help/topic/G201834330) |
| «Ha vendido 12.600 copias» | 12.612 son **valoraciones**, no ventas, y 9,99 × 12.612 es facturación, no beneficio. |
| Coco Wyo como ejemplo | Es una marca asentada, con 21 libros solo en esa serie, y ese título es para adultos y adolescentes. |
| No menciona la IA | Hay que **declararla** al publicar, también en imágenes y cubierta. [KDP, Content Guidelines](https://kdp.amazon.com/en_US/help/topic/G200672390) |

El vídeo promociona además una herramienta de pago (Color Koala, en Capafy). No hace falta.

## Cuentas por copia

Libro de 86 páginas, tinta negra, 8,5 x 11 pulgadas ([costes de impresión](https://kdp.amazon.com/en_US/help/topic/G201834340)):

- **Amazon.com, 9,99 USD:** 5,99 − 2,84 = **3,15 USD**
- **Amazon.es, 9,99 €:** 5,99 − 2,48 = **3,51 €** como máximo; el IVA del libro lo reduce un poco

Es dinero antes de impuestos y de publicidad. Nadie puede garantizar ventas: un catálogo nuevo suele empezar cerca de cero.

## Preparación (una sola vez)

1. Crea la cuenta en [kdp.amazon.com](https://kdp.amazon.com) con tu nombre real. Solo una cuenta por persona.
2. Completa la entrevista fiscal y la cuenta bancaria.
3. Elige un nombre de autor o marca para toda la colección.
4. Consulta con un gestor cómo declarar las regalías.

## Flujo semanal: 2 libros, unos 30 minutos al día

| Día | Tarea | Quién |
|---|---|---|
| Lunes | Tema y guion del libro A | Claude propone, tú apruebas |
| Martes | Ilustraciones, montaje y validación de A | Claude |
| Miércoles | Revisar y **subir A** | Tú |
| Jueves | Guion e ilustraciones del libro B | Claude, tú apruebas |
| Viernes | Montaje y validación de B | Claude |
| Sábado | Revisar y **subir B** | Tú |
| Domingo | Mirar ventas y reseñas; decidir qué serie continúa | Los dos |

El límite de KDP se reinicia el domingo a las 00:00 UTC.

Cada día, abre Claude Code en este repositorio y escribe `/libro-colorear`. Mira qué falta y hace el siguiente paso.

## Subir un libro (unos 10 minutos)

1. En KDP: **Crear > Tapa blanda**.
2. Abre `ficha.md` del libro y copia los campos.
3. Sube `interior.pdf` y `cubierta.pdf`.
4. Contenido generado por IA: **Sí**.
5. Revisa todas las páginas en el previsualizador.
6. Pide una **copia de prueba** impresa, sobre todo con el primer libro.
7. Publica y díselo a Claude para que lo anote.

## Qué hace que se venda

- **Series, no libros sueltos.** Un mismo personaje en varios libros: quien compra uno puede querer otro.
- **Una portada que se entienda en miniatura.**
- **Temas concretos:** «dragones y princesas de 3 a 6 años» compite menos que «libro para colorear».
- **Fechas:** publica unas 8 semanas antes de Navidad, vuelta al cole o verano.
- **Datos:** tras 8 o 10 libros, sigue con la serie que vende y abandona la que no.

Nunca compres ni intercambies reseñas, ni uses personajes con marca registrada.

## Órdenes

```
pip install -r herramientas/requirements.txt
python3 herramientas/kdp.py hoy                  # qué toca
python3 herramientas/kdp.py montar LIBRO         # crea los PDF y la ficha
python3 herramientas/kdp.py validar LIBRO        # comprueba las normas de KDP
python3 herramientas/kdp.py casa LIBRO           # PDF A4 para imprimir en casa
python3 herramientas/kdp.py bolso LIBRO          # librito A6 de bolso, 4 páginas por A4
python3 herramientas/kdp.py enviado LIBRO        # anota la subida
```
