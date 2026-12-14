"""Monta o MP4 a partir do episódio e da narração."""

from __future__ import annotations

import json
import subprocess
from pathlib import Path

from fazenda.audio import build_audio, probe_duration
from fazenda.draw import HEIGHT, WIDTH, compose
from fazenda.paths import EPISODES, OUTPUT


def list_episodes() -> list[Path]:
    return sorted(EPISODES.glob("*.json"))


def load_episode(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def segment_at(timeline: list[dict], second: float) -> dict:
    for item in timeline:
        if item["start"] <= second < item["start"] + item["duration"]:
            return item
    return timeline[-1]


def render_episode(episode: dict, on_progress=None) -> dict[str, Path]:
    work = OUTPUT / episode["id"]
    work.mkdir(parents=True, exist_ok=True)
    audio, timeline = build_audio(
        episode["lines"],
        episode["voice"],
        int(episode["repeats"]),
        work,
        rate=episode.get("rate", "-12%"),
        pitch=episode.get("pitch", "+8Hz"),
    )
    duration = probe_duration(audio)
    fps = 12
    frames = max(1, round(duration * fps))
    video = work / "video.mp4"
    thumbnail = work / "thumb.jpg"

    command = [
        "ffmpeg",
        "-y",
        "-f",
        "rawvideo",
        "-pix_fmt",
        "rgb24",
        "-s",
        f"{WIDTH}x{HEIGHT}",
        "-r",
        str(fps),
        "-i",
        "pipe:0",
        "-i",
        str(audio),
        "-c:v",
        "libx264",
        "-preset",
        "veryfast",
        "-crf",
        "20",
        "-pix_fmt",
        "yuv420p",
        "-c:a",
        "aac",
        "-shortest",
        "-movflags",
        "+faststart",
        str(video),
    ]
    log_path = work / "ffmpeg.log"
    log_file = log_path.open("w", encoding="utf-8")
    process = subprocess.Popen(command, stdin=subprocess.PIPE, stderr=log_file)
    assert process.stdin is not None
    saved_thumb = False
    try:
        for index in range(frames):
            second = index / fps
            item = segment_at(timeline, second)
            phase = (second - item["start"]) / max(item["duration"], 0.001)
            frame = compose(item["pose"], phase, item["text"])
            if not saved_thumb and phase > 0.25:
                frame.save(thumbnail, quality=90)
                saved_thumb = True
            process.stdin.write(frame.tobytes())
            if index % 60 == 0:
                print(f"quadro {index}/{frames}", flush=True)
                if on_progress:
                    on_progress(index, frames)
    finally:
        process.stdin.close()
        code = process.wait()
        log_file.close()
    if code != 0:
        error = log_path.read_text(encoding="utf-8", errors="replace")
        raise RuntimeError(error[-2000:])
    if not saved_thumb:
        compose(episode["lines"][0].get("cena") or "manha", 0.2, episode["lines"][0]["text"]).save(thumbnail, quality=90)
    return {"video": video, "thumbnail": thumbnail, "audio": audio}
