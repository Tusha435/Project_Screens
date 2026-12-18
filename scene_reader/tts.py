"""Narration voice: Kokoro (open-weight, Apache-2.0), running locally on CPU.

The model files (~350 MB) are fetched once from the kokoro-onnx GitHub release
into ~/.cache/scene_reader/kokoro (or $KOKORO_DIR).
"""
from __future__ import annotations

import hashlib
import os
import re
import urllib.request
from pathlib import Path

import numpy as np

RELEASE = "https://github.com/thewh1teagle/kokoro-onnx/releases/download/model-files-v1.0/"
FILES = ["kokoro-v1.0.onnx", "voices-v1.0.bin"]
SR = 24000

# say chess things the way a person would
SPOKEN = [
    (re.compile(r"\b([a-h])([1-8])\b"), lambda m: f"{m.group(1).upper()} {m.group(2)}"),
    (re.compile(r"Caro-Kann"), lambda m: "Caro-Kahn"),
    (re.compile(r"\.\.\."), lambda m: ", "),
]


def spoken(text: str) -> str:
    text = " ".join(text.split())
    for pat, rep in SPOKEN:
        text = pat.sub(rep, text)
    return text


def model_dir() -> Path:
    d = Path(os.environ.get("KOKORO_DIR", Path.home() / ".cache" / "scene_reader" / "kokoro"))
    d.mkdir(parents=True, exist_ok=True)
    for f in FILES:
        p = d / f
        if not p.exists():
            print(f"[tts] downloading {f} ...")
            tmp = p.with_suffix(".part")
            urllib.request.urlretrieve(RELEASE + f, tmp)
            tmp.rename(p)
    return d


class Narrator:
    def __init__(self, voice: str = "af_heart", speed: float = 0.94, cache: Path | None = None):
        from kokoro_onnx import Kokoro

        d = model_dir()
        self.k = Kokoro(str(d / FILES[0]), str(d / FILES[1]))
        self.voice, self.speed = voice, speed
        self.cache = cache

    def say(self, text: str) -> np.ndarray:
        line = spoken(text)
        key = hashlib.sha1(f"{self.voice}|{self.speed}|{line}".encode()).hexdigest()[:16]
        if self.cache:
            hit = self.cache / f"{key}.npy"
            if hit.exists():
                return np.load(hit)
        # speak sentence by sentence with small natural pauses: smoother prosody on long lines
        parts = [p for p in re.split(r"(?<=[.?!])\s+", line) if p.strip()]
        chunks = []
        for i, p in enumerate(parts):
            audio, sr = self.k.create(p, voice=self.voice, speed=self.speed, lang="en-us")
            assert sr == SR
            chunks.append(audio.astype(np.float32))
            if i < len(parts) - 1:
                gap = 0.42 if p.endswith(("?", "...")) else 0.3
                chunks.append(np.zeros(int(SR * gap), np.float32))
        out = np.concatenate(chunks)
        if self.cache:
            self.cache.mkdir(parents=True, exist_ok=True)
            np.save(self.cache / f"{key}.npy", out)
        return out
