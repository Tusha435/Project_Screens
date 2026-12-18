"""Replay real chess games with narration: move data for the web board (and the video).

    python -m scene_reader replay matches/deep_blue_1997.yaml --out docs/replay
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
