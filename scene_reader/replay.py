"""Replay real chess games with narration: data for the web board, and an MP4.

    python -m scene_reader replay matches/deep_blue_1997.yaml --out docs/replay
    python -m scene_reader video  matches/deep_blue_1997.yaml --out out/deep_blue_1997.mp4
"""
from __future__ import annotations

import io
import json
import os
import shutil
import subprocess
import tempfile
import textwrap
from pathlib import Path

import chess
import chess.svg
import yaml
from PIL import Image, ImageDraw, ImageFilter, ImageFont

ROOT = Path(__file__).resolve().parent.parent
WEB = ROOT / "web"
FONT_B = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"
FONT_R = "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"
FONT_S = "/usr/share/fonts/truetype/dejavu/DejaVuSerif.ttf"


# --- data -------------------------------------------------------------------------

def load_match(path: str | Path) -> dict:
    match = yaml.safe_load(Path(path).read_text(encoding="utf-8"))
    match["_dir"] = str(Path(path).resolve().parent)
    for g in match["games"]:
        g["plies"] = expand_game(g)
    return match


def _tokens(pgn: str) -> list[str]:
    out = []
    for tok in pgn.split():
        tok = tok.split(".")[-1] if "." in tok else tok
        if tok and tok not in {"1-0", "0-1", "1/2-1/2", "*"}:
            out.append(tok)
    return out


def expand_game(game: dict) -> list[dict]:
    """Play every move on a real board (raises on an illegal move)."""
    board = chess.Board()
    notes = {int(k): v for k, v in (game.get("notes") or {}).items()}
    plies = [{"ply": 0, "fen": board.fen(), "san": None, "from": None, "to": None,
              "check": False, "note": notes.get(0)}]
    for i, san in enumerate(_tokens(game["pgn"]), start=1):
        try:
            move = board.parse_san(san)
        except ValueError as exc:
            raise ValueError(f"{game['id']}: illegal move #{i} '{san}' in {board.fen()}") from exc
        label = f"{(i + 1) // 2}.{'' if i % 2 else '..'} {san}"
        board.push(move)
        plies.append({
            "ply": i, "fen": board.fen(), "san": san, "label": label,
            "from": chess.square_name(move.from_square), "to": chess.square_name(move.to_square),
            "check": board.is_check(), "note": notes.get(i),
        })
    return plies


def piece_svgs() -> dict[str, str]:
    return {sym: chess.svg.piece(chess.Piece.from_symbol(sym)) for sym in "PNBRQKpnbrqk"}


def build_replay(match_path: str, out: str) -> Path:
    match = load_match(match_path)
    out_dir = Path(out)
    out_dir.mkdir(parents=True, exist_ok=True)
    src_assets = Path(match["_dir"]).parent / "assets"
    if src_assets.exists():
        shutil.copytree(src_assets, out_dir / "assets", dirs_exist_ok=True)
    data = {k: v for k, v in match.items() if not k.startswith("_")}
    for g in data["games"]:
        g.pop("pgn", None)
    data["pieces"] = piece_svgs()
    (out_dir / "match.js").write_text("window.MATCH = " + json.dumps(data, ensure_ascii=False) + ";\n",
                                      encoding="utf-8")
    shutil.copy(WEB / "replay.html", out_dir / "index.html")
    for g in match["games"]:
        print(f"  {g['id']}: {len(g['plies']) - 1} plies, {sum(1 for p in g['plies'] if p['note'])} narrated")
    print(f"Built {out_dir}/index.html")
    return out_dir / "index.html"


# --- video ----------------------------------------------------------------------

W, H, FPS = 1920, 1080, 30
BG = (12, 16, 28)
INK = (236, 232, 222)
MUTED = (150, 160, 182)
ACCENT = (240, 178, 80)
BLUE = (90, 150, 255)
BOARD_PX = 900
BOARD_XY = (90, 90)
PANEL_X = 1060

BOARD_COLORS = {
    "square light": "#e8dcc4", "square dark": "#8a6a4a",
    "square light lastmove": "#f2d27a", "square dark lastmove": "#c99a3e",
    "margin": "#0c101c", "coord": "#9aa3b8", "arrow green": "#f0b250cc",
}


def _f(path, size):
    try:
        return ImageFont.truetype(path, size)
    except OSError:
        return ImageFont.load_default()


def board_png(fen: str, last: dict | None, arrow: bool) -> Image.Image:
    board = chess.Board(fen)
    kw = {}
    if last and last.get("from"):
        mv = chess.Move(chess.parse_square(last["from"]), chess.parse_square(last["to"]))
        kw["lastmove"] = mv
        if arrow:
            kw["arrows"] = [(mv.from_square, mv.to_square)]
    if board.is_check():
        kw["check"] = board.king(board.turn)
    svg = chess.svg.board(board, size=BOARD_PX, coordinates=True, colors=BOARD_COLORS, **kw)
    import cairosvg

    png = cairosvg.svg2png(bytestring=svg.encode(), output_width=BOARD_PX, output_height=BOARD_PX)
    return Image.open(io.BytesIO(png)).convert("RGB")


def _portrait(kind: str, size: int, image_path: Path | None) -> Image.Image:
    """User-supplied photo if present, else a drawn stand-in."""
    if image_path and image_path.exists():
        im = Image.open(image_path).convert("RGB")
        s = min(im.size)
        im = im.crop(((im.width - s) // 2, (im.height - s) // 2, (im.width + s) // 2, (im.height + s) // 2))
        return im.resize((size, size))
    im = Image.new("RGB", (size, size), (20, 26, 46))
    d = ImageDraw.Draw(im)
    for y in range(size):
        t = y / size
        d.line([(0, y), (size, y)], fill=(int(20 + 40 * t), int(26 + 30 * t), int(46 + 60 * t)))
    if kind == "machine":
        for k in range(2):
            x = size * 0.18 + k * size * 0.34
            d.rectangle([x, size * 0.18, x + size * 0.28, size * 0.9], fill=(10, 12, 22), outline=BLUE, width=3)
            d.rectangle([x + 8, size * 0.22, x + size * 0.28 - 8, size * 0.28], fill=(40, 90, 210))
            for j in range(18):
                lx = x + 10 + (j * 37) % int(size * 0.24)
                ly = size * 0.34 + (j * 53) % int(size * 0.5)
                d.ellipse([lx, ly, lx + 5, ly + 5], fill=[(90, 200, 255), (255, 190, 80), (120, 255, 160)][j % 3])
    else:
        c = size / 2
        d.ellipse([c - size * 0.16, size * 0.2, c + size * 0.16, size * 0.52], fill=(6, 6, 12))
        d.rounded_rectangle([c - size * 0.34, size * 0.52, c + size * 0.34, size * 1.1], radius=60, fill=(6, 6, 12))
    return im


def _fit(d, text, path, size, max_w):
    """Largest font size <= size that fits text into max_w pixels."""
    while size > 12 and d.textlength(text, font=_f(path, size)) > max_w:
        size -= 1
    return _f(path, size)


def _wrap(d, text, font, max_w):
    lines, cur = [], ""
    for word in text.split():
        trial = f"{cur} {word}".strip()
        if d.textlength(trial, font=font) <= max_w:
            cur = trial
        else:
            lines.append(cur)
            cur = word
    return lines + ([cur] if cur else [])


CARD_W = 385


def _card(frame: Image.Image, xy, name, label, portrait, active: bool, score: str):
    d = ImageDraw.Draw(frame)
    x, y = xy
    w, h = CARD_W, 150
    d.rounded_rectangle([x, y, x + w, y + h], radius=16, fill=(22, 28, 46),
                        outline=ACCENT if active else (50, 60, 86), width=4 if active else 2)
    frame.paste(portrait.resize((120, 120)), (x + 15, y + 15))
    text_w = w - 150 - 16
    d.text((x + 150, y + 30), name, font=_fit(d, name, FONT_B, 28, text_w), fill=INK)
    d.text((x + 150, y + 70), label, font=_fit(d, label, FONT_R, 20, text_w), fill=MUTED)
    if active:
        d.text((x + 150, y + 104), "to move", font=_f(FONT_B, 18), fill=ACCENT)


def compose(match: dict, game: dict, ply: dict, portraits: dict, caption: str | None,
            highlight: bool) -> Image.Image:
    frame = Image.new("RGB", (W, H), BG)
    frame.paste(board_png(ply["fen"], ply, highlight), BOARD_XY)
    d = ImageDraw.Draw(frame)

    panel_w = W - 70 - PANEL_X
    d.text((PANEL_X, 92), game["title"], font=_fit(d, game["title"], FONT_B, 34, panel_w), fill=INK)
    d.text((PANEL_X, 140), f"{game['date']}  ·  New York  ·  score before: {game['score_before']}",
           font=_f(FONT_R, 22), fill=MUTED)

    white_to_move = ply["fen"].split()[1] == "w"
    _card(frame, (PANEL_X, 200), match["players"]["white"]["name"], match["players"]["white"]["label"],
          portraits["white"], white_to_move, "")
    _card(frame, (PANEL_X + CARD_W + 20, 200), match["players"]["black"]["name"],
          match["players"]["black"]["label"], portraits["black"], not white_to_move, "")
    d.text((PANEL_X, 362), "White", font=_f(FONT_R, 18), fill=MUTED)
    d.text((PANEL_X + CARD_W + 20, 362), "Black", font=_f(FONT_R, 18), fill=MUTED)

    # last move, big
    if ply.get("label"):
        d.text((PANEL_X, 420), ply["label"] + ("  +" if ply["check"] else ""), font=_f(FONT_B, 64),
               fill=ACCENT if highlight else INK)

    # recent moves strip
    sans = [p["label"] for p in game["plies"][1: ply["ply"] + 1]]
    strip_font = _f(FONT_R, 20)
    while sans and d.textlength("   ".join(sans), font=strip_font) > panel_w:
        sans = sans[1:]
    d.text((PANEL_X, 510), "   ".join(sans), font=strip_font, fill=MUTED)

    if caption:
        d.rounded_rectangle([PANEL_X - 10, 570, W - 70, 990], radius=18, fill=(24, 30, 50))
        size = 34
        while True:
            font = _f(FONT_S, size)
            lines = _wrap(d, caption, font, panel_w - 50)
            if len(lines) * size * 1.45 <= 370 or size <= 22:
                break
            size -= 2
        y = 600
        for line in lines:
            d.text((PANEL_X + 20, y), line, font=font, fill=INK)
            y += int(size * 1.45)
    return frame


def title_card(lines: list[tuple[str, int, tuple]], portraits: dict | None = None) -> Image.Image:
    frame = Image.new("RGB", (W, H), BG)
    glow = Image.new("L", (W, H), 0)
    ImageDraw.Draw(glow).ellipse([W * 0.2, -H * 0.2, W * 0.8, H * 0.9], fill=90)
    frame.paste((60, 90, 170), mask=glow.filter(ImageFilter.GaussianBlur(120)))
    d = ImageDraw.Draw(frame)
    total = sum(s + 26 for _, s, _ in lines)
    y = (H - total) // 2 + (110 if portraits else 0)
    if portraits:
        frame.paste(portraits["white"].resize((260, 260)), (W // 2 - 330, y - 330))
        frame.paste(portraits["black"].resize((260, 260)), (W // 2 + 70, y - 330))
        d.text((W // 2 - 32, y - 230), "vs", font=_f(FONT_B, 48), fill=ACCENT)
    for text, size, color in lines:
        f = _f(FONT_B if size >= 40 else FONT_R, size)
        w = d.textlength(text, font=f)
        d.text(((W - w) / 2, y), text, font=f, fill=color)
        y += size + 26
    return frame


def _encode_segment(stills: list[tuple[Image.Image, float]], out: Path, work: Path, fade_in=False):
    """A run of held stills -> one MP4 (concat demuxer of JPEGs, 30 fps)."""
    seg = work / out.stem
    seg.mkdir(exist_ok=True)
    lst = seg / "list.txt"
    with lst.open("w") as fh:
        for i, (im, dur) in enumerate(stills):
            p = seg / f"{i:04d}.jpg"
            im.save(p, quality=92)
            fh.write(f"file '{p}'\nduration {dur:.3f}\n")
        fh.write(f"file '{seg / f'{len(stills) - 1:04d}.jpg'}'\n")
    total = sum(d for _, d in stills)
    vf = f"fps={FPS},format=yuv420p"
    if fade_in:
        vf += ",fade=t=in:st=0:d=0.6"
    tmp = out.with_name(out.stem + ".part.mp4")
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i", str(lst),
                    "-vf", vf, "-t", f"{total:.3f}", "-c:v", "libx264", "-crf", "20", "-preset", "veryfast",
                    "-pix_fmt", "yuv420p", "-r", str(FPS), str(tmp)], check=True)
    tmp.rename(out)
    return total


def reading_time(text: str) -> float:
    return max(4.0, len(text.split()) / 2.6 + 1.2)  # ~155 words a minute, plus a beat


def build_video(match_path: str, out: str, quiet_move: float = 0.55, preview: bool = False) -> Path:
    match = load_match(match_path)
    base = Path(match["_dir"]).parent
    portraits = {
        side: _portrait("machine" if side == "white" else "human", 300,
                        base / match["players"][side]["image"] if match["players"][side].get("image") else None)
        for side in ("white", "black")
    }
    out_path = Path(out)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    work = Path(tempfile.mkdtemp(prefix="replay_", dir=os.environ.get("SCENE_READER_TMP")))

    segments: list[Path] = []
    srt: list[tuple[float, float, str]] = []
    clock = 0.0

    def add(name, stills, fade=False):
        nonlocal clock
        p = work / f"{len(segments):02d}_{name}.mp4"
        clock += _encode_segment(stills, p, work, fade)
        segments.append(p)

    intro = title_card([("1997", 44, ACCENT), (match["title"], 60, INK),
                        ("Man against machine. Six games. One question.", 30, MUTED)], portraits)
    srt.append((0, 5, "1997. Man against machine."))
    add("intro", [(intro, 5.0)], fade=True)

    for game in match["games"]:
        card = title_card([(game["date"], 34, MUTED), (game["title"], 56, INK),
                           (f"Score before the game: {game['score_before']}", 30, ACCENT)])
        add(f"{game['id']}_title", [(card, 3.5)])
        stills = []
        seg_start = clock
        t = clock
        plies = game["plies"]
        if preview:
            keep = {p["ply"] for p in plies if p["note"]}
            plies = [p for p in plies if p["ply"] in keep]
        for p in plies:
            hl = p["ply"] in set(game.get("highlights", []))
            if p["note"]:
                dur = reading_time(p["note"])
                srt.append((t, t + dur, p["note"]))
            else:
                dur = quiet_move
            stills.append((compose(match, game, p, portraits, p["note"], hl), dur))
            t += dur
        end = compose(match, game, plies[-1], portraits,
                      f"Result: {game['result']}  ·  Match score: {game['score_after']}", True)
        stills.append((end, 3.0))
        add(game["id"], stills)
        assert abs(clock - (t + 3.0)) < 0.5, (clock, t)

    outro = title_card([("Deep Blue 3½  –  Kasparov 2½", 56, INK),
                        ("Kasparov asked for a rematch. IBM said no.", 32, MUTED),
                        ("The machine never played again.", 32, MUTED),
                        ("Who was really making the moves?", 40, ACCENT)])
    srt.append((clock, clock + 7, "Kasparov asked for a rematch. IBM said no. The machine never played again."))
    add("outro", [(outro, 7.0)])

    lst = work / "segments.txt"
    lst.write_text("".join(f"file '{s}'\n" for s in segments))
    tmp = out_path.with_name(out_path.stem + ".part.mp4")
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i", str(lst),
                    "-c", "copy", "-movflags", "+faststart", str(tmp)], check=True)
    tmp.rename(out_path)

    def ts(s):
        h, r = divmod(s, 3600)
        m, sec = divmod(r, 60)
        return f"{int(h):02d}:{int(m):02d}:{int(sec):02d},{int((sec % 1) * 1000):03d}"

    out_path.with_suffix(".srt").write_text(
        "\n".join(f"{i}\n{ts(a)} --> {ts(b)}\n{txt}\n" for i, (a, b, txt) in enumerate(srt, 1)),
        encoding="utf-8")
    out_path.with_suffix(".narration.txt").write_text(
        "\n\n".join(f"[{ts(a)[:8]}] {txt}" for a, _, txt in srt), encoding="utf-8")
    shutil.rmtree(work, ignore_errors=True)
    print(f"Wrote {out_path} ({clock:.0f}s), {out_path.with_suffix('.srt').name}, "
          f"{out_path.with_suffix('.narration.txt').name}")
    return out_path
