from pathlib import Path

import pytest

from scene_reader.build import build
from scene_reader.replay import expand_game, load_match
from scene_reader.scoring import HeuristicScorer
from scene_reader.selection import plan_scenes
from scene_reader.story import load_story

ROOT = Path(__file__).resolve().parent.parent
STORY = ROOT / "stories" / "deep_blue.md"
MATCH = ROOT / "matches" / "deep_blue_1997.yaml"


def test_story_loads():
    s = load_story(STORY)
    assert s.title and len(s.paragraphs) >= 10
    assert "Kasparov" in s.characters


def test_scenes_thin_out_toward_the_end():
    s = load_story(STORY)
    plans = plan_scenes(HeuristicScorer().score(s))
    n = len(plans)
    first = sum(p.selected for p in plans[: n // 2])
    second = sum(p.selected for p in plans[n // 2:])
    assert first >= second
    reveals = [p.reveal for p in plans if p.selected]
    assert reveals[0] == "instant" and reveals[-1] in {"delayed", "on_tap"}


def test_climax_always_illustrated():
    s = load_story(STORY)
    scores = HeuristicScorer().score(s)
    best = max(scores, key=lambda x: x.score).index
    assert plan_scenes(scores)[best].selected


def test_games_are_legal_and_finish_correctly():
    m = load_match(MATCH)
    g2, g6 = m["games"]
    assert len(g2["plies"]) - 1 == 89 and g2["plies"][-1]["san"] == "Ra6"
    assert len(g6["plies"]) - 1 == 37 and g6["plies"][-1]["san"] == "c4"


def test_illegal_move_is_caught():
    with pytest.raises(ValueError):
        expand_game({"id": "bad", "pgn": "1.e4 e5 2.Ke3"})


def test_build_offline(tmp_path):
    data = build(str(STORY), str(tmp_path))
    assert (tmp_path / "index.html").exists() and (tmp_path / "story.js").exists()
    scenes = [p for p in data["paragraphs"] if p["scene"]]
    assert scenes and all((tmp_path / p["scene"]["image"]).exists() for p in scenes)
