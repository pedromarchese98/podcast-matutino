# Guía de voz

Cómo escribir un guion para que la voz suene fluida. Vale para todas las series.
La lee quien escriba el guion, sea cual sea el modelo o la persona.

## Escribir para el oído

- Una idea por oración. Apuntá a unas 15 o 20 palabras de promedio y nunca más de 40.
- Alterná: después de una oración larga, una corta. Todas iguales suenan a lista leída.
- Usá comas donde una persona tomaría aire. El grabador convierte cada coma en una pausa.
- Enganchá las ideas como al hablar: "Ahora bien", "¿Y por qué importa?", "Dicho simple", "Acá, en cambio".
  Una o dos por párrafo y sin repetir la misma en todo el episodio.
- Meté una pregunta cada tanto y contestala enseguida: cambia la entonación.
- Párrafos de 3 a 6 oraciones y un solo tema. Si cambia la noticia, cambia el párrafo.
- El dato importante va al final de la oración, que es donde la voz pone el peso.
- Redondeá: "casi la mitad" se entiende mejor que "cuarenta y ocho coma siete por ciento".
  No más de dos o tres cifras por oración. La cifra exacta, solo cuando es la noticia.
- Nada de paréntesis, guiones largos ni enumeraciones de más de cuatro elementos.
- No empieces varias oraciones seguidas con la misma palabra.

## Nombres, siglas y números

- Los nombres extranjeros se escriben con su ortografía real (Google, Goldman Sachs).
  `grabar.py` los convierte a cómo se dicen usando `pronunciacion.json`.
- Si aparece un nombre que no está, sumalo a `pronunciacion.json`. Así queda resuelto para siempre.
- Reglas para escribir la pronunciación: "ge" y "gi" suenan como jota, así que va "gue" y "gui"
  (Gúguel). La "y" inicial suena como en "yo". "Sh" al principio de palabra suena bien; en el medio, no.
  La "w" se escribe "u". Marcá siempre la tilde donde va el acento.
- Las siglas que no están en el diccionario se deletrean solas.
- Los números van en palabras. Si queda una cifra o un símbolo, el grabador corta y dice dónde.

## Antes de grabar

1. `python3 grabar.py --revisar guion.txt`
2. Corregí los ERROR, partí las oraciones demasiado largas y sumá los nombres nuevos al diccionario.
3. Leé el guion entero una vez como si lo dijeras en voz alta, y cambiá lo que suene escrito.

## Cambiar cómo suena

Todo está en `voz.json`: velocidad (más alto es más lento), expresividad, pausas en segundos y volumen.
Si cambia la voz, hay que actualizar `modelo`, `copia`, `descarga` y `sha256`.
