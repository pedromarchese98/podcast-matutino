# Podcast matutino

Feed privado de un podcast diario de noticias. Una tarea programada genera cada mañana el episodio,
ejecuta `publicar.py` y hace push; Vercel publica la carpeta `public/`.

- `publicar.py`: agrega un episodio y regenera `feed.xml`.
- `config.json`: dirección del sitio, carpeta privada y datos del podcast.
- `episodios.json`: índice de episodios (se borran a los 14 días).
- `grabar.py`: controla el texto y lo convierte en MP3 con la voz elegida, cuidando pausas, ritmo y volumen.
- `voz.json`: qué voz se usa y cómo suena (velocidad, pausas, volumen).
- `pronunciacion.json`: cómo se dice cada nombre extranjero o sigla.
- `preparar_voz.sh`: instala las versiones fijas y descarga la voz.
- `voz/`: copia de respaldo de la voz, en partes (GitHub no acepta archivos de más de 100 MB). Licencia CC BY-SA 4.0, datos de openslr.org/61.
- `GUIA-DE-VOZ.md`: cómo escribir guiones que suenen naturales.
- `tareas/`: instrucciones completas de las dos tareas diarias.
- `publicar_curso.py` y `cursos/`: cursos por entregas, cada uno con su propio feed.
- `registro.json`: noticias ya contadas en los últimos 21 días, para no repetirlas salvo que haya un dato nuevo.
