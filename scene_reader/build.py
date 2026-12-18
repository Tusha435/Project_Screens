"""Build a readable site from a story file.

    python -m scene_reader build stories/deep_blue.md --out docs
"""
from __future__ import annotations

import argparse
import json
import shutil
from pathlib import Path

from .images import BACKENDS, render
from .prompts import build_prompt
from .scoring import get_scorer
from .selection import plan_scenes
from .story import load_story

WEB = Path(__file__).resolve().parent.parent / "web"


def build(story_path: str, out: str, backend: str = "storyboard", scorer: str = "heuristic",
          start_density: float = 0.6, end_density: float = 0.2, min_gap: int = 0,
          peaks: int = 2, min_score: float = 0.2) -> dict:
    story = load_story(story_path)
    scores = get_scorer(scorer).score(story)
    plans = plan_scenes(scores, start_density, end_density, min_gap, peaks, min_score)

    out_dir = Path(out)
    (out_dir / "scenes").mkdir(parents=True, exist_ok=True)

    paragraphs = []
    for p, s, plan in zip(story.paragraphs, scores, plans):
        entry = {
            "index": p.index,
            "text": p.text,
            "score": s.score,
            "visual": s.visual,
            "importance": s.importance,
            "reasons": s.reasons,
            "scene": None,
        }
        if plan.selected:
            scene = {"title": s.title, "focus": s.focus, "text": p.text,
                     "prompt": build_prompt(story, p.text, s), "reveal": plan.reveal}
            ext = "png"
            img = render(backend, scene, out_dir / "scenes" / f"{p.index:02d}.{ext}", seed=p.index)
            scene["image"] = f"scenes/{img.name}"
            scene.pop("text")
            entry["scene"] = scene
            print(f"  scene {p.index:02d} [{plan.reveal:8s}] {s.score:.2f}  {s.title}")
        paragraphs.append(entry)

    data = {
        "title": story.title, "subtitle": story.subtitle, "era": story.era,
        "backend": backend, "scorer": scorer, "paragraphs": paragraphs,
    }
    (out_dir / "story.json").write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")
    # also inline the data so index.html works when opened straight from disk
    (out_dir / "story.js").write_text("window.STORY = " + json.dumps(data, ensure_ascii=False) + ";\n",
                                      encoding="utf-8")
    shutil.copy(WEB / "index.html", out_dir / "index.html")
    n = sum(1 for p in paragraphs if p["scene"])
    print(f"Built {out_dir}/index.html - {n} scenes for {len(paragraphs)} paragraphs")
    return data


def main(argv=None):
    ap = argparse.ArgumentParser(prog="scene_reader", description=__doc__)
    sub = ap.add_subparsers(dest="cmd", required=True)
    b = sub.add_parser("build", help="score a story, pick scenes, render images, write the reader")
    b.add_argument("story")
    b.add_argument("--out", default="docs")
    b.add_argument("--backend", choices=sorted(BACKENDS), default="storyboard")
    b.add_argument("--scorer", choices=["heuristic", "llm"], default="heuristic")
    b.add_argument("--start-density", type=float, default=0.6, help="share of paragraphs with a scene at the start")
    b.add_argument("--end-density", type=float, default=0.2, help="share of paragraphs with a scene at the end")
    b.add_argument("--min-gap", type=int, default=0, help="paragraphs to leave between scenes")
    b.add_argument("--min-score", type=float, default=0.2, help="never illustrate paragraphs scoring below this")
    b.add_argument("--peaks", type=int, default=2, help="top turning points that always get a scene")
    r = sub.add_parser("replay", help="build the interactive chess replay page for a match file")
    r.add_argument("match")
    r.add_argument("--out", default="docs/replay")
    v = sub.add_parser("video", help="render the narrated chess replay as an MP4 with a spoken voice")
    v.add_argument("match")
    v.add_argument("--out", default="out/replay.mp4")
    v.add_argument("--quiet-move", type=float, default=0.6, help="seconds per un-narrated move")
    v.add_argument("--preview", action="store_true", help="narrated moves only (fast check)")
    v.add_argument("--voice", default="af_heart", help="Kokoro voice, e.g. af_heart, am_michael, bm_george")
    v.add_argument("--speed", type=float, default=0.94, help="speaking speed (1.0 = default)")
    v.add_argument("--no-voice", action="store_true", help="render without narration audio")
    a = ap.parse_args(argv)
    if a.cmd == "build":
        build(a.story, a.out, a.backend, a.scorer, a.start_density, a.end_density, a.min_gap, a.peaks,
              a.min_score)
    elif a.cmd == "replay":
        from .replay import build_replay
        build_replay(a.match, a.out)
    elif a.cmd == "video":
        from .video import build_video
        build_video(a.match, a.out, a.quiet_move, a.preview, a.voice, a.speed, not a.no_voice)


if __name__ == "__main__":
    main()
