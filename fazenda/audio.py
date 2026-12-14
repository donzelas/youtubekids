"""Narração e melodia simples, sem áudio de terceiros."""

from __future__ import annotations

import array
import asyncio
import math
import subprocess
import wave
from pathlib import Path

import edge_tts


def _run(cmd: list[str]) -> None:
    subprocess.run(cmd, check=True, capture_output=True)


def probe_duration(path: Path) -> float:
    result = subprocess.run(
        [
            "ffprobe",
            "-v",
            "error",
            "-show_entries",
            "format=duration",
            "-of",
            "default=noprint_wrappers=1:nokey=1",
            str(path),
        ],
        check=True,
        capture_output=True,
        text=True,
    )
    return float(result.stdout.strip())


async def _speak(text: str, voice: str, path: Path, rate: str, pitch: str) -> None:
    communicate = edge_tts.Communicate(text, voice, rate=rate, pitch=pitch)
    await communicate.save(str(path))


def _melody_loop(path: Path, bpm: float = 104) -> None:
    sample_rate = 22050
    beat = 60 / bpm
    beats = 4
    total = int(sample_rate * beat * beats)
    notes = [261.63, 329.63, 392.00, 523.25]
    samples = array.array("h")
    for i in range(total):
        t = i / sample_rate
        beat_index = min(int(t / beat), beats - 1)
        local = t - beat_index * beat
        note = notes[beat_index]
        env = math.exp(-local * 5.5)
        sample = math.sin(2 * math.pi * note * t) * env * 0.35
        sample += math.sin(2 * math.pi * note * 2 * t) * env * 0.08
        if beat_index % 4 == 0:
            sample += math.sin(2 * math.pi * 130.81 * t) * math.exp(-local * 3) * 0.2
        samples.append(int(max(-1, min(1, sample)) * 28000))
    with wave.open(str(path), "w") as handle:
        handle.setnchannels(1)
        handle.setsampwidth(2)
        handle.setframerate(sample_rate)
        handle.writeframes(samples.tobytes())


DURACAO_MINIMA = 120
DURACAO_MAXIMA = 300


def _plano(falas: list[float]) -> tuple[float, int]:
    """Escolhe quantos segundos cada cena fica e quantas vezes a história entra."""

    def uma_vez(segundos: float) -> float:
        return sum(max(fala, segundos) for fala in falas)

    for segundos in (20, 18, 16, 14, 12, 10, 8):
        total = uma_vez(segundos)
        if DURACAO_MINIMA <= total <= DURACAO_MAXIMA:
            return segundos, 1
    if uma_vez(20) >= DURACAO_MINIMA:
        return 0, 1
    segundos = 20
    vezes = 1
    while True:
        proxima = (vezes + 1) * uma_vez(segundos) + vezes * 4
        if proxima > DURACAO_MAXIMA:
            break
        vezes += 1
        if vezes * uma_vez(segundos) + (vezes - 1) * 4 >= DURACAO_MINIMA:
            break
    return segundos, vezes


def _wav(origem: Path, destino: Path, segundos: float) -> None:
    _run(
        [
            "ffmpeg",
            "-y",
            "-i",
            str(origem),
            "-af",
            f"apad=whole_dur={max(0.2, segundos):.2f}",
            "-ac",
            "1",
            "-ar",
            "24000",
            "-c:a",
            "pcm_s16le",
            str(destino),
        ]
    )


def _silencio(destino: Path, segundos: float) -> None:
    _run(
        [
            "ffmpeg",
            "-y",
            "-f",
            "lavfi",
            "-i",
            "anullsrc=channel_layout=mono:sample_rate=24000",
            "-t",
            f"{max(0.2, segundos):.2f}",
            "-c:a",
            "pcm_s16le",
            str(destino),
        ]
    )


def _audio_do_roteiro(
    lines: list[dict],
    voice: str,
    work: Path,
    rate: str,
    pitch: str,
) -> tuple[Path, list[dict]]:
    """Fala o texto na ordem escrita e segura cada cena pelo tempo do roteiro."""
    work.mkdir(parents=True, exist_ok=True)
    textos: list[str] = []
    for line in lines:
        texto = (line.get("text") or "").strip()
        if texto and texto not in textos:
            textos.append(texto)

    async def todas() -> None:
        await asyncio.gather(
            *[_speak(texto, voice, work / f"voz-{indice}.mp3", rate, pitch) for indice, texto in enumerate(textos)]
        )

    if textos:
        asyncio.run(todas())
    duracao_fala = {
        texto: probe_duration(work / f"voz-{indice}.mp3") for indice, texto in enumerate(textos)
    }
    arquivo_fala = {texto: work / f"voz-{indice}.mp3" for indice, texto in enumerate(textos)}

    grupos: dict[int, list[int]] = {}
    for indice, line in enumerate(lines):
        grupos.setdefault(int(line.get("cena_id") or indice), []).append(indice)

    planos: list[dict] = []
    for indices in grupos.values():
        alvo = float(lines[indices[0]].get("cena_segundos") or 0)
        partes = []
        for indice in indices:
            line = lines[indice]
            texto = (line.get("text") or "").strip()
            if texto:
                partes.append({"fala": duracao_fala[texto], "origem": arquivo_fala[texto], "line": line})
            else:
                partes.append({"mudo": float(line.get("pausa") or 2), "line": line})
        ocupado = sum(parte.get("mudo") or parte["fala"] for parte in partes)
        sobra = max(0.0, alvo - ocupado)
        faladas = [parte for parte in partes if "fala" in parte]
        extra = sobra / len(faladas) if faladas else 0
        if not faladas and sobra:
            partes.append({"mudo": sobra, "line": lines[indices[-1]]})
        for parte in partes:
            if "mudo" in parte:
                planos.append(parte)
            else:
                parte["segundos"] = parte["fala"] + 0.35 + extra
                planos.append(parte)

    timeline: list[dict] = []
    concat = work / "lista.txt"
    cursor = 0.0
    with concat.open("w", encoding="utf-8") as handle:
        for indice, parte in enumerate(planos):
            destino = work / f"trecho-{indice:03d}.wav"
            line = parte["line"]
            if "mudo" in parte:
                _silencio(destino, parte["mudo"])
                duracao = parte["mudo"]
                texto = line.get("legenda") or ""
            else:
                _wav(parte["origem"], destino, parte["segundos"])
                duracao = probe_duration(destino)
                texto = line.get("text") or ""
            handle.write(f"file '{destino.as_posix()}'\n")
            timeline.append(
                {
                    "text": texto,
                    "pose": line.get("cena") or line.get("pose") or "manha",
                    "start": cursor,
                    "duration": duracao,
                }
            )
            cursor += duracao

    return _misturar(work, concat), timeline


def build_audio(
    lines: list[dict],
    voice: str,
    repeats: int,
    work: Path,
    rate: str = "-12%",
    pitch: str = "+8Hz",
) -> tuple[Path, list[dict]]:
    if any(line.get("cena_id") for line in lines):
        return _audio_do_roteiro(lines, voice, work, rate, pitch)
    del repeats
    work.mkdir(parents=True, exist_ok=True)
    spoken: dict[str, Path] = {}
    unique = []
    for line in lines:
        if line["text"] not in spoken:
            unique.append(line["text"])

    async def all_lines() -> None:
        await asyncio.gather(
            *[
                _speak(text, voice, work / f"voz-{index}.mp3", rate, pitch)
                for index, text in enumerate(unique)
            ]
        )

    asyncio.run(all_lines())
    duracoes = [probe_duration(work / f"voz-{index}.mp3") for index in range(len(unique))]
    segundos, vezes = _plano(duracoes)
    for index, text in enumerate(unique):
        source = work / f"voz-{index}.mp3"
        padded = work / f"voz-{index}.wav"
        _run(
            [
                "ffmpeg",
                "-y",
                "-i",
                str(source),
                "-af",
                f"apad=whole_dur={max(segundos, duracoes[index] + 0.6):.2f}",
                "-ac",
                "1",
                "-ar",
                "24000",
                "-c:a",
                "pcm_s16le",
                str(padded),
            ]
        )
        spoken[text] = padded

    pausa = work / "pausa.wav"
    _run(
        [
            "ffmpeg",
            "-y",
            "-f",
            "lavfi",
            "-i",
            "anullsrc=channel_layout=mono:sample_rate=24000",
            "-t",
            "4",
            "-c:a",
            "pcm_s16le",
            str(pausa),
        ]
    )

    timeline: list[dict] = []
    concat = work / "lista.txt"
    cursor = 0.0
    with concat.open("w", encoding="utf-8") as handle:
        for vez in range(vezes):
            for line in lines:
                path = spoken[line["text"]]
                duration = probe_duration(path)
                handle.write(f"file '{path.as_posix()}'\n")
                timeline.append(
                    {
                        "text": line["text"],
                        "pose": line.get("cena") or line.get("pose") or "manha",
                        "start": cursor,
                        "duration": duration,
                    }
                )
                cursor += duration
            if vez < vezes - 1:
                handle.write(f"file '{pausa.as_posix()}'\n")
                timeline.append(
                    {
                        "text": "De novo",
                        "pose": "manha",
                        "start": cursor,
                        "duration": 4,
                    }
                )
                cursor += 4

    return _misturar(work, concat), timeline


def _misturar(work: Path, concat: Path) -> Path:
    voice_wav = work / "voz.wav"
    _run(
        [
            "ffmpeg",
            "-y",
            "-f",
            "concat",
            "-safe",
            "0",
            "-i",
            str(concat),
            "-c",
            "copy",
            str(voice_wav),
        ]
    )
    duration = probe_duration(voice_wav)
    loop = work / "melodia.wav"
    _melody_loop(loop)
    mixed = work / "audio.m4a"
    _run(
        [
            "ffmpeg",
            "-y",
            "-i",
            str(voice_wav),
            "-stream_loop",
            "-1",
            "-i",
            str(loop),
            "-filter_complex",
            "[1:a]volume=0.08[m];[0:a][m]amix=inputs=2:duration=first:dropout_transition=0",
            "-t",
            f"{duration:.3f}",
            "-c:a",
            "aac",
            "-b:a",
            "160k",
            str(mixed),
        ]
    )
    return mixed
