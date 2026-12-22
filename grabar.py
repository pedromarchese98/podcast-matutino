#!/usr/bin/env python3
"""Graba un guion (podcast diario o serie) con la voz del podcast y lo deja en MP3.

Todo lo que define cómo suena vive en este repositorio, no en quien escribe el guion:
  voz.json             voz, velocidad, pausas y volumen
  pronunciacion.json   cómo se dice cada nombre extranjero o sigla
  GUIA-DE-VOZ.md       cómo escribir para que suene natural

Uso:
  python3 grabar.py guion.txt salida.mp3 ruta/al/modelo.onnx
  python3 grabar.py --revisar guion.txt      (solo controla el texto, no graba)

El guion tiene un párrafo por línea; una línea corta sin punto final es un título de sección.
Antes de grabar se controla el texto: si quedan cifras o símbolos, corta con código 2.
"""
import os
import re
import statistics
import subprocess
import sys
import warnings
import json
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

RAIZ = Path(__file__).resolve().parent
VOZ = json.loads((RAIZ / "voz.json").read_text(encoding="utf-8"))
DICCIONARIO = json.loads((RAIZ / "pronunciacion.json").read_text(encoding="utf-8"))
LETRAS = dict(zip("ABCDEFGHIJKLMNOPQRSTUVWXYZ", (
    "a be ce de e efe ge hache i jota ca ele eme ene o pe cu erre ese te u ve doblevé equis i|griega zeta"
).split()))
LETRAS = {k: v.replace("|", " ") for k, v in LETRAS.items()}
LIMITE = 1.25      # una oración se regraba si se aparta más de 1,25 veces del ritmo normal
REINTENTOS = 6
PALABRAS_MAX = 40  # por encima de esto, la oración se escucha sin aire


# ---------------------------------------------------------------- texto

def pronunciar(texto: str) -> str:
    """Reemplaza nombres y siglas por su forma hablada (los más largos primero)."""
    claves = sorted(DICCIONARIO, key=len, reverse=True)
    patron = re.compile(r"(?<!\w)(" + "|".join(map(re.escape, claves)) + r")(?!\w)")
    texto = patron.sub(lambda m: DICCIONARIO[m.group(1)], texto)
    # Siglas que no están en el diccionario: se deletrean ("BCE" o "B C E").
    deletrear = lambda m: " ".join(LETRAS[c] for c in m.group(0) if c in LETRAS)
    texto = re.sub(r"\b[A-Z](?: [A-Z]\b)+", deletrear, texto)
    return re.sub(r"\b[A-Z]{2,5}\b", deletrear, texto)


def oraciones(linea: str) -> list:
    return [o.strip() for o in re.split(r"(?<=[.?!…])\s+(?=[\"«“¿¡(]*[A-ZÁÉÍÓÚÑ])", linea) if o.strip()]


def es_titulo(linea: str) -> bool:
    return len(linea) < 60 and linea[-1] not in ".?!…:"


def revisar(lineas: list) -> bool:
    """Avisa lo que va a sonar mal. Devuelve False si hay algo que impide grabar."""
    bien = True
    for n, l in enumerate(lineas, 1):
        for malo in re.findall(r"\S*[0-9%$€*#_/&+=<>|]\S*", l):
            print(f"ERROR línea {n}: '{malo}' va escrito en palabras")
            bien = False
        for o in oraciones(l):
            if len(o.split()) > PALABRAS_MAX:
                print(f"AVISO línea {n}: oración de {len(o.split())} palabras, conviene partirla: {o[:60]}...")
    # Palabras con ortografía extranjera que el diccionario todavía no conoce.
    raras, conocidas = set(), set(re.findall(r"[^\W\d_]+", " ".join(DICCIONARIO.values())))
    for p in re.findall(r"[^\W\d_]+", pronunciar(" ".join(lineas))):
        if p not in conocidas and re.search(r"w|sh|th|ph|ck|oo|tt|ss|ff|mm|pp|gg|[bcfghkmpqtvw]$|[a-záéíóú][A-Z]|^s[tpkcm]", p):
            raras.add(p)
    if raras:
        print("AVISO, revisar cómo se dicen y sumarlas a pronunciacion.json:", ", ".join(sorted(raras)))
    return bien


# ---------------------------------------------------------------- voz

_voz = None


def modelo_alineado(ruta: str) -> str:
    """Copia del modelo que además informa cuánto dura cada fonema (para ubicar las comas)."""
    destino = Path(ruta).with_name(Path(ruta).stem + "-alineado.onnx")
    if not destino.exists():
        import onnx
        from piper_tts.patch_voice_with_alignment import add_alignment_output
        modelo = onnx.load(ruta)
        add_alignment_output(modelo)
        temporal = destino.with_suffix(".tmp")
        onnx.save(modelo, str(temporal))
        temporal.rename(destino)
    return str(destino)


def iniciar(ruta: str, config: str) -> None:
    """Carga la voz en cada proceso, con un solo hilo por proceso."""
    global _voz
    import onnxruntime
    from piper_tts import PiperVoice
    _voz = PiperVoice.load(ruta, config_path=config)
    op = onnxruntime.SessionOptions()
    op.intra_op_num_threads = op.inter_op_num_threads = 1
    _voz.session = onnxruntime.InferenceSession(ruta, sess_options=op, providers=["CPUExecutionProvider"])


def recortar(x, sr):
    """Saca el silencio de los bordes, dejando un margen mínimo."""
    import numpy as np
    n = sr // 100
    r = np.sqrt((x[: len(x) // n * n].reshape(-1, n) ** 2).mean(1))
    voz = np.flatnonzero(r > r.max() * 0.02)
    a, b = max(voz[0] * n - n, 0), min((voz[-1] + 3) * n, len(x))
    y = x[a:b].copy()
    f = n // 2
    y[:f] *= np.linspace(0, 1, f)
    y[-2 * n:] *= np.linspace(1, 0, 2 * n)
    return y


def respirar(x, comas, sr):
    """Alarga las comas hasta una pausa natural, más larga cuanto más se habló sin parar."""
    import numpy as np
    n = sr // 200
    r = np.sqrt((x[: len(x) // n * n].reshape(-1, n) ** 2).mean(1))
    umbral = r.max() * 0.03
    trozos, desde, ultima = [], 0, 0
    for signo, ini, fin in comas:
        a, b = max(ini // n - 4, 0), min(fin // n + 5, len(r))
        if b - a < 2:
            continue
        c = a + int(np.argmin(r[a:b]))
        if r[c] > umbral * 2:          # no hay un hueco limpio: no se corta
            continue
        i = j = c
        while i > 0 and r[i - 1] < umbral:
            i -= 1
        while j < len(r) - 1 and r[j + 1] < umbral:
            j += 1
        actual = (j - i + 1) * n / sr
        if signo == ",":
            corta, larga = VOZ["pausa_coma"]
            hablado = (c * n - ultima) / sr
            meta = corta + (larga - corta) * min(max(hablado - 0.6, 0) / 2.4, 1)
        else:
            meta = VOZ["pausa_punto_y_coma"]
        ultima = c * n
        if meta > actual:
            corte = c * n + n // 2
            trozos += [x[desde:corte], np.zeros(int((meta - actual) * sr), dtype=x.dtype)]
            desde = corte
    f = n // 2
    trozos.append(x[desde:])
    for k in range(0, len(trozos) - 2, 2):   # bordes suaves para que no haya clics
        trozos[k], trozos[k + 2] = trozos[k].copy(), trozos[k + 2].copy()
        trozos[k][-f:] *= np.linspace(1, 0, f)
        trozos[k + 2][:f] *= np.linspace(0, 1, f)
    return np.concatenate(trozos)


def grabar(texto: str):
    """Devuelve (audio listo, segundos de habla) de una oración."""
    import numpy as np
    from piper_tts import SynthesisConfig
    cfg = SynthesisConfig(length_scale=VOZ["velocidad"], noise_scale=VOZ["expresividad"],
                          noise_w_scale=VOZ["variacion_de_ritmo"])
    sr, partes, habla = _voz.config.sample_rate, [], 0.0
    for c in _voz.synthesize(texto, syn_config=cfg, include_alignments=True):
        x, comas, pos = c.audio_float_array, [], 0
        for f in c.phoneme_alignments or []:
            if f.phoneme in ",;:":
                comas.append((f.phoneme, pos, pos + int(f.num_samples)))
            pos += int(f.num_samples)
        habla += len(x) / sr
        x = respirar(x, comas, sr) if comas else x
        partes += [recortar(x, sr), np.zeros(int(0.3 * sr), dtype=np.float32)]
    return np.concatenate(partes[:-1]).astype(np.float32), habla


# ---------------------------------------------------------------- montaje

def masterizar(crudo: Path, salida: Path) -> None:
    """Limpia graves y deja el volumen estándar de podcast, sin aplastar la expresión de la voz."""
    base = "highpass=f=70,acompressor=threshold=-20dB:ratio=1.4:attack=15:release=220"
    med = subprocess.run(["ffmpeg", "-hide_banner", "-nostats", "-i", str(crudo), "-af", f"{base},ebur128",
                          "-f", "null", "-"], capture_output=True, text=True, check=True).stderr
    actual = float(re.findall(r"I:\s+(-?[\d.]+) LUFS", med)[-1])
    filtro = (f"{base},volume={VOZ['volumen_lufs'] - actual:.2f}dB,aresample=44100,"
              "alimiter=limit=0.8:attack=3:release=60:level=false")
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(crudo), "-af", filtro, "-ar", "44100", "-ac", "1",
                    "-b:a", "64k", str(salida)], check=True)


def main() -> None:
    warnings.filterwarnings("ignore")
    solo_revisar = "--revisar" in sys.argv
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    guion = Path(args[0])
    texto = guion.read_text(encoding="utf-8")
    lineas = [l.strip() for l in texto.splitlines() if l.strip()]
    if not revisar(lineas):
        sys.exit(2)
    if solo_revisar:
        print(f"Texto listo: {len(texto.split())} palabras.")
        return

    import numpy as np
    salida, modelo = Path(args[1]), args[2]
    config = modelo + ".json"
    sr = json.loads(Path(config).read_text(encoding="utf-8"))["audio"]["sample_rate"]
    textos, de_linea = [], []
    for i, l in enumerate(lineas):
        for o in oraciones(l):
            o = pronunciar(o)
            textos.append(o if o[-1] in ".?!…:" else o + ".")
            de_linea.append(i)

    with ProcessPoolExecutor(os.cpu_count(), initializer=iniciar, initargs=(modelo_alineado(modelo), config)) as ej:
        piezas = list(ej.map(grabar, textos))
        # Control de ritmo: a veces el motor estira o atropella una oración.
        ritmo = lambda i: piezas[i][1] / len(textos[i])
        largas = [i for i, t in enumerate(textos) if len(t) >= 40]
        normal = statistics.median(map(ritmo, largas)) if largas else 1
        desvio = lambda i: max(ritmo(i) / normal, normal / ritmo(i))
        regrabadas = set()
        for _ in range(REINTENTOS):
            malas = [i for i in largas if desvio(i) > LIMITE]
            if not malas:
                break
            regrabadas.update(malas)
            for i, nueva in zip(malas, ej.map(grabar, [textos[i] for i in malas])):
                previa, antes = piezas[i], desvio(i)
                piezas[i] = nueva
                if desvio(i) > antes:
                    piezas[i] = previa

    # Todas las oraciones al mismo volumen, y pausas según lo que viene después.
    nivel = lambda x: np.sqrt((x[np.abs(x) > 0.01] ** 2).mean()) if (np.abs(x) > 0.01).any() else 1.0
    objetivo = statistics.median(nivel(x) for x, _ in piezas)
    tira = []
    for n, (x, _) in enumerate(piezas):
        tira.append(x * np.clip(objetivo / nivel(x), 0.6, 1.6))
        if n + 1 == len(piezas):
            pausa = 0.6
        elif de_linea[n + 1] == de_linea[n]:
            corta, larga = VOZ["pausa_oracion"]
            pausa = corta + (larga - corta) * min(len(textos[n]) / 220, 1)
        elif es_titulo(lineas[de_linea[n]]):
            pausa = VOZ["pausa_despues_de_titulo"]
        elif es_titulo(lineas[de_linea[n + 1]]):
            pausa = VOZ["pausa_antes_de_seccion"]
        else:
            pausa = VOZ["pausa_parrafo"]
        tira.append(np.zeros(int(pausa * sr), dtype=np.float32))
    x = np.concatenate(tira)
    x = x / max(np.abs(x).max(), 1e-6) * 0.7

    import wave
    crudo = salida.with_suffix(".wav")
    with wave.open(str(crudo), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(sr)
        w.writeframes((x * 32767).astype("<i2").tobytes())
    masterizar(crudo, salida)
    crudo.unlink()
    dur = float(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0",
                                str(salida)], capture_output=True, text=True, check=True).stdout)
    print(f"{salida.name}: {len(set(de_linea))}/{len(lineas)} líneas, {len(piezas)} oraciones, "
          f"{len(texto.split())} palabras, {int(dur // 60)}:{int(dur % 60):02d}, "
          f"regrabadas {len(regrabadas)}, peor ritmo {max(map(desvio, largas), default=1):.2f}x")


if __name__ == "__main__":
    main()
