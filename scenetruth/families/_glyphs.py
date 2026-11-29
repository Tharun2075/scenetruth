"""Bitmap text helpers: text is drawn with fontmode "1" (no antialiasing), so a word rendered at an
integer origin always yields the same ink bitmap. Re-derivation crops the ink from the PIXELS and
matches it against renderings of every candidate string; it must be a unique, near-exact match.
"""
from __future__ import annotations

from functools import lru_cache

import numpy as np
from PIL import Image, ImageDraw

from ..core import font

INK = (25, 25, 25)


def draw_text(draw: ImageDraw.ImageDraw, xy: tuple[int, int], text: str, size: int, fill=INK) -> None:
    """Draw ``text`` so that its ink box starts at ``xy`` (top-left)."""
    f = font(size)
    x0, y0, _, _ = f.getbbox(text)
    draw.fontmode = "1"
    draw.text((xy[0] - x0, xy[1] - y0), text, fill=fill, font=f)


def text_size(text: str, size: int) -> tuple[int, int]:
    x0, y0, x1, y1 = font(size).getbbox(text)
    return x1 - x0, y1 - y0


def ink(arr: np.ndarray, box: tuple[int, int, int, int]) -> np.ndarray | None:
    """Tight boolean ink bitmap of dark pixels inside box (x0, y0, x1, y1)."""
    x0, y0, x1, y1 = box
    m = arr[y0:y1, x0:x1, :3].astype(np.int32).sum(-1) < 330
    ys, xs = np.nonzero(m)
    if len(ys) == 0:
        return None
    return m[ys.min():ys.max() + 1, xs.min():xs.max() + 1]


@lru_cache(maxsize=None)
def _rendered(text: str, size: int) -> np.ndarray:
    w, h = text_size(text, size)
    im = Image.new("RGB", (w + 12, h + 12), (255, 255, 255))
    draw_text(ImageDraw.Draw(im), (6, 6), text, size, fill=(0, 0, 0))
    return ink(np.asarray(im), (0, 0, w + 12, h + 12))


def match(m: np.ndarray | None, candidates, size: int) -> str | None:
    """Unique best candidate whose rendering matches ``m``; None when ambiguous or no close match."""
    if m is None:
        return None
    scores = []
    for c in candidates:
        r = _rendered(c, size)
        if abs(r.shape[0] - m.shape[0]) > 1 or abs(r.shape[1] - m.shape[1]) > 1:
            continue
        h, w = max(r.shape[0], m.shape[0]), max(r.shape[1], m.shape[1])
        a = np.zeros((h, w), bool)
        b = np.zeros((h, w), bool)
        a[:m.shape[0], :m.shape[1]] = m
        b[:r.shape[0], :r.shape[1]] = r
        scores.append((int((a ^ b).sum()), c))
    if not scores:
        return None
    scores.sort()
    best, word = scores[0]
    n = int(m.sum())
    if best > max(2, 0.03 * n):
        return None
    if len(scores) > 1 and scores[1][0] < best + max(8, 0.1 * n):
        return None
    return word
