"""Original illustrations of the two players, drawn in code (no photos).

    python -m scene_reader.portraits assets/

Writes assets/kasparov.png and assets/deep_blue.png (960x720). The style is an
editorial ink-and-gouache look: flat shapes, dark ink outlines, paper grain.
"""
from __future__ import annotations

import io
import random
import sys
from pathlib import Path

import cairosvg
from PIL import Image, ImageChops, ImageDraw, ImageFilter

W, H = 960, 720
INK = "#1a120d"


def _png(svg: str) -> Image.Image:
    return Image.open(io.BytesIO(cairosvg.svg2png(bytestring=svg.encode(), output_width=W, output_height=H))).convert("RGB")


def paper(img: Image.Image, seed: int = 1, warmth=(244, 232, 210)) -> Image.Image:
    """Grain, uneven pigment and a soft vignette so it reads as painted, not rendered."""
    rnd = random.Random(seed)
    w, h = img.size
    fine = Image.effect_noise((w, h), 28).convert("L")
    blot = Image.effect_noise((w // 8, h // 8), 60).convert("L").resize((w, h), Image.BICUBIC).filter(ImageFilter.GaussianBlur(6))
    tex = ImageChops.blend(fine, blot, 0.5)
    tinted = Image.merge("RGB", [tex.point(lambda v, c=c: int(v * c / 255)) for c in warmth])
    out = ImageChops.multiply(img, Image.blend(Image.new("RGB", (w, h), (255, 255, 255)), tinted, 0.22))
    vig = Image.new("L", (w, h), 0)
    ImageDraw.Draw(vig).ellipse([-w * 0.15, -h * 0.2, w * 1.15, h * 1.2], fill=255)
    vig = vig.filter(ImageFilter.GaussianBlur(90))
    out = Image.composite(out, ImageChops.multiply(out, Image.new("RGB", (w, h), (120, 100, 90))), vig)
    # a few stray ink flecks
    d = ImageDraw.Draw(out)
    for _ in range(40):
        x, y, r = rnd.randint(0, w), rnd.randint(0, h), rnd.uniform(0.6, 1.8)
        d.ellipse([x - r, y - r, x + r, y + r], fill=(30, 22, 16))
    return out


def _board_polys(x0, x1, y_far, y_near, spread, rows=4, cols=8, light="#e9dcc0", dark="#6d4b2f"):
    out = []
    for r in range(rows):
        t0, t1 = r / rows, (r + 1) / rows
        ya, yb = y_far + (y_near - y_far) * t0, y_far + (y_near - y_far) * t1
        la, lb = x0 - spread * t0, x0 - spread * t1
        ra, rb = x1 + spread * t0, x1 + spread * t1
        for c in range(cols):
            p = [
                (la + (ra - la) * c / cols, ya), (la + (ra - la) * (c + 1) / cols, ya),
                (lb + (rb - lb) * (c + 1) / cols, yb), (lb + (rb - lb) * c / cols, yb),
            ]
            pts = " ".join(f"{x:.1f},{y:.1f}" for x, y in p)
            out.append(f'<polygon points="{pts}" fill="{light if (r + c) % 2 else dark}"/>')
    return "\n".join(out)


def kasparov_svg() -> str:
    hair = "".join(
        f'<circle cx="{cx}" cy="{cy}" r="{r}" fill="#1b1310"/>'
        for cx, cy, r in [
            (400, 250, 34), (425, 215, 36), (458, 196, 38), (495, 192, 38), (530, 205, 36),
            (560, 232, 32), (575, 265, 26), (392, 285, 24), (444, 208, 30), (512, 196, 30),
        ]
    )
    curls = "".join(
        f'<path d="M{x} {y} q 10 -14 22 0" stroke="#3a2a20" stroke-width="4" fill="none" stroke-linecap="round"/>'
        for x, y in [(410, 238), (440, 210), (472, 196), (505, 200), (535, 214), (556, 242), (395, 272)]
    )
    return f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}">
  <defs>
    <radialGradient id="bg" cx="0.5" cy="0.32" r="0.8">
      <stop offset="0" stop-color="#b07a46"/><stop offset="0.45" stop-color="#5b3a22"/><stop offset="1" stop-color="#1c120c"/>
    </radialGradient>
    <linearGradient id="suit" x1="0" y1="0" x2="1" y2="1">
      <stop offset="0" stop-color="#2c3346"/><stop offset="1" stop-color="#141824"/>
    </linearGradient>
    <linearGradient id="skin" x1="0" y1="0" x2="1" y2="0">
      <stop offset="0" stop-color="#e3b08a"/><stop offset="1" stop-color="#b98260"/>
    </linearGradient>
    <linearGradient id="table" x1="0" y1="0" x2="0" y2="1">
      <stop offset="0" stop-color="#4a2c18"/><stop offset="1" stop-color="#26160c"/>
    </linearGradient>
  </defs>
  <rect width="{W}" height="{H}" fill="url(#bg)"/>
  <!-- a soft stage light behind the head -->
  <ellipse cx="480" cy="250" rx="300" ry="220" fill="#f3c58a" opacity="0.04"/>
  <ellipse cx="480" cy="250" rx="272" ry="200" fill="#f3c58a" opacity="0.04"/>
  <ellipse cx="480" cy="250" rx="244" ry="180" fill="#f3c58a" opacity="0.04"/>
  <ellipse cx="480" cy="250" rx="216" ry="160" fill="#f3c58a" opacity="0.04"/>
  <ellipse cx="480" cy="250" rx="188" ry="140" fill="#f3c58a" opacity="0.04"/>
  <ellipse cx="480" cy="250" rx="160" ry="120" fill="#f3c58a" opacity="0.04"/>
  <ellipse cx="480" cy="250" rx="132" ry="100" fill="#f3c58a" opacity="0.04"/>
  <ellipse cx="480" cy="250" rx="104" ry="80" fill="#f3c58a" opacity="0.04"/>

  <!-- far audience hint -->
  <g fill="#120b07" opacity="0.55">
    <circle cx="90" cy="420" r="26"/><rect x="58" y="440" width="64" height="120" rx="26"/>
    <circle cx="170" cy="430" r="22"/><rect x="142" y="448" width="56" height="110" rx="22"/>
    <circle cx="830" cy="420" r="26"/><rect x="798" y="440" width="64" height="120" rx="26"/>
    <circle cx="900" cy="436" r="20"/><rect x="874" y="452" width="52" height="100" rx="20"/>
  </g>
  <!-- body -->
  <path d="M230 720 C 250 600, 300 520, 380 492 L 580 492 C 660 520, 710 600, 730 720 Z"
        fill="url(#suit)" stroke="{INK}" stroke-width="5"/>
  <path d="M432 492 L 480 590 L 528 492 Z" fill="#efe9de" stroke="{INK}" stroke-width="4"/>
  <path d="M470 500 L 490 500 L 500 590 L 480 612 L 460 590 Z" fill="#7a1f24" stroke="{INK}" stroke-width="4"/>
  <path d="M380 492 L 452 600 L 432 492 Z" fill="#20263a" stroke="{INK}" stroke-width="4"/>
  <path d="M580 492 L 508 600 L 528 492 Z" fill="#20263a" stroke="{INK}" stroke-width="4"/>
  <!-- neck -->
  <path d="M440 400 L 440 492 L 520 492 L 520 400 Z" fill="#b98260" stroke="{INK}" stroke-width="4"/>
  <!-- ears -->
  <ellipse cx="386" cy="322" rx="16" ry="28" fill="#c98f6a" stroke="{INK}" stroke-width="4"/>
  <ellipse cx="574" cy="322" rx="16" ry="28" fill="#b57c5a" stroke="{INK}" stroke-width="4"/>
  <!-- head -->
  <path d="M388 300 C 384 220, 430 190, 480 190 C 532 190, 576 222, 572 300
           C 570 370, 540 432, 480 440 C 420 432, 390 372, 388 300 Z"
        fill="url(#skin)" stroke="{INK}" stroke-width="5"/>
  <!-- shadow side of face -->
  <path d="M520 220 C 560 240, 572 300, 566 340 C 556 392, 530 428, 490 438 C 540 400, 552 320, 520 220 Z"
        fill="#8f5a3e" opacity="0.35"/>
  {hair}{curls}
  <!-- heavy brows, pulled down in concentration -->
  <path d="M412 288 Q 438 276 466 296" stroke="{INK}" stroke-width="13" fill="none" stroke-linecap="round"/>
  <path d="M496 296 Q 524 276 550 288" stroke="{INK}" stroke-width="13" fill="none" stroke-linecap="round"/>
  <!-- eyes looking down at the board -->
  <path d="M420 318 Q 440 312 460 318" stroke="{INK}" stroke-width="5" fill="none" stroke-linecap="round"/>
  <path d="M502 318 Q 522 312 542 318" stroke="{INK}" stroke-width="5" fill="none" stroke-linecap="round"/>
  <ellipse cx="441" cy="323" rx="7" ry="4" fill="{INK}"/>
  <ellipse cx="522" cy="323" rx="7" ry="4" fill="{INK}"/>
  <!-- nose and mouth -->
  <path d="M482 312 Q 470 360 474 372 Q 486 380 498 372" stroke="{INK}" stroke-width="4" fill="none" stroke-linecap="round"/>
  <path d="M452 408 Q 480 398 508 408" stroke="{INK}" stroke-width="5" fill="none" stroke-linecap="round"/>
  <path d="M458 414 Q 480 420 502 414" stroke="#7d4b35" stroke-width="3" fill="none" opacity="0.7"/>
  <!-- hand pressed to the temple, the famous worried pose -->
  <path d="M640 720 C 650 620, 640 520, 612 430 L 668 418 C 700 520, 716 620, 712 720 Z"
        fill="#1d2232" stroke="{INK}" stroke-width="5"/>
  <path d="M598 438 C 580 410, 560 362, 562 318 C 564 290, 590 282, 604 300
           C 610 270, 640 268, 646 296 C 660 286, 682 300, 676 330 C 672 372, 664 410, 656 440 Z"
        fill="url(#skin)" stroke="{INK}" stroke-width="5"/>
  <path d="M604 300 C 606 340, 610 380, 614 420" stroke="{INK}" stroke-width="3" fill="none"/>
  <path d="M646 296 C 642 340, 640 380, 636 424" stroke="{INK}" stroke-width="3" fill="none"/>
  <!-- table and board in the foreground -->
  <path d="M0 610 L {W} 610 L {W} {H} L 0 {H} Z" fill="url(#table)" stroke="{INK}" stroke-width="4"/>
  {_board_polys(300, 660, 618, 720, 90)}
  <path d="M300 618 L 660 618 L 750 720 L 210 720 Z" fill="none" stroke="{INK}" stroke-width="4"/>
  <!-- two pieces -->
  <g stroke="{INK}" stroke-width="4">
    <path d="M405 662 q -4 -26 10 -34 q -10 -12 4 -20 q 14 8 4 20 q 14 8 10 34 Z" fill="#f1e7d3"/>
    <rect x="398" y="660" width="40" height="10" rx="3" fill="#f1e7d3"/>
    <path d="M560 668 q -6 -30 12 -42 q -12 -16 6 -24 q 18 8 6 24 q 18 12 12 42 Z" fill="#1c1612"/>
    <rect x="552" y="666" width="50" height="11" rx="3" fill="#1c1612"/>
  </g>
</svg>"""


def deep_blue_svg() -> str:
    rnd = random.Random(7)

    def leds(x, y, w, h, n):
        cols = ["#6fd3ff", "#ffbe50", "#7dffa6", "#6fd3ff", "#6fd3ff"]
        return "".join(
            f'<rect x="{x + rnd.uniform(0, w):.1f}" y="{y + rnd.uniform(0, h):.1f}" width="5" height="3" fill="{rnd.choice(cols)}" opacity="{rnd.uniform(0.5, 1):.2f}"/>'
            for _ in range(n)
        )

    def cabinet(x, y, w, h, depth, label):
        return f"""
    <path d="M{x + w} {y} L {x + w + depth} {y - depth * 0.5} L {x + w + depth} {y + h - depth * 0.5} L {x + w} {y + h} Z"
          fill="#07080d" stroke="{INK}" stroke-width="4"/>
    <path d="M{x} {y} L {x + depth} {y - depth * 0.5} L {x + w + depth} {y - depth * 0.5} L {x + w} {y} Z"
          fill="#262c40" stroke="{INK}" stroke-width="4"/>
    <rect x="{x}" y="{y}" width="{w}" height="{h}" fill="url(#cab)" stroke="{INK}" stroke-width="5"/>
    <rect x="{x + 14}" y="{y + 18}" width="{w - 28}" height="46" fill="#1f4fd0" stroke="{INK}" stroke-width="3"/>
    <text x="{x + w / 2}" y="{y + 50}" fill="#e8eefc" font-family="Anton, sans-serif" font-size="26"
          text-anchor="middle" letter-spacing="3">{label}</text>
    <rect x="{x + 14}" y="{y + 84}" width="{w - 28}" height="{h - 120}" fill="#0b0d16" stroke="#2c3550" stroke-width="2"/>
    {leds(x + 22, y + 94, w - 50, h - 140, 70)}
    {''.join(f'<line x1="{x + 14}" y1="{y + 84 + k * (h - 120) / 6:.0f}" x2="{x + w - 14}" y2="{y + 84 + k * (h - 120) / 6:.0f}" stroke="#20283e" stroke-width="2"/>' for k in range(1, 6))}"""

    return f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}">
  <defs>
    <radialGradient id="bg" cx="0.55" cy="0.35" r="0.85">
      <stop offset="0" stop-color="#3a5fae"/><stop offset="0.5" stop-color="#16244a"/><stop offset="1" stop-color="#070a16"/>
    </radialGradient>
    <linearGradient id="cab" x1="0" y1="0" x2="1" y2="0">
      <stop offset="0" stop-color="#191c28"/><stop offset="0.5" stop-color="#0e1019"/><stop offset="1" stop-color="#151824"/>
    </linearGradient>
    <linearGradient id="floor" x1="0" y1="0" x2="0" y2="1">
      <stop offset="0" stop-color="#1a2342"/><stop offset="1" stop-color="#080b16"/>
    </linearGradient>
  </defs>
  <rect width="{W}" height="{H}" fill="url(#bg)"/>
  <ellipse cx="520" cy="250" rx="340" ry="230" fill="#7fa6ff" opacity="0.03"/>
  <ellipse cx="520" cy="250" rx="310" ry="210" fill="#7fa6ff" opacity="0.03"/>
  <ellipse cx="520" cy="250" rx="280" ry="190" fill="#7fa6ff" opacity="0.03"/>
  <ellipse cx="520" cy="250" rx="250" ry="170" fill="#7fa6ff" opacity="0.03"/>
  <ellipse cx="520" cy="250" rx="220" ry="150" fill="#7fa6ff" opacity="0.03"/>
  <ellipse cx="520" cy="250" rx="190" ry="130" fill="#7fa6ff" opacity="0.03"/>
  <ellipse cx="520" cy="250" rx="160" ry="110" fill="#7fa6ff" opacity="0.03"/>
  <ellipse cx="520" cy="250" rx="130" ry="90" fill="#7fa6ff" opacity="0.03"/>

  <path d="M0 600 L {W} 600 L {W} {H} L 0 {H} Z" fill="url(#floor)"/>
  <line x1="0" y1="600" x2="{W}" y2="600" stroke="{INK}" stroke-width="4"/>
  <!-- light pools on the floor -->
  <ellipse cx="470" cy="650" rx="300" ry="34" fill="#6fd3ff" opacity="0.08"/>
  {cabinet(330, 130, 170, 470, 46, "DEEP")}
  {cabinet(560, 150, 170, 450, 46, "BLUE")}
  <!-- cables -->
  <path d="M500 590 C 520 640, 560 640, 590 600" stroke="#05060a" stroke-width="10" fill="none"/>
  <path d="M480 600 C 420 660, 300 650, 250 610" stroke="#05060a" stroke-width="8" fill="none"/>
  <!-- operator's desk with a terminal showing a board -->
  <path d="M60 540 L 300 540 L 300 556 L 60 556 Z" fill="#3a2716" stroke="{INK}" stroke-width="4"/>
  <path d="M80 556 L 90 640 M 280 556 L 270 640" stroke="{INK}" stroke-width="8"/>
  <path d="M100 420 L 260 420 L 266 528 L 94 528 Z" fill="#c9c1ad" stroke="{INK}" stroke-width="5"/>
  <rect x="112" y="432" width="136" height="82" fill="#0c1a36" stroke="{INK}" stroke-width="3"/>
  {''.join(f'<rect x="{150 + (c * 8)}" y="{440 + (r * 8)}" width="8" height="8" fill="{"#dfe8ff" if (r + c) % 2 else "#3d6ad8"}"/>' for r in range(8) for c in range(8))}
  <path d="M160 528 L 200 528 L 206 540 L 154 540 Z" fill="#b5ad98" stroke="{INK}" stroke-width="3"/>
  <path d="M110 540 L 250 540 L 244 534 L 116 534 Z" fill="#d6cfbd" stroke="{INK}" stroke-width="2"/>
</svg>"""


def render(out_dir: str | Path = "assets") -> list[Path]:
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    k = paper(_png(kasparov_svg()), seed=3)
    d = paper(_png(deep_blue_svg()), seed=5, warmth=(225, 232, 244))
    paths = [out / "kasparov.png", out / "deep_blue.png"]
    k.save(paths[0], optimize=True)
    d.save(paths[1], optimize=True)
    return paths


if __name__ == "__main__":
    for p in render(sys.argv[1] if len(sys.argv) > 1 else "assets"):
        print("wrote", p)
