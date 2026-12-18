"""Image backends.

* ``storyboard`` - offline, CPU only, instant. Draws a simple storyboard frame
  from keywords in the scene (board, cabinets, crowd, screen, clock...). Good
  for building and testing the reader without paying for generation.
* ``openai``     - OpenAI image API (needs OPENAI_API_KEY).
* ``diffusers``  - local Stable Diffusion via Hugging Face diffusers. Uses
  SDXL-Turbo by default; with fp16 + CPU offload it fits a 6 GB laptop GPU.
"""
from __future__ import annotations

import base64
import math
import os
import random
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter, ImageFont

W, H = 768, 512
FONT = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"


def _font(size: int):
    try:
        return ImageFont.truetype(FONT, size)
    except OSError:
        return ImageFont.load_default()


# --- storyboard (offline) -------------------------------------------------------

def _gradient(top, bottom) -> Image.Image:
    img = Image.new("RGB", (W, H))
    d = ImageDraw.Draw(img)
    for y in range(H):
        t = y / H
        d.line([(0, y), (W, y)], fill=tuple(int(a + (b - a) * t) for a, b in zip(top, bottom)))
    return img


def _board(d: ImageDraw.ImageDraw, cx: int, base: int, width: int, depth: int, light, dark):
    """Perspective chessboard: 8x8 squares shrinking toward a vanishing point."""
    top_w = width * 0.55
    for r in range(8):
        y0 = base - depth * (r / 8)
        y1 = base - depth * ((r + 1) / 8)
        w0 = width - (width - top_w) * (r / 8)
        w1 = width - (width - top_w) * ((r + 1) / 8)
        for c in range(8):
            x00 = cx - w0 / 2 + w0 * c / 8
            x01 = cx - w0 / 2 + w0 * (c + 1) / 8
            x10 = cx - w1 / 2 + w1 * c / 8
            x11 = cx - w1 / 2 + w1 * (c + 1) / 8
            d.polygon([(x00, y0), (x01, y0), (x11, y1), (x10, y1)], fill=light if (r + c) % 2 else dark)


def _cabinets(d, rng, x, y, color=(18, 22, 40)):
    for k in range(2):
        cx = x + k * 95
        d.rectangle([cx, y, cx + 80, y + 230], fill=color, outline=(60, 90, 170), width=2)
        d.rectangle([cx + 10, y + 12, cx + 70, y + 30], fill=(30, 70, 190))
        for _ in range(26):
            lx, ly = cx + rng.randint(10, 68), y + rng.randint(45, 215)
            d.ellipse([lx, ly, lx + 4, ly + 4], fill=rng.choice([(90, 200, 255), (255, 190, 80), (120, 255, 160)]))


def _silhouette(d, x, y, s=1.0, fill=(8, 8, 14)):
    d.ellipse([x - 22 * s, y - 70 * s, x + 22 * s, y - 22 * s], fill=fill)
    d.rounded_rectangle([x - 55 * s, y - 25 * s, x + 55 * s, y + 90 * s], radius=int(30 * s), fill=fill)


def storyboard(scene: dict, out: Path, seed: int = 0) -> Path:
    rng = random.Random(seed)
    text = (scene["text"] + " " + scene["focus"]).lower()
    warm = any(w in text for w in ("resigned", "lost", "shattered", "threw", "walked out", "front-page"))
    top, bottom = ((24, 18, 40), (150, 80, 30)) if warm else ((6, 12, 34), (34, 60, 120))
    img = _gradient(top, bottom)
    d = ImageDraw.Draw(img, "RGBA")

    # spotlight
    glow = Image.new("L", (W, H), 0)
    ImageDraw.Draw(glow).ellipse([W * 0.2, -H * 0.3, W * 0.8, H * 0.9], fill=110)
    glow = glow.filter(ImageFilter.GaussianBlur(70))
    img.paste((255, 214, 150) if warm else (150, 190, 255), mask=glow.point(lambda v: v // 2))
    d = ImageDraw.Draw(img, "RGBA")

    if any(w in text for w in ("screen", "online", "headline", "front-page", "news")):
        d.rectangle([W * 0.18, 40, W * 0.82, 200], fill=(20, 40, 90), outline=(120, 170, 255), width=3)
        _board(d, W // 2, 190, 200, 120, (200, 210, 235, 255), (60, 80, 130, 255))
    if any(w in text for w in ("crowd", "audience", "fans", "hall", "packed")):
        for row in range(3):
            for k in range(14):
                _silhouette(d, 30 + k * 56 + (row % 2) * 28, H - 40 - row * 38, 0.35, (5, 5, 10, 230))
    if any(w in text for w in ("cabinet", "machine", "deep blue", "computer", "humming", "chips")):
        _cabinets(d, rng, W - 230, 140)
    if any(w in text for w in ("board", "piece", "knight", "move", "game", "chess", "table")):
        d.rectangle([W * 0.12, H * 0.70, W * 0.88, H * 0.74], fill=(70, 40, 20, 255))
        _board(d, W // 2 - 40, int(H * 0.70), 330, 120, (230, 220, 200, 255), (90, 60, 40, 255))
    if any(w in text for w in ("kasparov", "champion", "stood", "stared", "hands")):
        _silhouette(d, 150, int(H * 0.55), 1.4)
    if "clock" in text:
        d.ellipse([W * 0.66, H * 0.56, W * 0.66 + 50, H * 0.56 + 50], outline=(240, 240, 240), width=4)

    # film grain + vignette
    noise = Image.effect_noise((W, H), 22).convert("L")
    img = Image.blend(img, Image.merge("RGB", [noise] * 3), 0.06)
    vig = Image.new("L", (W, H), 0)
    ImageDraw.Draw(vig).ellipse([-W * 0.2, -H * 0.3, W * 1.2, H * 1.3], fill=255)
    img = Image.composite(img, Image.new("RGB", (W, H), (0, 0, 0)), vig.filter(ImageFilter.GaussianBlur(80)))

    d = ImageDraw.Draw(img, "RGBA")
    d.text((W - 150, 14), "STORYBOARD", font=_font(14), fill=(255, 255, 255, 120))
    img.save(out, optimize=True)
    return out


# --- real generators -------------------------------------------------------------

def openai_image(scene: dict, out: Path, seed: int = 0) -> Path:
    from openai import OpenAI

    model = os.environ.get("SCENE_READER_IMAGE_MODEL", "gpt-image-1")
    res = OpenAI().images.generate(model=model, prompt=scene["prompt"], size="1536x1024")
    out.write_bytes(base64.b64decode(res.data[0].b64_json))
    return out


_PIPE = None


def diffusers_image(scene: dict, out: Path, seed: int = 0) -> Path:
    global _PIPE
    import torch
    from diffusers import AutoPipelineForText2Image

    if _PIPE is None:
        model = os.environ.get("SCENE_READER_SD_MODEL", "stabilityai/sdxl-turbo")
        cuda = torch.cuda.is_available()
        _PIPE = AutoPipelineForText2Image.from_pretrained(
            model, torch_dtype=torch.float16 if cuda else torch.float32,
            variant="fp16" if cuda else None,
        )
        if cuda:
            _PIPE.enable_model_cpu_offload()  # keeps a 6 GB card from running out of memory
    g = torch.Generator().manual_seed(seed)
    image = _PIPE(prompt=scene["prompt"][:900], num_inference_steps=4, guidance_scale=0.0,
                  width=768, height=512, generator=g).images[0]
    image.save(out)
    return out


BACKENDS = {"storyboard": storyboard, "openai": openai_image, "diffusers": diffusers_image}


def render(backend: str, scene: dict, out: Path, seed: int = 0) -> Path:
    return BACKENDS[backend](scene, out, seed)
