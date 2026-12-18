"""Turn a chosen paragraph into an image prompt.

Characters are described once in the story's front matter and pasted into
every prompt where they appear, so the same person looks the same in every
scene (the consistency problem from cut-and-paste pipelines).
"""
from __future__ import annotations

from .scoring import SceneScore
from .story import Story


def build_prompt(story: Story, para_text: str, score: SceneScore) -> str:
    cast = [
        f"{name}: {desc}"
        for name, desc in story.characters.items()
        if name.lower() in para_text.lower() or name.lower() in score.focus.lower()
    ]
    parts = [
        f"Scene: {score.focus}",
        f"Setting: {story.title}, {story.era}." if story.era else "",
        ("Characters - " + "; ".join(cast)) if cast else "",
        f"Style: {story.style}" if story.style else "",
        f"Rules: {story.safety}" if story.safety else "",
        "No text, captions or watermarks in the image.",
    ]
    return "\n".join(p for p in parts if p)
