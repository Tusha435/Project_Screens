"""Pick which paragraphs get a scene, and how each scene is revealed.

The idea is training wheels for imagination:

* Early in the story, pictures come often and appear instantly.
* As the reader goes on, pictures get rarer, and a scene stays blurred for a
  few seconds so the reader pictures it first ("delayed").
* Near the end, scenes stay hidden until the reader taps ("on_tap").
* The single strongest moments (``peaks``) always get a scene, wherever they are.
* Weak paragraphs (score below ``min_score``) never get one, even if budget is left:
  an empty frame is better than a pointless picture.
"""
from __future__ import annotations

from dataclasses import dataclass

from .scoring import SceneScore


@dataclass
class Plan:
    index: int
    selected: bool
    reveal: str  # "instant" | "delayed" | "on_tap" | "none"
    weight: float


def density(pos: float, start: float, end: float) -> float:
    """Target share of paragraphs with a picture at relative position 0..1."""
    return start + (end - start) * pos


def reveal_for(pos: float) -> str:
    if pos < 0.34:
        return "instant"
    if pos < 0.70:
        return "delayed"
    return "on_tap"


def plan_scenes(
    scores: list[SceneScore],
    start_density: float = 0.6,
    end_density: float = 0.2,
    min_gap: int = 0,
    peaks: int = 2,
    min_score: float = 0.2,
) -> list[Plan]:
    n = len(scores)
    if n == 0:
        return []
    pos = [i / max(n - 1, 1) for i in range(n)]
    budget = max(1, round(sum(density(p, start_density, end_density) for p in pos)))

    weights = [s.score * (0.5 + density(p, start_density, end_density)) for s, p in zip(scores, pos)]

    chosen: set[int] = set()
    # 1) the strongest moments always make it
    for s in sorted(scores, key=lambda s: s.score, reverse=True)[:peaks]:
        chosen.add(s.index)

    # 2) fill the rest of the budget by weight, keeping scenes apart
    for i in sorted(range(n), key=lambda i: weights[i], reverse=True):
        if len(chosen) >= budget:
            break
        if i in chosen or scores[i].score < min_score:
            continue
        if any(abs(i - j) <= min_gap for j in chosen):
            continue
        chosen.add(i)

    return [
        Plan(i, i in chosen, reveal_for(pos[i]) if i in chosen else "none", round(weights[i], 4))
        for i in range(n)
    ]
