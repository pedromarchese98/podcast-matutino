#!/usr/bin/env bash
# Deja lista la voz del podcast en la carpeta indicada e imprime la ruta del modelo.
# Las versiones y la huella del modelo están fijas en voz.json, para que suene siempre igual.
# Uso: bash preparar_voz.sh /carpeta/de/trabajo
set -euo pipefail
raiz="$(cd "$(dirname "$0")" && pwd)"
mkdir -p "$1" && cd "$1"
dato() { python3 -c "import json,sys; v=json.load(open('$raiz/voz.json'))[sys.argv[1]]; print('\n'.join(v) if isinstance(v,list) else v)" "$1"; }
mapfile -t paquetes < <(dato paquetes)
modelo="$(dato modelo)"
{ pip install -q "${paquetes[@]}" || pip install -q --break-system-packages "${paquetes[@]}"; } >&2
# Primero la copia guardada en el repositorio; si no está, el sitio original.
if [ ! -f "$modelo" ]; then
  copia="$raiz/$(dato copia)"
  if compgen -G "$copia*" >/dev/null; then cat "$copia"* | tar xj
  else curl -fsSL --retry 3 "$(dato descarga)" | tar xj; fi
fi
echo "$(dato sha256)  $modelo" | sha256sum -c --quiet - >&2
command -v ffmpeg >/dev/null || { echo "Falta ffmpeg" >&2; exit 1; }
echo "$PWD/$modelo"
