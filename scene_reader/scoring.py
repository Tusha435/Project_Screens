"""Decide how much each paragraph deserves a picture.

Two scorers share one output shape:

* ``HeuristicScorer`` - offline, no API key. Counts concrete, visual language
  (places, bodies, objects, light, movement, dramatic turns) and penalises
  abstract talk (arguments, opinions, summaries).
* ``LLMScorer`` - asks Claude to rate each paragraph for visual strength and
  story importance, and to write a short scene title. Falls back to the
  heuristic if no key or the call fails.

Every scorer returns a ``SceneScore`` per paragraph with ``visual`` and
``importance`` in 0..1. ``score`` blends the two.
"""
from __future__ import annotations

import json
import os
import re
from dataclasses import dataclass, field

from .story import Paragraph, Story

# --- lexicons -----------------------------------------------------------------

VISUAL = {
    # places and staging
    "hall", "stage", "table", "studio", "room", "lab", "floor", "screen", "lights",
    "light", "crowd", "audience", "fans", "convention", "center", "cabinets",
    "cabinet", "terminal", "board", "clock", "piece", "pieces", "knight", "wooden",
    "night", "morning", "window", "street", "sky", "hills", "door", "museum",
    # bodies and gestures
    "hands", "hand", "eyes", "face", "stared", "stood", "sat", "walked", "threw",
    "leaned", "watched", "looked", "feet", "standing", "packed",
    # motion / sound
    "humming", "blinking", "glowing", "moved", "placed", "typed", "ran",
}

DRAMA = {
    "resigned", "won", "lost", "beaten", "beat", "shattered", "sacrifice", "gone",
    "walked out", "stood up", "first time", "turns", "refused", "demanded",
    "accused", "glitch", "bait", "closing in", "front-page", "on their feet",
}

ABSTRACT = {
    "question", "argument", "agreed", "seemed", "wrote", "said", "suggested",
    "commentators", "judgement", "uniqueness", "story", "truth", "unfair",
    "doubt", "nickname", "nicknamed", "reports", "analysts", "today",
}

DATE_RE = re.compile(
    r"\b(January|February|March|April|May|June|July|August|September|October|"
    r"November|December)\s+\d{1,2},\s+\d{4}\b"
)
WORD_RE = re.compile(r"[a-zA-Z'-]+")


@dataclass
class SceneScore:
    index: int
    visual: float
    importance: float
    title: str = ""
    focus: str = ""  # the most picture-able sentence
    reasons: list[str] = field(default_factory=list)

    @property
    def score(self) -> float:
        return round(0.5 * self.visual + 0.5 * self.importance, 4)


def _hits(text: str, vocab: set[str]) -> list[str]:
    low = text.lower()
    words = set(WORD_RE.findall(low))
    found = [w for w in vocab if (" " in w and w in low) or w in words]
    return sorted(found)


def _sentence_visual(sentence: str) -> int:
    return len(_hits(sentence, VISUAL)) + 2 * len(_hits(sentence, DRAMA))


def _auto_title(p: Paragraph) -> str:
    m = DATE_RE.search(p.text)
    if m:
        rest = p.text[m.end():].lstrip(". ").split(".")[0]
        return f"{m.group(0)} \u2014 {rest[:48].rstrip(', ')}"
    first = p.sentences[0] if p.sentences else p.text
    words = first.split()
    return " ".join(words[:8]).rstrip(",.;:") + ("\u2026" if len(words) > 8 else "")


class HeuristicScorer:
    name = "heuristic"

    def score(self, story: Story) -> list[SceneScore]:
        raw = []
        for p in story.paragraphs:
            n = max(len(WORD_RE.findall(p.text)), 1)
            vis = _hits(p.text, VISUAL)
            drama = _hits(p.text, DRAMA)
            abstract = _hits(p.text, ABSTRACT)
            dated = bool(DATE_RE.search(p.text))
            chars = [c for c in story.characters if c.lower() in p.text.lower()]

            visual = (len(vis) * 1.0 + (2.0 if dated else 0) - len(abstract) * 0.8) / (n ** 0.5)
            importance = len(drama) * 1.0 + (1.5 if dated else 0) + 0.3 * len(chars)

            focus = max(p.sentences, key=_sentence_visual) if p.sentences else p.text
            reasons = (
                [f"visual: {', '.join(vis[:6])}"] if vis else []
            ) + ([f"turning point: {', '.join(drama[:4])}"] if drama else []) + (
                ["dated scene"] if dated else []
            ) + ([f"abstract: {', '.join(abstract[:4])}"] if abstract else [])
            raw.append((p, visual, importance, focus, reasons))

        def norm(vals):
            lo, hi = min(vals), max(vals)
            return [0.0 if hi == lo else (v - lo) / (hi - lo) for v in vals]

        vis_n = norm([r[1] for r in raw])
        imp_n = norm([r[2] for r in raw])
        return [
            SceneScore(p.index, round(v, 4), round(i, 4), _auto_title(p), focus, reasons)
            for (p, _, _, focus, reasons), v, i in zip(raw, vis_n, imp_n)
        ]


LLM_PROMPT = """You are choosing illustrations for a reading app. The app shows a picture
only at the moments that matter, so the reader's own imagination does the rest.

For EVERY paragraph below, return a JSON list with one object per paragraph:
  {{"index": <int>, "visual": <0..1 how concretely it can be pictured>,
    "importance": <0..1 how much the story turns on this moment>,
    "title": "<scene title, max 8 words>",
    "focus": "<one sentence describing the single frame to draw>"}}
Abstract reflection, opinions and summaries score low on "visual".
Reply with the JSON list only.

Story: {title}

{paragraphs}
"""


class LLMScorer:
    name = "llm"

    def __init__(self, model: str | None = None):
        self.model = model or os.environ.get("SCENE_READER_MODEL", "claude-sonnet-5-5")

    def score(self, story: Story) -> list[SceneScore]:
        fallback = HeuristicScorer().score(story)
        if not os.environ.get("ANTHROPIC_API_KEY"):
            print("[scorer] ANTHROPIC_API_KEY not set - using heuristic scorer")
            return fallback
        try:
            import anthropic

            text = "\n\n".join(f"[{p.index}] {p.text}" for p in story.paragraphs)
            msg = anthropic.Anthropic().messages.create(
                model=self.model,
                max_tokens=4000,
                messages=[{"role": "user", "content": LLM_PROMPT.format(title=story.title, paragraphs=text)}],
            )
            reply = "".join(b.text for b in msg.content if getattr(b, "type", "") == "text")
            items = json.loads(reply[reply.index("["): reply.rindex("]") + 1])
            by_idx = {int(it["index"]): it for it in items}
        except Exception as exc:  # network, parsing, missing package...
            print(f"[scorer] LLM scoring failed ({exc}); using heuristic scorer")
            return fallback

        out = []
        for h in fallback:
            it = by_idx.get(h.index)
            if not it:
                out.append(h)
                continue
            out.append(SceneScore(
                h.index,
                float(it.get("visual", h.visual)),
                float(it.get("importance", h.importance)),
                it.get("title") or h.title,
                it.get("focus") or h.focus,
                ["scored by LLM"],
            ))
        return out


def get_scorer(name: str):
    return {"heuristic": HeuristicScorer, "llm": LLMScorer}[name]()
