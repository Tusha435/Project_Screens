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
| `scene_reader/replay.py` | Replay builder and MP4 renderer (board + player cards + captions) |

## Quick start

```bash
pip install -r requirements.txt

# 1. the reader (offline storyboard images)
python -m scene_reader build stories/deep_blue.md --out docs

# 2. the chess replay page
python -m scene_reader replay matches/deep_blue_1997.yaml --out docs/replay

# 3. the video (needs ffmpeg) -> out/deep_blue_1997.mp4 + .srt + narration script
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

## Player photos

The replay and the video show drawn stand-ins for both players. To use real photos, put your own
files at `assets/deep_blue.jpg` and `assets/kasparov.jpg` (square crops work best) and rebuild.
Use images you have the rights to, and keep the licence and credit next to them (for example in
`assets/CREDITS.md`).

## Video

`out/` is not committed. The render writes:

- `deep_blue_1997.mp4` — 1080p, ~4 min, captions burnt in
- `deep_blue_1997.srt` — subtitles, if you'd rather upload captions separately
- `deep_blue_1997.narration.txt` — the voice-over script with timestamps; record it and mux it in with
  `ffmpeg -i deep_blue_1997.mp4 -i voice.m4a -map 0:v -map 1:a -c:v copy -shortest final.mp4`

`--preview` renders only the narrated moves for a quick check.

## Notes

- Moves are the published game scores and are checked move-by-move with `python-chess` on every build.
- Narration and story are original text. Where history is disputed (the cheating claim, the
  "draw" in Game 2, the alleged Game 1 bug) the text says so.
- Image prompts carry a rule never to depict a recognisable real face.

```bash
pytest -q
```
