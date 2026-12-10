#!/usr/bin/env python3
"""Genera elevenlabs_bloques.txt y subtitulos_base.srt a partir de guion_en.md.

Uso:
    python scripts/preparar_guion.py episodios/ep01_curcuma
    python scripts/preparar_guion.py ruta/a/guion_en.md

Las salidas se escriben junto al guion. Si allí existe voz.mp3, los tiempos de
los subtítulos se reparten sobre su duración real; si no, se estiman.
"""

import argparse
import re
import shutil
import subprocess
import sys
import textwrap
from pathlib import Path

MAX_BLOQUE = 450          # caracteres por párrafo para ElevenLabs
ANCHO_SUBTITULO = 32      # caracteres por línea (letra grande)
LINEAS_SUBTITULO = 2
PALABRAS_POR_MINUTO = 140  # narración pausada
ANUNCIOS = (4 * 60 + 45, 8 * 60 + 15)

# Líneas completas que son indicaciones de producción, no narración.
ETIQUETAS_PRODUCCION = re.compile(
    r"^(visual|b-?roll|on[- ]screen( text)?|music|sfx|sound|image|clip|veo|"
    r"camera|transition|graphic|note|ad break)\b[^:]{0,20}:",
    re.IGNORECASE,
)
# Prefijos de locutor: se quita la etiqueta y se conserva el texto.
LOCUTOR = re.compile(r"^(narrator|voice ?over|vo|host)(\s*\([^)]*\))?\s*:\s*", re.IGNORECASE)
ABREVIATURAS = re.compile(r"\b(Dr|Mr|Mrs|Ms|St|vs|e\.g|i\.e|U\.S|approx)\.$", re.IGNORECASE)


def limpiar(markdown):
    """Devuelve la lista de párrafos narrados, sin acotaciones ni formato."""
    texto = markdown.replace("\r\n", "\n")
    texto = re.sub(r"\A---\n.*?\n---\n", "", texto, flags=re.DOTALL)  # front matter
    texto = re.sub(r"<!--.*?-->", "", texto, flags=re.DOTALL)
    texto = re.sub(r"```.*?```", "", texto, flags=re.DOTALL)
    texto = re.sub(r"!\[[^\]]*\]\([^)]*\)", "", texto)                # imágenes
    texto = re.sub(r"\[([^\]]*)\]\([^)]*\)", r"\1", texto)            # enlaces
    anterior = None
    while anterior != texto:                                          # [acotaciones], anidadas
        anterior = texto
        texto = re.sub(r"\[[^\[\]]*\]", "", texto)
    if "[" in texto or "]" in texto:
        sys.exit("ERROR: hay un corchete sin cerrar o sin abrir en el guion.")

    parrafos, actual = [], []

    def cerrar():
        if actual:
            parrafos.append(" ".join(actual))
            actual.clear()

    for linea in texto.split("\n"):
        linea = linea.strip()
        if not linea or linea.startswith(("#", ">", "|")) or re.fullmatch(r"[-*_=]{3,}", linea):
            cerrar()
            continue
        es_lista = re.match(r"^([-*+]|\d+[.)])\s+", linea)
        if es_lista:
            cerrar()
            linea = linea[es_lista.end():]
        linea = re.sub(r"(\*\*|__|\*|`|~~)", "", linea)
        linea = re.sub(r"(?<!\w)_|_(?!\w)", "", linea)
        if re.fullmatch(r"\(.*\)", linea) or ETIQUETAS_PRODUCCION.match(linea):
            cerrar()
            continue
        linea = LOCUTOR.sub("", linea)
        linea = re.sub(r"\s+", " ", linea).strip()
        linea = re.sub(r" ([,.;:!?])", r"\1", linea)
        if linea:
            actual.append(linea)
    cerrar()
    return parrafos


def oraciones(parrafo):
    resultado = []
    for trozo in re.split(r"(?<=[.!?…])\s+|(?<=[.!?…][\"”’])\s+", parrafo):
        if resultado and ABREVIATURAS.search(resultado[-1]):
            resultado[-1] += " " + trozo
        elif trozo:
            resultado.append(trozo)
    return resultado


def partir_larga(oracion, limite):
    """Parte una oración que excede el límite: primero en comas, luego en palabras."""
    if len(oracion) <= limite:
        return [oracion]
    piezas = []
    for clausula in re.split(r"(?<=[,;:—])\s+", oracion):
        piezas.extend(textwrap.wrap(clausula, limite, break_on_hyphens=False))
    return agrupar(piezas, limite)


def agrupar(piezas, limite):
    bloques = []
    for pieza in piezas:
        if bloques and len(bloques[-1]) + 1 + len(pieza) <= limite:
            bloques[-1] += " " + pieza
        else:
            bloques.append(pieza)
    return bloques


def bloques_elevenlabs(parrafos):
    bloques = []
    for parrafo in parrafos:
        piezas = [p for o in oraciones(parrafo) for p in partir_larga(o, MAX_BLOQUE)]
        bloques.extend(agrupar(piezas, MAX_BLOQUE))
    return bloques


def textos_subtitulos(parrafos):
    cues = []
    for parrafo in parrafos:
        for oracion in oraciones(parrafo):
            lineas = textwrap.wrap(oracion, ANCHO_SUBTITULO, break_on_hyphens=False)
            for i in range(0, len(lineas), LINEAS_SUBTITULO):
                cues.append("\n".join(lineas[i:i + LINEAS_SUBTITULO]))
    return cues


def duracion_audio(ruta):
    if not ruta.is_file() or not shutil.which("ffprobe"):
        return None
    r = subprocess.run(
        ["ffprobe", "-v", "error", "-show_entries", "format=duration",
         "-of", "default=nw=1:nk=1", str(ruta)],
        capture_output=True, text=True,
    )
    try:
        return float(r.stdout.strip())
    except ValueError:
        return None


def marca(segundos):
    ms = round(segundos * 1000)
    h, ms = divmod(ms, 3_600_000)
    m, ms = divmod(ms, 60_000)
    s, ms = divmod(ms, 1000)
    return f"{h:02}:{m:02}:{s:02},{ms:03}"


def generar_srt(cues, duracion):
    """Reparte la duración total en proporción a los caracteres de cada subtítulo."""
    total = sum(len(c) for c in cues)
    entradas, inicio = [], 0.0
    for n, cue in enumerate(cues, 1):
        fin = inicio + duracion * len(cue) / total
        entradas.append(f"{n}\n{marca(inicio)} --> {marca(fin)}\n{cue}\n")
        inicio = fin
    return "\n".join(entradas)


def reloj(segundos):
    return f"{int(segundos // 60)}:{int(segundos % 60):02}"


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("entrada", nargs="?", default="guion_en.md",
                        help="guion_en.md o la carpeta del episodio")
    entrada = Path(parser.parse_args().entrada)
    if entrada.is_dir():
        entrada = entrada / "guion_en.md"
    if not entrada.is_file():
        sys.exit(f"ERROR: no encuentro {entrada}")

    parrafos = limpiar(entrada.read_text(encoding="utf-8-sig"))
    if not parrafos:
        sys.exit("ERROR: el guion no contiene texto narrado.")

    carpeta = entrada.parent
    bloques = bloques_elevenlabs(parrafos)
    palabras = sum(len(p.split()) for p in parrafos)
    duracion = duracion_audio(carpeta / "voz.mp3")
    origen = "voz.mp3"
    if duracion is None:
        duracion = palabras / PALABRAS_POR_MINUTO * 60
        origen = f"estimada a {PALABRAS_POR_MINUTO} palabras/min"
    cues = textos_subtitulos(parrafos)

    (carpeta / "elevenlabs_bloques.txt").write_text("\n\n".join(bloques) + "\n", encoding="utf-8")
    (carpeta / "subtitulos_base.srt").write_text(generar_srt(cues, duracion), encoding="utf-8")

    print(f"elevenlabs_bloques.txt: {len(bloques)} bloques (máx. {max(map(len, bloques))} caracteres)")
    print(f"subtitulos_base.srt:    {len(cues)} subtítulos")
    print(f"Palabras: {palabras} | Duración {reloj(duracion)} ({origen})")
    if not 9 * 60 <= duracion <= 11 * 60:
        print("AVISO: la duración está fuera del rango de 9 a 11 minutos.")

    # Orientación: qué bloque suena en cada pausa de anuncio.
    total = sum(len(b) for b in bloques)
    for punto in ANUNCIOS:
        acumulado = 0.0
        for n, bloque in enumerate(bloques, 1):
            acumulado += duracion * len(bloque) / total
            if acumulado >= punto:
                print(f"Anuncio {reloj(punto)}: cae en el bloque {n} (termina hacia {reloj(acumulado)})")
                break


if __name__ == "__main__":
    main()
