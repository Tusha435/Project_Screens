# Project Screens

**A reader that shows you a picture only at the moments that matter — and slowly hands the imagining back to you.**

Most "AI illustrates your book" tools draw everything. This one decides *when* to show a scene:

1. **Score** every paragraph for how visual it is and how much the story turns on it.
2. **Pick** a few scenes: often at the start, rarer as you go, and the biggest moments always.
3. **Reveal** them like training wheels: early scenes appear instantly, middle scenes stay blurred
   for a few seconds so you picture them first, late scenes stay hidden until you tap.

The first story is **Deep Blue vs Kasparov (1996–97)**, plus a chess replay of the real games
with narration, and a script that renders it all as a video.

## What's inside

| Path | What it is |
|---|---|
| `stories/deep_blue.md` | The story (original text) with a front-matter "cast sheet" so characters look the same in every image |
| `scene_reader/scoring.py` | Heuristic scorer (offline) and LLM scorer (Claude) |
| `scene_reader/selection.py` | The fading scene picker (`start_density`, `end_density`, `peaks`, `min_score`) |
| `scene_reader/images.py` | Image backends: `storyboard` (offline), `openai`, `diffusers` (local, fits a 6 GB GPU) |
| `web/index.html` | The reader: Guided / Every scene / Text only, plus a "Why?" view of the scores |
| `matches/deep_blue_1997.yaml` | 1997 Game 2 and Game 6: real moves + narration keyed to moves |
| `web/replay.html` | Interactive chess board replay |
| `scene_reader/replay.py` | Replay data builder (moves checked with python-chess) |
| `scene_reader/video.py`, `tts.py` | Video renderer and narrator voice |
| `scene_reader/portraits.py` | The drawn player illustrations |

## Quick start

```bash
pip install -r requirements.txt

# 1. the reader (offline storyboard images)
python -m scene_reader build stories/deep_blue.md --out docs

# 2. the chess replay page
python -m scene_reader replay matches/deep_blue_1997.yaml --out docs/replay

# 3. the narrated video (needs ffmpeg + kokoro-onnx) -> out/deep_blue_1997.mp4
python -m scene_reader video matches/deep_blue_1997.yaml --out out/deep_blue_1997.mp4

open docs/index.html
```

`docs/` is committed, so you can switch on **GitHub Pages → main → /docs** and share it as a site.

## Going beyond the offline demo

```bash
# Claude decides which moments matter and writes the scene descriptions
export ANTHROPIC_API_KEY=...
python -m scene_reader build stories/deep_blue.md --scorer llm

# real images
export OPENAI_API_KEY=...
python -m scene_reader build stories/deep_blue.md --backend openai
# or locally (SDXL-Turbo, fp16 + CPU offload)
pip install torch diffusers transformers accelerate
python -m scene_reader build stories/deep_blue.md --backend diffusers
```

Tune the pacing: `--start-density 0.7 --end-density 0.1 --peaks 3 --min-score 0.25`.

## Players

Both players are original illustrations drawn in code (`scene_reader/portraits.py`), so there is no
photo licensing to worry about. Regenerate them with `python -m scene_reader.portraits assets`, or
replace `assets/kasparov.png` / `assets/deep_blue.png` with your own images.

## Video

```bash
pip install kokoro-onnx soundfile        # the narrator voice, runs on CPU
python -m scene_reader video matches/deep_blue_1997.yaml --out out/deep_blue_1997.mp4
```

- 1080p, players above (Black) and below (White) the board, a hand-filled scoresheet, no captions.
- Narration is spoken by [Kokoro](https://github.com/thewh1teagle/kokoro-onnx) (Apache-2.0), voice
  `af_heart` by default. Try `--voice am_michael`, `--voice bm_george`, or `--speed 0.9`.
  The model (~350 MB) downloads once to `~/.cache/scene_reader/kokoro`.
- The spoken script lives in `matches/deep_blue_1997.yaml` (`intro`, per-game `intro`, `notes`, `outro`).
  Each still holds exactly as long as its line takes to say.
- Also writes `out/deep_blue_1997.script.txt` with timestamps.
- `--preview` renders only the narrated moves; `--no-voice` skips the audio.

`out/` is not committed.

## Notes

- Moves are the published game scores and are checked move-by-move with `python-chess` on every build.
- Narration and story are original text. Where history is disputed (the cheating claim, the
  "draw" in Game 2, the alleged Game 1 bug) the text says so.
- Image prompts carry a rule never to depict a recognisable real face.

```bash
pytest -q
```
