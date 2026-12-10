#!/usr/bin/env python3
"""Une imágenes y clips numerados con voz.mp3 y exporta corte_base.mp4 (1080p).

Uso:
    python scripts/pre_ensamble.py episodios/ep01_curcuma

Lee episodios/ep01_curcuma/assets (01.png, 02.png, 03.mp4, ...) y voz.mp3
(en la carpeta del episodio o dentro de assets).

Los clips duran lo que dura cada archivo; el tiempo restante de la voz se
reparte en partes iguales entre las imágenes, que reciben un zoom lento
(Ken Burns) alternando acercamiento y alejamiento.

Codificación solo por CPU (libx264).
"""

import argparse
import math
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ANCHO, ALTO, FPS = 1920, 1080, 30
SOBREMUESTREO = 3   # se amplía la imagen antes del zoom para evitar temblor
ZOOM = 0.08         # 8 % de recorrido por imagen
MAX_CLIPS = 5
CODEC = ["-c:v", "libx264", "-preset", "fast", "-crf", "20", "-pix_fmt", "yuv420p"]
COLOR = "setparams=color_primaries=bt709:color_trc=bt709:colorspace=bt709:range=tv"
EXT_IMAGEN = {".png", ".jpg", ".jpeg"}
EXT_CLIP = {".mp4"}


def ejecutar(args, **kw):
    r = subprocess.run(args, capture_output=True, text=True, encoding="utf-8", errors="replace", **kw)
    if r.returncode != 0:
        sys.exit(f"ERROR de {args[0]}:\n{r.stderr.strip()[-3000:]}")
    return r.stdout


def duracion(ruta, flujo=None):
    """Duración en segundos del archivo (o de su flujo de video si flujo='v:0')."""
    if flujo:
        salida = ejecutar(["ffprobe", "-v", "error", "-select_streams", flujo,
                           "-show_entries", "stream=duration", "-of", "default=nw=1:nk=1", str(ruta)]).strip()
        if salida and salida != "N/A":
            return float(salida)
    return float(ejecutar(["ffprobe", "-v", "error", "-show_entries", "format=duration",
                           "-of", "default=nw=1:nk=1", str(ruta)]).strip())


def buscar_recursos(assets):
    encontrados = {}
    for ruta in assets.iterdir():
        m = re.fullmatch(r"(\d+)", ruta.stem)
        if not ruta.is_file() or not m or ruta.suffix.lower() not in EXT_IMAGEN | EXT_CLIP:
            continue
        numero = int(m.group(1))
        if numero in encontrados:
            sys.exit(f"ERROR: número repetido: {encontrados[numero].name} y {ruta.name}")
        encontrados[numero] = ruta
    return [encontrados[n] for n in sorted(encontrados)]


def repartir(recursos, total_frames):
    """Devuelve los fotogramas de cada recurso; suman exactamente total_frames
    (salvo que solo haya clips más largos que la voz, que se recortan al final)."""
    clips = {r: max(1, round(duracion(r, "v:0") * FPS)) for r in recursos if r.suffix.lower() in EXT_CLIP}
    imagenes = [r for r in recursos if r not in clips]
    libres = total_frames - sum(clips.values())

    if imagenes:
        if libres < len(imagenes) * FPS:
            sys.exit("ERROR: los clips ocupan casi toda la voz; no queda al menos 1 s por imagen.")
        base, resto = divmod(libres, len(imagenes))
        por_imagen = {r: base + (1 if i < resto else 0) for i, r in enumerate(imagenes)}
    else:
        if libres > 0:
            sys.exit("ERROR: solo hay clips y no cubren la duración de la voz. Añade imágenes.")
        por_imagen = {}
    return [(r, clips.get(r) or por_imagen[r]) for r in recursos]


def render_imagen(ruta, frames, acercar, salida):
    grande_w, grande_h = ANCHO * SOBREMUESTREO, ALTO * SOBREMUESTREO
    avance = f"on/{max(frames - 1, 1)}"
    z = f"1+{ZOOM}*{avance}" if acercar else f"1+{ZOOM}*(1-{avance})"
    filtro = (
        f"scale={grande_w}:{grande_h}:force_original_aspect_ratio=increase:"
        f"out_color_matrix=bt709:out_range=tv,format=yuv444p,crop={grande_w}:{grande_h},"
        f"zoompan=z='{z}':x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':"
        f"d={frames}:s={ANCHO}x{ALTO}:fps={FPS},setsar=1,format=yuv420p,{COLOR}"
    )
    ejecutar(["ffmpeg", "-y", "-v", "error", "-i", str(ruta), "-vf", filtro,
              "-frames:v", str(frames), "-an", *CODEC, str(salida)])


def render_clip(ruta, frames, salida):
    # Se descarta el audio del clip: la única pista sonora es voz.mp3.
    filtro = (
        f"scale={ANCHO}:{ALTO}:force_original_aspect_ratio=increase,crop={ANCHO}:{ALTO},"
        f"fps={FPS},tpad=stop_mode=clone:stop_duration=1,setsar=1,format=yuv420p,{COLOR}"
    )
    ejecutar(["ffmpeg", "-y", "-v", "error", "-i", str(ruta), "-vf", filtro,
              "-frames:v", str(frames), "-an", *CODEC, str(salida)])


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("carpeta", nargs="?", default=".",
                        help="carpeta del episodio (o su carpeta assets)")
    carpeta = Path(parser.parse_args().carpeta).resolve()

    for programa in ("ffmpeg", "ffprobe"):
        if not shutil.which(programa):
            sys.exit(f"ERROR: {programa} no está en el PATH.")

    episodio = carpeta.parent if carpeta.name.lower() == "assets" else carpeta
    assets = episodio / "assets"
    if not assets.is_dir():
        sys.exit(f"ERROR: no existe {assets}")
    voz = next((v for v in (episodio / "voz.mp3", assets / "voz.mp3") if v.is_file()), None)
    if voz is None:
        sys.exit(f"ERROR: falta voz.mp3 en {episodio} o en {assets}")

    recursos = buscar_recursos(assets)
    if not recursos:
        sys.exit(f"ERROR: no hay archivos numerados (01.png, 03.mp4, ...) en {assets}")

    segundos = duracion(voz)
    total_frames = math.ceil(segundos * FPS)
    plan = repartir(recursos, total_frames)

    n_clips = sum(r.suffix.lower() in EXT_CLIP for r in recursos)
    if n_clips > MAX_CLIPS:
        print(f"AVISO: hay {n_clips} clips; la regla del canal permite como máximo {MAX_CLIPS}.")
    if not 9 * 60 <= segundos <= 11 * 60:
        print(f"AVISO: la voz dura {segundos / 60:.1f} min (objetivo: 9 a 11).")

    destino = episodio / "corte_base.mp4"
    with tempfile.TemporaryDirectory(prefix="ensamble_", dir=episodio) as tmp:
        tmp = Path(tmp)
        lista, imagenes_vistas = [], 0
        for i, (ruta, frames) in enumerate(plan, 1):
            print(f"[{i}/{len(plan)}] {ruta.name}  {frames / FPS:.1f} s", flush=True)
            segmento = tmp / f"seg_{i:04}.mp4"
            if ruta.suffix.lower() in EXT_CLIP:
                render_clip(ruta, frames, segmento)
            else:
                render_imagen(ruta, frames, imagenes_vistas % 2 == 0, segmento)
                imagenes_vistas += 1
            lista.append(f"file '{segmento.name}'")

        (tmp / "lista.txt").write_text("\n".join(lista) + "\n", encoding="utf-8")
        print("Uniendo segmentos y añadiendo la voz...", flush=True)
        # El video ya está codificado con libx264: aquí solo se copia.
        ejecutar(["ffmpeg", "-y", "-v", "error", "-f", "concat", "-safe", "0", "-i", "lista.txt",
                  "-i", str(voz), "-map", "0:v:0", "-map", "1:a:0", "-c:v", "copy",
                  "-c:a", "aac", "-b:a", "192k", "-ar", "48000", "-t", f"{total_frames / FPS:.3f}",
                  "-movflags", "+faststart", "final.mp4"], cwd=tmp)
        (tmp / "final.mp4").replace(destino)

    print(f"Listo: {destino}  ({duracion(destino):.1f} s)")


if __name__ == "__main__":
    main()
