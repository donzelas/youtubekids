"""Corta um trecho em pé a partir do episódio deitado."""

from __future__ import annotations

import subprocess
from pathlib import Path


def criar_short(origem: Path, destino: Path) -> None:
    destino.parent.mkdir(parents=True, exist_ok=True)
    comando = [
        "ffmpeg",
        "-y",
        "-ss",
        "18",
        "-t",
        "45",
        "-i",
        str(origem),
        "-vf",
        "crop=608:1080:656:0,scale=1080:1920",
        "-c:v",
        "libx264",
        "-preset",
        "veryfast",
        "-crf",
        "20",
        "-c:a",
        "aac",
        "-movflags",
        "+faststart",
        str(destino),
    ]
    resultado = subprocess.run(comando, capture_output=True, text=True)
    if resultado.returncode != 0:
        raise RuntimeError((resultado.stderr or "Falha ao criar o Short.")[-2000:])
