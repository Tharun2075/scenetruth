"""Shared building blocks: seeded RNG, palette, fonts, shape drawing, deterministic PNG encoding.

Determinism contract: every pixel comes from a numpy Generator(PCG64) seeded from
(run seed, family, index, attempt) plus pinned Pillow/matplotlib and a bundled
DejaVu font. PNGs are written with no metadata chunks (no time, no DPI, no text).
"""
from __future__ import annotations

import hashlib
import io
from dataclasses import dataclass, field
from functools import lru_cache
from pathlib import Path
from typing import Any

import numpy as np
from PIL import Image, ImageDraw, ImageFont

ASSETS = Path(__file__).parent / "assets"
FONT_PATH = ASSETS / "DejaVuSans.ttf"
FONT_BOLD_PATH = ASSETS / "DejaVuSans-Bold.ttf"

# Generic families (v1). Still importable and tested; no longer in the default set.
LEGACY_FAMILIES = ["counting", "spatial", "chart", "gauge", "text", "binding", "spotdiff", "grid"]
# Industrial control-room HMI / SCADA modules: the default set.
HMI_FAMILIES = ["hmi_gauge", "hmi_trend", "hmi_pid_count", "hmi_annunciator", "hmi_lcd",
                "hmi_shift_diff", "hmi_alarm_log"]
# Order is part of the seed derivation (rng_for): append only, never reorder.
ALL_FAMILIES = LEGACY_FAMILIES + HMI_FAMILIES
FAMILIES = list(HMI_FAMILIES)
MAX_DIFFICULTY = 14  # 11..14 = the B21 hard levels; global dial cap; each family's own top is max(LEVELS) (families.max_difficulty)
FAMILY_SETS = {"legacy": LEGACY_FAMILIES, "hmi": HMI_FAMILIES, "all": ALL_FAMILIES}


def resolve_families(spec: str) -> list:
    """'legacy' | 'hmi' | 'all' | comma list of family names -> list of names (ValueError on unknown)."""
    out = []
    for part in [x.strip() for x in spec.split(",") if x.strip()]:
        for f in FAMILY_SETS.get(part, [part]):
            if f not in ALL_FAMILIES:
                raise ValueError(f"unknown family {f!r}; choose legacy|hmi|all or from {ALL_FAMILIES}")
            if f not in out:
                out.append(f)
    return out

# Flat, well-separated colours (min pairwise RGB distance > 90) so pixel-level
# re-derivation can classify them even with the difficulty-5 noise (|n| <= 18).
PALETTE: dict[str, tuple[int, int, int]] = {
    "red": (215, 38, 38),
    "green": (34, 160, 64),
    "blue": (38, 84, 222),
    "yellow": (238, 200, 24),
    "purple": (146, 56, 188),
    "orange": (246, 128, 16),
    "cyan": (30, 190, 210),
    "brown": (130, 80, 30),
}
from scenetruth.families._scene import BACKGROUND  # noqa: E402  task-image pixels, not UI colour
SHAPES = ["circle", "square", "triangle", "diamond"]


class Reject(Exception):
    """Raised when a candidate scene/question cannot be verified unambiguously.

    The factory then retries with the next attempt seed; answers are never patched.
    """


@dataclass
class QA:
    template: str
    question: str
    answer_type: str  # 'int' | 'choice' | 'str'
    answer: Any
    choices: list[str] | None = None
    tolerance: float = 0  # absolute tolerance for 'int' (and minutes for norm='time')
    norm: str | None = None  # optional special normaliser, e.g. 'time'
    params: dict = field(default_factory=dict)  # template arguments; family.answer(facts, params) recomputes


@dataclass
class Instance:
    """A rendered scene plus its scene graph and candidate questions."""

    image: Image.Image
    scene: dict  # JSON-serialisable scene graph (the single source of truth)
    qas: list[QA]
    mask: Image.Image | None = None  # optional per-object id layer (mode 'I;16'), id+1 per pixel
    extra: dict = field(default_factory=dict)


def rng_for(seed: int, family: str, index: int, attempt: int = 0) -> np.random.Generator:
    ss = np.random.SeedSequence(entropy=int(seed), spawn_key=(ALL_FAMILIES.index(family), int(index), int(attempt)))
    return np.random.Generator(np.random.PCG64(ss))


@lru_cache(maxsize=64)
def font(size: int, bold: bool = False) -> ImageFont.FreeTypeFont:
    return ImageFont.truetype(str(FONT_BOLD_PATH if bold else FONT_PATH), size)


@lru_cache(maxsize=1)
def words() -> list[str]:
    return [w.strip() for w in (ASSETS / "words.txt").read_text().split() if w.strip()]


def png_bytes(img: Image.Image) -> bytes:
    buf = io.BytesIO()
    img.save(buf, format="PNG", compress_level=6, optimize=False)
    return buf.getvalue()


def sha256(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def pixel_sha256(img: Image.Image) -> str:
    """Hash of decoded pixels: stable even if a different zlib packs the PNG differently."""
    h = hashlib.sha256(f"{img.mode}:{img.size}".encode())
    h.update(img.tobytes())
    return h.hexdigest()


def shape_points(kind: str, cx: float, cy: float, s: float) -> list[tuple[float, float]]:
    h = s / 2
    if kind == "triangle":
        return [(cx, cy - h), (cx + h, cy + h), (cx - h, cy + h)]
    if kind == "diamond":
        return [(cx, cy - h), (cx + h, cy), (cx, cy + h), (cx - h, cy)]
    raise ValueError(kind)


def draw_shape(draw: ImageDraw.ImageDraw, kind: str, cx: float, cy: float, s: float, fill) -> None:
    """Draw a filled shape of full width ``s`` centred at (cx, cy). No anti-aliasing."""
    h = s / 2
    box = [round(cx - h), round(cy - h), round(cx + h), round(cy + h)]
    if kind == "circle":
        draw.ellipse(box, fill=fill)
    elif kind == "square":
        draw.rectangle(box, fill=fill)
    else:
        draw.polygon([(round(x), round(y)) for x, y in shape_points(kind, cx, cy, s)], fill=fill)


def add_noise(img: Image.Image, rng: np.random.Generator, sigma: float, clip: int = 18) -> Image.Image:
    if sigma <= 0:
        return img
    a = np.asarray(img, dtype=np.int16)
    n = np.clip(np.rint(rng.normal(0, sigma, a.shape)), -clip, clip).astype(np.int16)
    return Image.fromarray(np.clip(a + n, 0, 255).astype(np.uint8), "RGB")


def colour_mask(arr: np.ndarray, rgb: tuple[int, int, int], tol: float = 40) -> np.ndarray:
    """Boolean mask of pixels within ``tol`` (Euclidean RGB) of ``rgb``."""
    d = arr[..., :3].astype(np.int32) - np.array(rgb, dtype=np.int32)
    return (d * d).sum(-1) <= tol * tol


def nearest_palette(rgb) -> str:
    best, bd = None, 1e18
    for name, c in PALETTE.items():
        d = sum((int(a) - b) ** 2 for a, b in zip(rgb, c))
        if d < bd:
            best, bd = name, d
    return best


def pick(rng: np.random.Generator, seq, k: int | None = None, replace: bool = False):
    """Deterministic choice over a Python sequence (returns items, not numpy scalars)."""
    seq = list(seq)
    if k is None:
        return seq[int(rng.integers(len(seq)))]
    idx = rng.choice(len(seq), size=k, replace=replace)
    return [seq[int(i)] for i in idx]


def options(rng: np.random.Generator, correct, pool, k: int = 4) -> list:
    """``k`` shuffled options containing ``correct`` plus distinct distractors from ``pool``."""
    others = [p for p in dict.fromkeys(pool) if p != correct]
    chosen = pick(rng, others, min(k - 1, len(others))) + [correct]
    order = rng.permutation(len(chosen))
    return [chosen[int(i)] for i in order]


def plural(word: str, n: int = 2) -> str:
    if n == 1:
        return word
    return word + ("es" if word.endswith(("s", "x", "ch", "sh")) else "s")


def components(mask: np.ndarray, min_area: int = 40) -> list[dict]:
    """Connected components (8-connectivity) of a boolean mask, sorted by (top, left)."""
    from scipy import ndimage

    lab, n = ndimage.label(mask, structure=np.ones((3, 3), bool))
    out = []
    for i, sl in enumerate(ndimage.find_objects(lab), start=1):
        if sl is None:
            continue
        m = lab[sl] == i
        area = int(m.sum())
        if area < min_area:
            continue
        ys, xs = np.nonzero(m)
        out.append({
            "mask": m, "slice": sl, "area": area,
            "bbox": (sl[1].start, sl[0].start, sl[1].stop, sl[0].stop),  # x0, y0, x1, y1
            "cx": float(xs.mean() + sl[1].start), "cy": float(ys.mean() + sl[0].start),
        })
    out.sort(key=lambda c: (c["bbox"][1], c["bbox"][0]))
    return out


def place(rng: np.random.Generator, sizes: list[float], w: int, h: int, gap: float, margin: float = 8,
          tries: int = 400) -> list[tuple[float, float]]:
    """Non-overlapping centres for square footprints of the given sizes (Chebyshev gap). Raises Reject."""
    pts: list[tuple[float, float, float]] = []
    for s in sizes:
        for _ in range(tries):
            x = float(rng.uniform(margin + s / 2, w - margin - s / 2))
            y = float(rng.uniform(margin + s / 2, h - margin - s / 2))
            if all(max(abs(x - px), abs(y - py)) >= (s + ps) / 2 + gap for px, py, ps in pts):
                pts.append((round(x), round(y), s))
                break
        else:
            raise Reject("placement failed")
    return [(p[0], p[1]) for p in pts]


def blank(w: int, h: int, color=BACKGROUND) -> Image.Image:
    return Image.new("RGB", (w, h), color)
