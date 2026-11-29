"""High-resolution DISPLAY renders of HMI tasks (video, deck, posters).

``render_hires(family, seed, index, attempt, difficulty, scale)`` re-runs the module's ``generate`` with
the exact rng the factory used and tees every draw call onto a second canvas ``scale`` times larger.
Coordinates, line widths and font sizes are scaled; text is anti-aliased at the large size. The seeded
degradation (scanlines, glare, contrast, downsample, noise) is replayed at scale with the same rng draws.

The 1x image built alongside is returned too and must equal the dataset image byte for byte; that is
the check that the large picture shows the very same scene. Nothing here feeds tasks or answers.
"""
from __future__ import annotations

import importlib
from contextlib import contextmanager
from functools import lru_cache

import numpy as np
from PIL import Image, ImageDraw, ImageFont

from .core import rng_for
from .families import _hmi as K


@lru_cache(maxsize=64)
def _font(path: str, size: int) -> ImageFont.FreeTypeFont:
    return ImageFont.truetype(path, size)


class _Tee:
    """Forwards each draw call to the 1x draw and a scaled copy to the large draw."""

    def __init__(self, small: ImageDraw.ImageDraw, big: ImageDraw.ImageDraw, k: int):
        object.__setattr__(self, "_s", small)
        object.__setattr__(self, "_b", big)
        object.__setattr__(self, "_k", k)
        big.fontmode = "L"

    def __setattr__(self, name, value):  # fontmode etc. steer the 1x pixels only
        setattr(self._s, name, value)

    def __getattr__(self, name):
        return getattr(self._s, name)

    # -- coordinate helpers
    def _pts(self, xy):
        k = self._k
        if len(xy) and isinstance(xy[0], (tuple, list)):
            return [((x + 0.5) * k - 0.5, (y + 0.5) * k - 0.5) for x, y in xy]
        return [(v + 0.5) * k - 0.5 for v in xy]

    def _box(self, xy):
        k = self._k
        if len(xy) == 2 and isinstance(xy[0], (tuple, list)):
            (x0, y0), (x1, y1) = xy
        else:
            x0, y0, x1, y1 = xy
        return [x0 * k, y0 * k, x1 * k + k - 1, y1 * k + k - 1]

    def _poly(self, xy):
        k = self._k
        if len(xy) and isinstance(xy[0], (tuple, list)):
            return [(x * k, y * k) for x, y in xy]
        return [v * k for v in xy]

    def _w(self, kw):
        kw = dict(kw)
        if "width" in kw:
            kw["width"] = max(1, int(round(kw["width"] * self._k)))
        elif "outline" in kw and kw["outline"] is not None:
            kw["width"] = self._k
        return kw

    # -- draw calls used by the HMI modules
    def rectangle(self, xy, **kw):
        self._s.rectangle(xy, **kw)
        self._b.rectangle(self._box(xy), **self._w(kw))

    def rounded_rectangle(self, xy, radius=0, **kw):
        self._s.rounded_rectangle(xy, radius, **kw)
        self._b.rounded_rectangle(self._box(xy), radius * self._k, **self._w(kw))

    def ellipse(self, xy, **kw):
        self._s.ellipse(xy, **kw)
        self._b.ellipse(self._box(xy), **self._w(kw))

    def arc(self, xy, start, end, **kw):
        self._s.arc(xy, start, end, **kw)
        kw = dict(kw)
        kw["width"] = max(1, int(round(kw.get("width", 1) * self._k)))
        self._b.arc(self._box(xy), start, end, **kw)

    def polygon(self, xy, **kw):
        self._s.polygon(xy, **kw)
        self._b.polygon(self._poly(xy), **self._w(kw))

    def line(self, xy, **kw):
        self._s.line(xy, **kw)
        kw = dict(kw)
        kw["width"] = max(1, int(round(kw.get("width", 1) * self._k)))
        self._b.line(self._pts(xy), **kw)

    def point(self, xy, **kw):
        self._s.point(xy, **kw)
        pts = xy if len(xy) and isinstance(xy[0], (tuple, list)) else [tuple(xy[i:i + 2]) for i in range(0, len(xy), 2)]
        for x, y in pts:
            self._b.rectangle(self._box((x, y, x, y)), fill=kw.get("fill"))

    def text(self, xy, text, fill=None, font=None, anchor=None, **kw):
        self._s.text(xy, text, fill=fill, font=font, anchor=anchor, **kw)
        big = _font(font.path, font.size * self._k)
        self._b.text((xy[0] * self._k, xy[1] * self._k), text, fill=fill, font=big, anchor=anchor, **kw)


def _degrade_scaled(big: Image.Image, rng_state: dict, difficulty: int, k: int) -> Image.Image:
    """Replay K.degrade's rng draws in the same order, applied to the k-times canvas."""
    rng = np.random.Generator(np.random.PCG64())
    rng.bit_generator.state = rng_state
    a = np.asarray(big, np.float64)
    hgt, wid = a.shape[:2]
    lvl = min(4, max(0, difficulty - 1))
    if lvl >= 1 and rng.random() < 0.7:
        s = float(rng.uniform(0.04, 0.05 + 0.025 * lvl))
        rows = (np.arange(hgt) // k) % 3 == 0
        a[rows] *= (1 - s)
    if lvl >= 2 and rng.random() < 0.7:
        g = float(rng.uniform(10, 10 + 8 * lvl))
        cx, cy = float(rng.uniform(0, wid / k)) * k, float(rng.uniform(0, hgt / k)) * k
        yy, xx = np.mgrid[0:hgt, 0:wid]
        rr = np.sqrt((xx - cx) ** 2 + (yy - cy) ** 2) / np.hypot(wid, hgt)
        a += (g * np.clip(1 - 1.6 * rr, 0, 1))[..., None]
    if lvl >= 2 and rng.random() < 0.6:
        c = float(rng.uniform(1 - 0.06 * lvl, 0.98))
        m = a.mean()
        a = m + (a - m) * c
    if lvl >= 3 and rng.random() < 0.5:
        s = float(rng.choice([0.85, 0.8]))
        im = Image.fromarray(np.clip(a, 0, 255).astype(np.uint8))
        small = im.resize((int(wid * s), int(hgt * s)), Image.BILINEAR)
        a = np.asarray(small.resize((wid, hgt), Image.BILINEAR), np.float64)
    if lvl >= 1:
        sig = float(rng.uniform(1.0, 1.5 + 1.0 * lvl))
        # same strength as the 1x noise, drawn per large pixel from a fixed seed
        fine = np.random.default_rng(int(sig * 1e6)).normal(0, sig, a.shape).clip(-3 * sig, 3 * sig)
        a += fine
    return Image.fromarray(np.clip(np.rint(a), 0, 255).astype(np.uint8))


@contextmanager
def _patched(k: int, out: dict):
    orig_chassis, orig_degrade = K.chassis, K.degrade

    def chassis(rng, theme, title, screen, w=K.W, h=K.H, **kw):
        # build both canvases, then let the original chassis draw through the tee
        real_new, real_draw = K.Image.new, K.ImageDraw.Draw
        pair = {}

        class _ImageNS:
            def __getattr__(self, n):
                return getattr(Image, n)

            def new(self, mode, size, color=0):
                s = real_new(mode, size, color)
                pair["small"] = s
                pair["big"] = real_new(mode, (size[0] * k, size[1] * k), color)
                return s

        class _DrawNS:
            def __getattr__(self, n):
                return getattr(ImageDraw, n)

            def Draw(self, im, *a):
                if im is pair.get("small"):
                    return _Tee(real_draw(im), real_draw(pair["big"]), k)
                return real_draw(im, *a)

        K.Image, K.ImageDraw = _ImageNS(), _DrawNS()
        try:
            img, d, box = orig_chassis(rng, theme, title, screen, w, h, **kw)
        finally:
            K.Image, K.ImageDraw = Image, ImageDraw
        out.setdefault("pairs", {})[id(img)] = pair["big"]
        return img, d, box

    def degrade(img, rng, difficulty):
        state = rng.bit_generator.state
        res = orig_degrade(img, rng, difficulty)
        big = out["pairs"][id(img)]
        out["big"] = _degrade_scaled(big, state, difficulty, k)
        return res

    K.chassis, K.degrade = chassis, degrade
    try:
        yield
    finally:
        K.chassis, K.degrade = orig_chassis, orig_degrade


def render_hires(family: str, seed: int, index: int, attempt: int, difficulty: int, scale: int = 5):
    """Returns (small_1x_image, large_image). The small image equals the dataset render."""
    mod = importlib.import_module(f"scenetruth.families.{family}")
    out: dict = {}
    with _patched(scale, out):
        inst = mod.generate(rng_for(seed, family, index, attempt), difficulty)
    return inst.image, out["big"]
