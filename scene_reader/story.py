"""Load a story file: YAML front matter + paragraphs separated by blank lines."""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from pathlib import Path

import yaml


@dataclass
class Paragraph:
    index: int
    text: str

    @property
    def sentences(self) -> list[str]:
        parts = re.split(r"(?<=[.!?])\s+(?=[A-Z0-9\"'])", self.text.strip())
        return [p.strip() for p in parts if p.strip()]


@dataclass
class Story:
    title: str
    subtitle: str = ""
    era: str = ""
    style: str = ""
    safety: str = ""
    characters: dict[str, str] = field(default_factory=dict)
    paragraphs: list[Paragraph] = field(default_factory=list)


def load_story(path: str | Path) -> Story:
    raw = Path(path).read_text(encoding="utf-8")
    meta: dict = {}
    body = raw
    if raw.startswith("---"):
        _, front, body = raw.split("---", 2)
        meta = yaml.safe_load(front) or {}

    blocks = [b.strip() for b in re.split(r"\n\s*\n", body) if b.strip()]
    paragraphs = [Paragraph(i, " ".join(b.split())) for i, b in enumerate(blocks)]

    return Story(
        title=meta.get("title", Path(path).stem),
        subtitle=meta.get("subtitle", ""),
        era=str(meta.get("era", "")),
        style=" ".join(str(meta.get("style", "")).split()),
        safety=" ".join(str(meta.get("safety", "")).split()),
        characters=meta.get("characters", {}) or {},
        paragraphs=paragraphs,
    )
