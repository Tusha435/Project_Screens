"""Narrated replay video: players above and below the board, a spoken voice, no captions.

    python -m scene_reader video matches/deep_blue_1997.yaml --out out/deep_blue_1997.mp4
"""
from __future__ import annotations

import io
import math
import os
import random
import shutil
import subprocess
import tempfile
from pathlib import Path

import chess
import chess.svg
import numpy as np
from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageFont

from .replay import load_match

W, H, FPS = 1920, 1080, 30
GF = "/usr/share/fonts/truetype/google-fonts/ofl"
SERIF = f"{GF}/crimsontext/CrimsonText-Regular.ttf"
SERIF_B = f"{GF}/crimsontext/CrimsonText-Bold.ttf"
SERIF_SB = f"{GF}/crimsontext/CrimsonText-SemiBold.ttf"
SERIF_I = f"{GF}/crimsontext/CrimsonText-Italic.ttf"
DISPLAY = f"{GF}/anton/Anton-Regular.ttf"

CREAM = (242, 232, 212)
GOLD = (201, 164, 106)
AMBER = (240, 178, 80)
MUTED = (170, 160, 140)
INKC = (26, 18, 13)

BOARD = 600
FRAME = 28
BANNER_H = 170
TOP_Y = 24
BX, BY = (W - BOARD) // 2, TOP_Y + BANNER_H + 12 + FRAME
BOTTOM_Y = BY + BOARD + FRAME + 12

_fonts: dict = {}


def F(path, size):
    key = (path, size)
    if key not in _fonts:
        try:
            _fonts[key] = ImageFont.truetype(path, size)
        except OSError:
            _fonts[key] = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSerif.ttf", size)
    return _fonts[key]


# --- painted background -------------------------------------------------------------

def _noise(w, h, scale, seed):
    rng = np.random.default_rng(seed)
    small = rng.random((max(2, h // scale), max(2, w // scale))).astype(np.float32)
    return np.asarray(Image.fromarray((small * 255).astype(np.uint8)).resize((w, h), Image.BICUBIC), np.float32) / 255


def background(seed: int = 1997) -> Image.Image:
    rnd = random.Random(seed)
    y = np.linspace(0, 1, H, dtype=np.float32)[:, None]
    top, mid, bot = np.array([9, 13, 28]), np.array([24, 26, 46]), np.array([40, 26, 18])
    grad = np.where(y < 0.62, top + (mid - top) * (y / 0.62), mid + (bot - mid) * ((y - 0.62) / 0.38))  # (H, 3)
    img = np.broadcast_to(grad[:, None, :], (H, W, 3)).astype(np.float32).copy()

    # warm city haze along the horizon
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    haze = np.exp(-((yy - 760) / 170) ** 2) * (0.55 + 0.45 * _noise(W, H, 160, seed))
    img += haze[..., None] * np.array([70, 42, 20], np.float32)
    # soft pool of light where the board sits
    pool = np.exp(-(((xx - W / 2) / 520) ** 2 + ((yy - 540) / 420) ** 2))
    img += pool[..., None] * np.array([34, 30, 26], np.float32)
    base = Image.fromarray(np.clip(img, 0, 255).astype(np.uint8))

    # searchlight beams
    beams = Image.new("L", (W, H), 0)
    bd = ImageDraw.Draw(beams)
    for x0, ang in [(250, -64), (1700, -112), (1450, -78)]:
        a = math.radians(ang)
        tip = (x0 + math.cos(a) * 1500, 780 + math.sin(a) * 1500)
        perp = (math.cos(a + math.pi / 2) * 90, math.sin(a + math.pi / 2) * 90)
        bd.polygon([(x0, 780), (tip[0] + perp[0], tip[1] + perp[1]), (tip[0] - perp[0], tip[1] - perp[1])], fill=26)
    base.paste((200, 210, 255), mask=beams.filter(ImageFilter.GaussianBlur(26)))

    # skyline, two layers, with a few lit windows
    d = ImageDraw.Draw(base, "RGBA")
    for layer, (col, hmin, hmax, wins) in enumerate([((18, 22, 40), 180, 470, 0.10), ((9, 10, 18), 90, 320, 0.22)]):
        x = -40
        while x < W + 40:
            bw = rnd.randint(44, 120)
            bh = rnd.randint(hmin, hmax)
            if rnd.random() < 0.06 and layer == 0:
                bh = hmax + 160  # a stepped tower
                for k, inset in enumerate([0, 10, 22, 34]):
                    d.rectangle([x + inset, 1080 - bh + k * 26 - 70, x + bw - inset, 1080], fill=col)
                d.line([(x + bw / 2, 1080 - bh - 140), (x + bw / 2, 1080 - bh - 60)], fill=col, width=4)
            top_y = 1080 - bh
            d.rectangle([x, top_y, x + bw, 1080], fill=col)
            if rnd.random() < 0.3:
                d.rectangle([x + bw * 0.3, top_y - 18, x + bw * 0.7, top_y], fill=col)
            for wy in range(top_y + 12, 1080, 16):
                for wx in range(x + 8, x + bw - 8, 13):
                    if rnd.random() < wins:
                        a = rnd.randint(70, 200) if layer else rnd.randint(40, 110)
                        d.rectangle([wx, wy, wx + 5, wy + 7], fill=(246, 198, 110, a))
            x += bw + rnd.randint(-6, 10)

    # ink border, like a printed plate
    d.rectangle([22, 22, W - 23, H - 23], outline=(*GOLD, 120), width=2)
    d.rectangle([32, 32, W - 33, H - 33], outline=(*GOLD, 60), width=1)
    for cx, cy in [(22, 22), (W - 23, 22), (22, H - 23), (W - 23, H - 23)]:
        d.ellipse([cx - 6, cy - 6, cx + 6, cy + 6], outline=(*GOLD, 150), width=2)

    return texture(base, seed)


def texture(img: Image.Image, seed: int = 0, grain: float = 0.09) -> Image.Image:
    w, h = img.size
    fine = Image.effect_noise((w, h), 40).convert("L")
    blot = Image.fromarray((_noise(w, h, 90, seed + 3) * 255).astype(np.uint8))
    tex = ImageChops.blend(fine, blot, 0.5)
    out = ImageChops.overlay(img, Image.merge("RGB", [tex] * 3))
    out = Image.blend(img, out, grain * 4)
    vig = Image.new("L", (w, h), 0)
    ImageDraw.Draw(vig).ellipse([-w * 0.12, -h * 0.25, w * 1.12, h * 1.25], fill=255)
    vig = vig.filter(ImageFilter.GaussianBlur(160))
    return Image.composite(out, ImageChops.multiply(out, Image.new("RGB", (w, h), (90, 80, 76))), vig)


def wood(w, h, seed=4) -> Image.Image:
    rng = np.random.default_rng(seed)
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    rings = np.sin((yy * 0.09 + 6 * _noise(w, h, 40, seed)) * 3.1) * 0.5 + 0.5
    streak = _noise(w, h, 6, seed + 1)
    t = 0.55 * rings + 0.45 * streak
    dark, light = np.array([58, 32, 18]), np.array([118, 72, 40])
    arr = dark + (light - dark) * t[..., None]
    arr += rng.normal(0, 4, arr.shape)
    return Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8))


# --- pieces of the frame -------------------------------------------------------------

BOARD_COLORS = {
    "square light": "#ece0c6", "square dark": "#9a6e47",
    "square light lastmove": "#f3d58a", "square dark lastmove": "#c9974a",
    "arrow green": "#e8a33dd9", "margin": "#00000000",
}


def board_img(fen, last, arrow) -> Image.Image:
    import cairosvg

    b = chess.Board(fen)
    kw = {}
    if last and last.get("from"):
        mv = chess.Move(chess.parse_square(last["from"]), chess.parse_square(last["to"]))
        kw["lastmove"] = mv
        if arrow:
            kw["arrows"] = [(mv.from_square, mv.to_square)]
    if b.is_check():
        kw["check"] = b.king(b.turn)
    svg = chess.svg.board(b, size=BOARD, coordinates=False, colors=BOARD_COLORS, **kw)
    png = cairosvg.svg2png(bytestring=svg.encode(), output_width=BOARD, output_height=BOARD)
    return Image.open(io.BytesIO(png)).convert("RGB")


def framed_board(base: Image.Image, wood_tex: Image.Image, board: Image.Image):
    x0, y0 = BX - FRAME, BY - FRAME
    size = BOARD + 2 * FRAME
    shadow = Image.new("L", base.size, 0)
    ImageDraw.Draw(shadow).rectangle([x0 + 14, y0 + 22, x0 + size + 14, y0 + size + 22], fill=170)
    base.paste((0, 0, 0), mask=shadow.filter(ImageFilter.GaussianBlur(24)))
    base.paste(wood_tex, (x0, y0))
    d = ImageDraw.Draw(base, "RGBA")
    d.rectangle([x0, y0, x0 + size - 1, y0 + size - 1], outline=(20, 10, 4, 255), width=3)
    d.rectangle([BX - 5, BY - 5, BX + BOARD + 4, BY + BOARD + 4], outline=(30, 16, 8, 255), width=4)
    d.line([(x0 + 3, y0 + 3), (x0 + size - 4, y0 + 3)], fill=(255, 220, 170, 50), width=2)
    sq = BOARD / 8
    for i, f in enumerate("abcdefgh"):
        tw = d.textlength(f, font=F(SERIF_I, 22))
        d.text((BX + sq * i + sq / 2 - tw / 2, BY + BOARD + 1), f, font=F(SERIF_I, 21), fill=(240, 215, 170, 210))
    for r in range(8):
        d.text((BX - 19, BY + sq * (7 - r) + sq / 2 - 14), str(r + 1), font=F(SERIF_I, 21), fill=(240, 215, 170, 210))
    base.paste(board, (BX, BY))


def photo(img: Image.Image, w: int, h: int, border: int = 6) -> Image.Image:
    im = img.copy()
    r = max(w / im.width, h / im.height)
    im = im.resize((int(im.width * r), int(im.height * r)), Image.LANCZOS)
    im = im.crop(((im.width - w) // 2, (im.height - h) // 2, (im.width - w) // 2 + w, (im.height - h) // 2 + h))
    card = Image.new("RGB", (w + 2 * border, h + 2 * border), CREAM)
    card.paste(im, (border, border))
    return card


def banner(base: Image.Image, y: int, player: dict, side: str, portrait: Image.Image, to_move: bool):
    x0, x1 = 470, W - 470
    h = BANNER_H
    d = ImageDraw.Draw(base, "RGBA")
    d.rounded_rectangle([x0, y, x1, y + h], radius=10, fill=(8, 10, 18, 205),
                        outline=(*(AMBER if to_move else GOLD), 230 if to_move else 120), width=3 if to_move else 2)
    pic = photo(portrait, 200, 150, 5)
    base.paste(pic, (x0 + 9, y + 5 + (h - 10 - pic.height) // 2 + 2))
    tx = x0 + 9 + pic.width + 30
    d.text((tx, y + 16), ("BLACK" if side == "black" else "WHITE"), font=F(DISPLAY, 20), fill=(*GOLD, 230))
    d.text((tx, y + 40), player["name"], font=F(SERIF_B, 56), fill=CREAM)
    d.text((tx, y + 106), player["label"], font=F(SERIF_I, 30), fill=MUTED)
    if to_move:
        cx, cy = x1 - 60, y + h // 2
        glow = Image.new("L", base.size, 0)
        ImageDraw.Draw(glow).ellipse([cx - 22, cy - 22, cx + 22, cy + 22], fill=200)
        base.paste(AMBER, mask=glow.filter(ImageFilter.GaussianBlur(10)))
        d = ImageDraw.Draw(base, "RGBA")
        d.ellipse([cx - 9, cy - 9, cx + 9, cy + 9], fill=(*AMBER, 255))
        tw = d.textlength("to move", font=F(SERIF_I, 24))
        d.text((cx - tw / 2, cy + 18), "to move", font=F(SERIF_I, 24), fill=AMBER)


def wavy_rule(d, x0, x1, y, seed=0, color=(*GOLD, 180)):
    rnd = random.Random(seed)
    pts = [(x, y + math.sin(x / 23 + seed) * 1.6 + rnd.uniform(-0.6, 0.6)) for x in range(x0, x1, 6)]
    d.line(pts, fill=color, width=2)


def left_column(base, game, final: bool):
    d = ImageDraw.Draw(base, "RGBA")
    x = 92
    d.text((x, 214), "GAME", font=F(DISPLAY, 34), fill=(*GOLD, 230))
    d.text((x - 6, 238), str(game.get("number", "")), font=F(SERIF_B, 220), fill=CREAM)
    sub = game.get("subtitle", "")
    y = 505
    for line in _wrap(d, sub, F(SERIF_I, 38), 330):
        d.text((x, y), line, font=F(SERIF_I, 38), fill=CREAM)
        y += 46
    wavy_rule(d, x, x + 300, y + 22, seed=game.get("number", 0))
    d.text((x, y + 44), game["date"], font=F(SERIF_SB, 30), fill=MUTED)
    d.text((x, y + 82), "New York", font=F(SERIF_I, 28), fill=MUTED)
    d.text((x, y + 150), "MATCH SCORE", font=F(DISPLAY, 20), fill=(*GOLD, 220))
    score = game["score_after"] if final else game["score_before"]
    for i, line in enumerate(_wrap(d, score, F(SERIF_SB, 32), 330)):
        d.text((x, y + 178 + i * 38), line, font=F(SERIF_SB, 32), fill=CREAM)


def scoresheet(base, game, ply_idx, highlight):
    """A paper scoresheet, filled in by hand as the game goes."""
    sw, sh = 400, 560
    sheet = Image.new("RGBA", (sw, sh), (0, 0, 0, 0))
    d = ImageDraw.Draw(sheet)
    d.rectangle([0, 0, sw - 1, sh - 1], fill=(238, 228, 204, 255))
    paper = Image.fromarray((_noise(sw, sh, 18, 5) * 40 + 205).astype(np.uint8))
    sheet = Image.composite(Image.merge("RGBA", [paper.point(lambda v: v + 33), paper.point(lambda v: v + 23), paper.point(lambda v: v - 1), Image.new("L", (sw, sh), 255)]), sheet, Image.new("L", (sw, sh), 90))
    d = ImageDraw.Draw(sheet)
    d.rectangle([0, 0, sw - 1, sh - 1], outline=(150, 120, 80, 255), width=2)
    d.text((24, 18), "SCORESHEET", font=F(DISPLAY, 24), fill=(90, 60, 40))
    d.text((24, 52), "White: Deep Blue    Black: Kasparov", font=F(SERIF_I, 19), fill=(110, 80, 55))
    plies = game["plies"]
    moves = [p for p in plies[1: ply_idx + 1]]
    full = [(i // 2 + 1, moves[i]["san"], moves[i + 1]["san"] if i + 1 < len(moves) else "") for i in range(0, len(moves), 2)]
    rows = full[-11:]
    y = 96
    for k in range(11):
        d.line([(20, y + 38), (sw - 20, y + 38)], fill=(160, 140, 110), width=1)
        if k < len(rows):
            n, w_, b_ = rows[k]
            last = k == len(rows) - 1
            col = (40, 28, 20)
            d.text((24, y + 2), f"{n}.", font=F(SERIF, 28), fill=(120, 90, 60))
            d.text((92, y), w_, font=F(SERIF_I, 32), fill=col)
            d.text((238, y), b_, font=F(SERIF_I, 32), fill=col)
            if last:
                # pencil underline under the move just played
                mx = 238 if b_ else 92
                tw = d.textlength(b_ or w_, font=F(SERIF_I, 32))
                d.line([(mx - 2, y + 36), (mx + tw + 4, y + 33)], fill=(190, 110, 30) if highlight else (90, 70, 50), width=4)
        y += 41
    d.line([(76, 92), (76, sh - 20)], fill=(170, 120, 100), width=1)
    shadow = Image.new("RGBA", (sw + 40, sh + 40), (0, 0, 0, 0))
    ImageDraw.Draw(shadow).rectangle([20, 26, sw + 20, sh + 26], fill=(0, 0, 0, 150))
    shadow = shadow.filter(ImageFilter.GaussianBlur(12))
    sheet_r = sheet.rotate(-2.2, resample=Image.BICUBIC, expand=True)
    shadow_r = shadow.rotate(-2.2, resample=Image.BICUBIC, expand=True)
    x, y0 = W - 92 - sheet_r.width + 18, 236
    base.paste(shadow_r, (x - 20, y0 - 14), shadow_r)
    base.paste(sheet_r, (x, y0), sheet_r)
    # a strip of tape
    tape = Image.new("RGBA", (120, 34), (236, 224, 180, 150)).rotate(4, expand=True)
    base.paste(tape, (x + sheet_r.width // 2 - 60, y0 - 14), tape)


def _wrap(d, text, font, max_w):
    lines, cur = [], ""
    for word in text.split():
        t = f"{cur} {word}".strip()
        if d.textlength(t, font=font) <= max_w:
            cur = t
        else:
            lines.append(cur)
            cur = word
    return lines + ([cur] if cur else [])


class Painter:
    def __init__(self, match, portraits):
        self.match, self.portraits = match, portraits
        self.bg = background()
        self.wood = texture(wood(BOARD + 2 * FRAME, BOARD + 2 * FRAME), 2, 0.05)

    def move_frame(self, game, ply, final=False) -> Image.Image:
        img = self.bg.copy()
        hl = ply["ply"] in set(game.get("highlights", []))
        framed_board(img, self.wood, board_img(ply["fen"], ply, hl))
        white_to_move = ply["fen"].split()[1] == "w" and not final
        black_to_move = ply["fen"].split()[1] == "b" and not final
        banner(img, TOP_Y, self.match["players"]["black"], "black", self.portraits["black"], black_to_move)
        banner(img, BOTTOM_Y, self.match["players"]["white"], "white", self.portraits["white"], white_to_move)
        left_column(img, game, final)
        scoresheet(img, game, ply["ply"], hl)
        if final:
            d = ImageDraw.Draw(img, "RGBA")
            txt = game["result"]
            f = F(SERIF_B, 120)
            tw = d.textlength(txt, font=f)
            d.rounded_rectangle([W / 2 - tw / 2 - 50, BY + BOARD / 2 - 90, W / 2 + tw / 2 + 50, BY + BOARD / 2 + 80],
                                radius=14, fill=(8, 10, 18, 238), outline=(*AMBER, 220), width=3)
            d.text((W / 2 - tw / 2, BY + BOARD / 2 - 92), txt, font=f, fill=AMBER)
        return img

    def title_frame(self, kicker, title, sub, polaroids=True) -> Image.Image:
        img = self.bg.copy()
        d = ImageDraw.Draw(img, "RGBA")
        d.rectangle([0, 0, W, H], fill=(5, 6, 12, 110))
        if polaroids:
            for (side, x, y, ang) in [("black", 330, 150, -4.5), ("white", 1010, 170, 3.5)]:
                p = photo(self.portraits[side], 520, 390, 18)
                pad = Image.new("RGB", (p.width, p.height + 50), CREAM)
                pad.paste(p, (0, 0))
                pd = ImageDraw.Draw(pad)
                name = self.match["players"][side]["name"]
                tw = pd.textlength(name, font=F(SERIF_I, 34))
                pd.text(((pad.width - tw) / 2, p.height - 4), name, font=F(SERIF_I, 34), fill=(60, 44, 32))
                pad = pad.convert("RGBA")
                sh = Image.new("RGBA", (pad.width + 60, pad.height + 60), (0, 0, 0, 0))
                ImageDraw.Draw(sh).rectangle([30, 40, pad.width + 30, pad.height + 40], fill=(0, 0, 0, 170))
                sh = sh.filter(ImageFilter.GaussianBlur(16)).rotate(ang, expand=True, resample=Image.BICUBIC)
                pr = pad.rotate(ang, expand=True, resample=Image.BICUBIC)
                img.paste(sh, (x - 30, y - 20), sh)
                img.paste(pr, (x, y), pr)
                tape = Image.new("RGBA", (150, 40), (236, 224, 180, 160)).rotate(-ang * 2, expand=True)
                img.paste(tape, (x + pr.width // 2 - 75, y - 16), tape)
            d = ImageDraw.Draw(img, "RGBA")
            d.text((W / 2 - 34, 360), "vs", font=F(SERIF_I, 70), fill=AMBER)
            ty = 790
        else:
            ty = 380
        for text, font, col, gap in [(kicker, F(DISPLAY, 34), GOLD, 54), (title, F(SERIF_B, 92), CREAM, 108),
                                     (sub, F(SERIF_I, 42), MUTED, 0)]:
            if not text:
                continue
            tw = d.textlength(text, font=font)
            d.text(((W - tw) / 2, ty), text, font=font, fill=col)
            ty += gap
        if not polaroids:
            wavy_rule(d, W // 2 - 160, W // 2 + 160, ty + 70, seed=7)
        return img


# --- render ------------------------------------------------------------------------

def _encode(stills, out: Path, work: Path, fade_in=False, fade_out=False):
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
        vf += ",fade=t=in:st=0:d=0.8"
    if fade_out:
        vf += f",fade=t=out:st={total - 1.2:.3f}:d=1.2"
    tmp = out.with_name(out.stem + ".part.mp4")
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i", str(lst), "-vf", vf,
                    "-t", f"{total:.3f}", "-c:v", "libx264", "-crf", "19", "-preset", "veryfast", "-pix_fmt", "yuv420p",
                    "-r", str(FPS), str(tmp)], check=True)
    tmp.rename(out)
    return total


def build_video(match_path: str, out: str, quiet_move: float = 0.6, preview: bool = False,
                voice: str = "af_heart", speed: float = 0.94, narrate: bool = True) -> Path:
    from .tts import SR, Narrator, spoken

    match = load_match(match_path)
    root = Path(match["_dir"]).parent
    portraits = {}
    for side in ("white", "black"):
        p = root / match["players"][side].get("image", "")
        if not p.is_file():
            from .portraits import render

            render(root / "assets")
        portraits[side] = Image.open(p).convert("RGB")

    out_path = Path(out)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    work = Path(tempfile.mkdtemp(prefix="video_", dir=os.environ.get("SCENE_READER_TMP")))
    narrator = Narrator(voice, speed, cache=out_path.parent / ".voice_cache") if narrate else None
    painter = Painter(match, portraits)

    clips: list[tuple[float, np.ndarray]] = []   # (start time, audio)
    script: list[tuple[float, str]] = []
    segments: list[Path] = []
    clock = 0.0

    def voiced(text, lead=0.35, tail=0.7, minimum=2.0):
        """Duration a still must hold for this line, and queue the audio at the current time."""
        if not text:
            return minimum
        script.append((clock + lead, " ".join(text.split())))
        if not narrator:
            return max(minimum, len(text.split()) / 2.6 + 1)
        audio = narrator.say(text)
        clips.append((clock + lead, audio))
        return max(minimum, lead + len(audio) / SR + tail)

    def add(name, stills, **kw):
        nonlocal clock
        p = work / f"{len(segments):02d}_{name}.mp4"
        clock += _encode(stills, p, work, **kw)
        segments.append(p)

    print("[video] intro")
    intro = painter.title_frame("NEW YORK · MAY 1997", "Deep Blue vs Kasparov", "Man against machine")
    add("intro", [(intro, voiced(match.get("intro"), lead=1.0, minimum=5))], fade_in=True)

    for game in match["games"]:
        print(f"[video] {game['id']}")
        card = painter.title_frame(f"GAME {game.get('number', '')}", game.get("subtitle", game["title"]),
                                   f"{game['date']}  ·  {game['score_before']}", polaroids=False)
        add(f"{game['id']}_title", [(card, voiced(game.get("intro"), minimum=3.5))])
        plies = game["plies"]
        if preview:
            plies = [p for p in plies if p["note"]]
        stills = []
        t_seg = clock
        for p in plies:
            # time inside this segment so voice lines land on the right still
            saved, clock_now = clock, t_seg + sum(d for _, d in stills)
            clock = clock_now
            dur = voiced(p["note"]) if p["note"] else quiet_move
            clock = saved
            stills.append((painter.move_frame(game, p), dur))
        stills.append((painter.move_frame(game, plies[-1], final=True), 3.2))
        add(game["id"], stills)

    print("[video] outro")
    outro = painter.title_frame("FINAL SCORE", "Deep Blue 3½ – Kasparov 2½", "The machine never played again")
    add("outro", [(outro, voiced(match.get("outro"), lead=0.8, tail=2.0, minimum=7))], fade_out=True)

    lst = work / "segments.txt"
    lst.write_text("".join(f"file '{s}'\n" for s in segments))
    silent = work / "silent.mp4"
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i", str(lst),
                    "-c", "copy", str(silent)], check=True)

    tmp = out_path.with_name(out_path.stem + ".part.mp4")
    if narrator and clips:
        import soundfile as sf

        track = np.zeros(int((clock + 1) * SR), np.float32)
        for start, audio in clips:
            i = int(start * SR)
            track[i: i + len(audio)] += audio[: len(track) - i]
        peak = float(np.max(np.abs(track))) or 1.0
        track *= 0.89 / peak
        wav = work / "voice.wav"
        sf.write(wav, track, SR)
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(silent), "-i", str(wav),
                        "-map", "0:v", "-map", "1:a", "-c:v", "copy", "-c:a", "aac", "-b:a", "192k",
                        "-af", "loudnorm=I=-16:TP=-1.5:LRA=11", "-shortest", "-movflags", "+faststart", str(tmp)],
                       check=True)
    else:
        shutil.copy(silent, tmp)
    tmp.rename(out_path)

    def ts(s):
        m, sec = divmod(s, 60)
        return f"{int(m):02d}:{sec:05.2f}"

    out_path.with_suffix(".script.txt").write_text(
        "\n\n".join(f"[{ts(t)}] {line}" for t, line in script), encoding="utf-8")
    shutil.rmtree(work, ignore_errors=True)
    print(f"Wrote {out_path} ({clock:.0f}s) and {out_path.with_suffix('.script.txt').name}")
    return out_path
