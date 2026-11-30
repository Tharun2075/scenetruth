"""Shared pixel-reading primitives for the independent HMI truth audit.

Independence rule: nothing here imports scenetruth.families, scenetruth._hmi or the factory.  The only
shared knowledge is the published render spec, copied below as literals (each one marked COPIED with
its meaning).  Text is read with our own glyph-template matcher built from the font *file* shipped in
scenetruth/assets (the font is data, not generator code); 7-segment readouts are read from segment
centres computed from the copied geometry ratios.
"""
from __future__ import annotations

import re
from functools import lru_cache
from pathlib import Path

import numpy as np
from scipy import ndimage
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[2]
FONT_REGULAR = ROOT / "scenetruth" / "assets" / "DejaVuSansMono.ttf"
FONT_BOLD = ROOT / "scenetruth" / "assets" / "DejaVuSansMono-Bold.ttf"

# COPIED render spec ------------------------------------------------------------------------------
W, H = 768, 480                      # COPIED canvas size
HEADER_H, FOOTER_H = 30, 24          # COPIED header / footer bar heights
ALARM = (226, 36, 36)                # COPIED ISA-101 status colours
WARN = (244, 178, 20)
OK = (36, 176, 76)
CYAN = (40, 200, 220)
SEG_COLOURS = {"red": (255, 64, 48), "green": (60, 255, 110), "amber": (255, 180, 30), "cyan": (70, 220, 255)}
THEMES = {                           # COPIED theme palettes (backgrounds, text, display well)
    "dark": dict(bg=(30, 36, 43), face=(40, 48, 57), header=(20, 25, 31), text=(208, 214, 220),
                 header_text=(222, 228, 234), dim=(120, 130, 140), well=(12, 15, 18), pipe=(150, 160, 170)),
    "light": dict(bg=(192, 196, 200), face=(212, 215, 218), header=(52, 62, 74), text=(22, 26, 30),
                  header_text=(236, 240, 244), dim=(110, 116, 122), well=(18, 22, 26), pipe=(70, 78, 86)),
}
CHARSET = "ABCDEFGHIJKLMNPQRSTUVWXYZ0123456789-.:/%#"   # COPIED glyph set used by the screens (no 'O')
# COPIED 7-segment geometry ratios (fractions of digit height h)
SEG_W, SEG_T, SEG_PITCH = 0.52, 0.13, 0.74
WELL_H, WELL_PAD, ORG_DX, ORG_DY = 1.36, 0.3, 0.2, 0.18
SEGS = {"0": "abcdef", "1": "bc", "2": "abged", "3": "abgcd", "4": "fgbc", "5": "afgcd", "6": "afgedc",
        "7": "abc", "8": "abcdefg", "9": "abcdfg", "-": "g", " ": ""}   # COPIED standard 7-seg map
SEG_LOOKUP = {frozenset(v): k for k, v in SEGS.items()}
# --------------------------------------------------------------------------------------------------

TAG_RE = re.compile(r"\b[A-Z]{2}-\d{3}[ABC]?\b")
TIME_RE = re.compile(r"\b(\d{2}):(\d{2})\b")
LETTERS = "ABCDEFGHIJKLMNPQRSTUVWXYZ"
DIGITS = "0123456789"
CLASS = {"A": LETTERS, "9": DIGITS, "s": "ABC", "-": "-", ":": ":", "*": CHARSET, "d": DIGITS + "-"}


class Abstain(Exception):
    """Checker cannot decide from the pixels; the reason is the message."""


def load(path) -> np.ndarray:
    return np.asarray(Image.open(path).convert("RGB")).astype(np.float64)


def lum(a: np.ndarray) -> np.ndarray:
    return a[..., :3] @ np.array([0.299, 0.587, 0.114])


def theme_of(a: np.ndarray) -> str:
    return "light" if np.median(lum(a[HEADER_H + 10:H - FOOTER_H - 10])) > 110 else "dark"


def box_blur(g: np.ndarray, r: int = 1) -> np.ndarray:
    k = 2 * r + 1
    p = np.pad(g, r, mode="edge")
    c = p.cumsum(0).cumsum(1)
    c = np.pad(c, ((1, 0), (1, 0)))
    return (c[k:, k:] - c[:-k, k:] - c[k:, :-k] + c[:-k, :-k]) / (k * k)


def cdist(a: np.ndarray, rgb) -> np.ndarray:
    return np.sqrt(((a[..., :3] - np.asarray(rgb, np.float64)) ** 2).sum(-1))


def nearest(px, palette: dict, max_d: float = 1e9):
    best, bd = None, max_d
    for k, v in palette.items():
        d = float(np.sqrt(((np.asarray(px, np.float64)[:3] - np.asarray(v, np.float64)) ** 2).sum()))
        if d < bd:
            best, bd = k, d
    return best


def label(mask: np.ndarray):
    """4-connected components (scipy.ndimage.label, raster order of first pixel). Returns (labels, n);
    background is -1, components are 0..n-1."""
    lab, n = ndimage.label(mask)
    return lab.astype(np.int64) - 1, int(n)


def components(mask: np.ndarray, min_px: int = 1):
    """List of dicts (bbox x0,y0,x1,y1 inclusive, n pixels, centroid) for 4-connected components."""
    lab, n = label(mask)
    out = []
    if n == 0:
        return out
    ys, xs = np.nonzero(lab >= 0)
    ls = lab[ys, xs]
    cnt = np.bincount(ls, minlength=n)
    x0 = np.full(n, 1 << 30); y0 = np.full(n, 1 << 30); x1 = np.full(n, -1); y1 = np.full(n, -1)
    np.minimum.at(x0, ls, xs); np.minimum.at(y0, ls, ys); np.maximum.at(x1, ls, xs); np.maximum.at(y1, ls, ys)
    sx = np.bincount(ls, xs, minlength=n); sy = np.bincount(ls, ys, minlength=n)
    for i in range(n):
        if cnt[i] >= min_px:
            out.append(dict(x0=int(x0[i]), y0=int(y0[i]), x1=int(x1[i]), y1=int(y1[i]), n=int(cnt[i]),
                            cx=sx[i] / cnt[i], cy=sy[i] / cnt[i], w=int(x1[i] - x0[i] + 1), h=int(y1[i] - y0[i] + 1)))
    return out


# ------------------------------------------------------------------------------------- glyph OCR
@lru_cache(maxsize=None)
def font(size: int, bold: bool):
    return ImageFont.truetype(str(FONT_BOLD if bold else FONT_REGULAR), size)


@lru_cache(maxsize=None)
def pitch(size: int) -> int:
    # screens advance every glyph by the REGULAR face's "M" width, bold included (spec: integer cells)
    return int(round(font(size, False).getlength("M")))


@lru_cache(maxsize=None)
def line_h(size: int) -> int:
    a, d = font(size, False).getmetrics()
    return a + d


@lru_cache(maxsize=None)
def bank(size: int, bold: bool):
    """Binary glyph images, one per CHARSET char, drawn at the cell origin (anchor left-ascender)."""
    p, h = pitch(size), line_h(size)
    gl = []
    for ch in CHARSET:
        im = Image.new("L", (p, h), 0)
        d = ImageDraw.Draw(im)
        d.fontmode = "1"
        d.text((0, 0), ch, fill=255, font=font(size, bold), anchor="la")
        gl.append(np.asarray(im, np.float64) / 255.0)
    g = np.stack(gl).reshape(len(CHARSET), -1)
    g = g - g.mean(1, keepdims=True)
    g /= np.linalg.norm(g, axis=1, keepdims=True) + 1e-9
    ink = np.stack(gl).max(0)
    rows = np.nonzero(np.stack(gl)[[CHARSET.index(c) for c in "EHT1"]].max(0).max(1))[0]
    return g, (int(rows[0]), int(rows[-1])), ink


def render(text: str, size: int, bold: bool) -> np.ndarray:
    p, h = pitch(size), line_h(size)
    im = Image.new("L", (p * len(text), h), 0)
    d = ImageDraw.Draw(im)
    d.fontmode = "1"
    for i, ch in enumerate(text):
        if ch != " ":
            d.text((i * p, 0), ch, fill=255, font=font(size, bold), anchor="la")
    return np.asarray(im, np.float64) / 255.0


def _cells(g: np.ndarray, xs, ys, n: int, size: int):
    """Patches for all (x, y) origins and n cells -> array (len(xs)*len(ys), n, p*h) or None if off-image."""
    p, h = pitch(size), line_h(size)
    out = []
    for y in ys:
        for x in xs:
            if x < 0 or y < 0 or y + h > g.shape[0] or x + n * p > g.shape[1]:
                return None
            row = g[y:y + h, x:x + n * p].reshape(h, n, p).transpose(1, 0, 2).reshape(n, -1)
            out.append(row)
    return np.stack(out)


def _score_cells(P: np.ndarray, size: int, bold: bool, pattern: str):
    """P: (..., n, p*h). Returns (best chars, scores) per position using pattern classes."""
    G, _, _ = bank(size, bold)
    c = P - P.mean(-1, keepdims=True)
    nrm = np.linalg.norm(c, axis=-1, keepdims=True)
    c = c / (nrm + 1e-9)
    S = c @ G.T                                   # (..., n, K)
    chars, scores = [], []
    for i, cls in enumerate(pattern):
        allow = np.array([ch in CLASS.get(cls, cls) for ch in CHARSET])
        s = np.where(allow, S[..., i, :], -9)
        k = s.argmax(-1)
        chars.append(k)
        scores.append(np.take_along_axis(s, k[..., None], -1)[..., 0])
    return np.stack(chars, -1), np.stack(scores, -1), nrm[..., 0]


def read_at(g: np.ndarray, x: int, y: int, size: int, bold: bool, pattern: str, search: int = 0):
    """Read len(pattern) cells at origin (x, y) (optionally searching +-search px). Returns (text, score, x, y)."""
    xs = list(range(x - search, x + search + 1))
    ys = list(range(y - search, y + search + 1))
    P = _cells(g, xs, ys, len(pattern), size)
    if P is None:
        return None, -1.0, x, y
    ch, sc, _ = _score_cells(P, size, bold, pattern)
    m = sc.mean(-1)
    j = int(m.argmax())
    txt = "".join(CHARSET[k] for k in ch[j])
    return txt, float(m[j]), xs[j % len(xs)], ys[j // len(xs)]


def ink_mask(g: np.ndarray, frac: float = 0.45) -> np.ndarray:
    dev = np.abs(g - np.median(g))
    hi = np.percentile(dev, 99.5)
    return dev > max(18.0, frac * hi)


def ink_bbox(g: np.ndarray, box, frac: float = 0.45, min_count: int = 1):
    x0, y0, x1, y1 = [int(v) for v in box]
    x0, y0 = max(0, x0), max(0, y0)
    x1, y1 = min(g.shape[1], x1), min(g.shape[0], y1)
    crop = g[y0:y1, x0:x1]
    if crop.size == 0:
        return None
    m = ink_mask(crop, frac)
    cols = np.nonzero(m.sum(0) >= min_count)[0]
    rows = np.nonzero(m.sum(1) >= min_count)[0]
    if len(cols) == 0 or len(rows) == 0:
        return None
    return (x0 + int(cols[0]), y0 + int(rows[0]), x0 + int(cols[-1]), y0 + int(rows[-1]))


def ocr_box(g: np.ndarray, box, fonts, patterns, frac: float = 0.45, search: int = 3):
    """Read one text line known to be the only ink inside box. fonts: [(size, bold)]; patterns: list of
    class strings (e.g. ['AA-999', 'AA-999s']).  Returns (text, score, (x, y, size, bold)) or (None, -1, None)."""
    bb = ink_bbox(g, box, frac)
    if bb is None:
        return None, -1.0, None
    bx0, by0, bx1, by1 = bb
    best = (None, -1.0, None)
    for size, bold in fonts:
        p = pitch(size)
        _, (top, bot), _ = bank(size, bold)
        for pat in patterns:
            n = len(pat)
            if abs((bx1 - bx0 + 1) - (n * p - 1)) > p * 0.8 + 2:
                continue
            x = bx0 - 1
            y = by0 - top
            txt, sc, xx, yy = read_at(g, x, y, size, bold, pat, search)
            if txt is not None and sc > best[1]:
                best = (txt, sc, (xx, yy, size, bold))
    return best


def pick_font(g: np.ndarray, boxes, fonts, patterns, frac: float = 0.45):
    """Choose the (size, bold) that reads the sample boxes best (sum of scores)."""
    tot = {}
    for b in boxes:
        for f in fonts:
            _, sc, _ = ocr_box(g, b, [f], patterns, frac)
            tot[f] = tot.get(f, 0.0) + max(sc, 0.0)
    if not tot:
        return None
    return max(tot, key=tot.get)


def ncc_map(g: np.ndarray, tpl: np.ndarray) -> np.ndarray:
    """Normalised cross-correlation of template over image (valid positions), via FFT + integral images."""
    th, tw = tpl.shape
    H_, W_ = g.shape
    t = tpl - tpl.mean()
    tn = np.sqrt((t * t).sum()) + 1e-9
    sh = (H_ + th, W_ + tw)
    F = np.fft.rfft2(g, sh)
    T = np.fft.rfft2(t[::-1, ::-1], sh)
    corr = np.fft.irfft2(F * T, sh)[th - 1:H_, tw - 1:W_]
    c1 = np.pad(g, ((1, 0), (1, 0))).cumsum(0).cumsum(1)
    c2 = np.pad(g * g, ((1, 0), (1, 0))).cumsum(0).cumsum(1)
    s1 = c1[th:, tw:] - c1[:-th, tw:] - c1[th:, :-tw] + c1[:-th, :-tw]
    s2 = c2[th:, tw:] - c2[:-th, tw:] - c2[th:, :-tw] + c2[:-th, :-tw]
    var = np.maximum(s2 - s1 * s1 / (th * tw), 0)
    return corr / (np.sqrt(var) * tn + 1e-6)


def find_text(g: np.ndarray, text: str, fonts, region=None, min_score: float = 0.55, polarity: int = 0):
    """Locate a known string. Returns list of (score, x, y, size, bold) sorted best first (one per font).
    polarity +1 = bright text on dark, -1 = dark on bright, 0 = either."""
    x0, y0 = 0, 0
    gg = g
    if region is not None:
        x0, y0, x1, y1 = [int(v) for v in region]
        x0, y0 = max(0, x0), max(0, y0)
        gg = g[y0:min(g.shape[0], y1), x0:min(g.shape[1], x1)]
    res = []
    for size, bold in fonts:
        tpl = render(text, size, bold)
        if tpl.shape[0] > gg.shape[0] or tpl.shape[1] > gg.shape[1]:
            continue
        m = ncc_map(gg, tpl)
        if polarity < 0:
            m = -m
        elif polarity == 0:
            m = np.abs(m)
        j = int(m.argmax())
        yy, xx = divmod(j, m.shape[1])
        if m.flat[j] >= min_score:
            res.append((float(m.flat[j]), x0 + xx, y0 + yy, size, bold))
    return sorted(res, reverse=True)


def find_all(g: np.ndarray, text: str, size: int, bold: bool, min_score: float = 0.6, region=None, polarity: int = 0):
    """All non-overlapping matches of a string at one font."""
    x0, y0 = 0, 0
    gg = g
    if region is not None:
        x0, y0, x1, y1 = [int(v) for v in region]
        gg = g[y0:y1, x0:x1]
    tpl = render(text, size, bold)
    if tpl.shape[0] > gg.shape[0] or tpl.shape[1] > gg.shape[1]:
        return []
    m = ncc_map(gg, tpl)
    m = -m if polarity < 0 else (np.abs(m) if polarity == 0 else m)
    out = []
    th, tw = tpl.shape
    m = m.copy()
    while True:
        j = int(m.argmax())
        yy, xx = divmod(j, m.shape[1])
        if m[yy, xx] < min_score:
            break
        out.append((float(m[yy, xx]), x0 + xx, y0 + yy))
        m[max(0, yy - th // 2):yy + th // 2 + 1, max(0, xx - tw + 1):xx + tw] = -9
    return out


# ------------------------------------------------------------------------------------- 7-segment
def seg_centres(ox: float, oy: float, h: float, i: int):
    x = ox + i * SEG_PITCH * h
    w, t = SEG_W * h, SEG_T * h
    l, r, top, mid, bot = x + t / 2, x + w - t / 2, oy + t / 2, oy + h / 2, oy + h - t / 2
    return {"a": ((l + r) / 2, top), "g": ((l + r) / 2, mid), "d": ((l + r) / 2, bot),
            "f": (l, (top + mid) / 2), "b": (r, (top + mid) / 2), "e": (l, (mid + bot) / 2), "c": (r, (mid + bot) / 2)}


def find_wells(a: np.ndarray, region=None, min_h: int = 14, union: bool = False):
    """Recessed 7-seg display wells: dark rectangles (relative to the image's darkest level) whose bbox
    is mostly dark (lit segments are holes inside the dark frame).  Returns dicts with bbox, h and n.
    union=True pools the wells of every threshold (non-overlapping) instead of stopping at the first hit."""
    g = box_blur(lum(a), 1)
    x0, y0 = 0, 0
    if region is not None:
        x0, y0, x1, y1 = [int(v) for v in region]
        g = g[y0:y1, x0:x1]
    p1 = float(np.percentile(g, 0.5))
    chroma = a.max(-1) - a.min(-1)
    if region is not None:
        chroma = chroma[y0:y1, x0:x1]
    pool = []
    for add, lit in ((14.0, False), (22.0, False), (32.0, False), (8.0, False), (22.0, True), (32.0, True)):
        out = []
        dark = g < p1 + add
        if lit:  # bright lit segments cut a dark well into slivers: count saturated ink as part of the well
            dark |= chroma > 60
        for c in components(dark, 50):
            if c["h"] < min_h * WELL_H or c["w"] < c["h"] * 0.5:
                continue
            sub = dark[c["y0"]:c["y1"] + 1, c["x0"]:c["x1"] + 1]
            if sub.mean() < 0.4 or sub[:, :2].mean() < 0.7 or sub[:, -2:].mean() < 0.7:
                continue
            wh, ww = c["h"] - 1, c["w"] - 1
            h = wh / WELL_H
            n = round((ww / h - WELL_PAD) / SEG_PITCH)
            if n < 1 or n > 8 or abs((n * SEG_PITCH + WELL_PAD) * h - ww) > 0.25 * h + 3:
                continue
            out.append(dict(x0=c["x0"] + x0, y0=c["y0"] + y0, x1=c["x1"] + x0, y1=c["y1"] + y0, h=h, n=n))
        if out and not union:
            return sorted(out, key=lambda d: (d["y0"] // 10, d["x0"]))
        for d in out:
            if not any(d["x0"] <= e["x1"] and e["x0"] <= d["x1"] and d["y0"] <= e["y1"] and e["y0"] <= d["y1"]
                       for e in pool):
                pool.append(d)
    return sorted(pool, key=lambda d: (d["y0"] // 10, d["x0"]))


_SEG_ORDER = "abcdefg"


def _centres(n: int, h: float):
    """Segment centres (n*7) and counter-hole centres (n*2) relative to the digit origin."""
    w, t = SEG_W * h, SEG_T * h
    seg, hole = [], []
    for i in range(n):
        x = i * SEG_PITCH * h
        l, r, top, mid, bot = x + t / 2, x + w - t / 2, t / 2, h / 2, h - t / 2
        c = {"a": ((l + r) / 2, top), "b": (r, (top + mid) / 2), "c": (r, (mid + bot) / 2), "d": ((l + r) / 2, bot),
             "e": (l, (mid + bot) / 2), "f": (l, (top + mid) / 2), "g": ((l + r) / 2, mid)}
        seg += [c[k] for k in _SEG_ORDER]
        hole += [((l + r) / 2, (top + mid) / 2), ((l + r) / 2, (mid + bot) / 2)]
    return np.array(seg), np.array(hole)


def _fast_ok(best_by_n):
    if len(best_by_n) != 1:
        return False
    sc, h, sv, bg = next(iter(best_by_n.values()))
    return sc > 8 and bool((sv.min(1) > bg + 0.4 * (np.percentile(sv, 30) - bg)).all())


def read_well(a: np.ndarray, wl: dict):
    """Read a 7-seg well.  Unlit segments are drawn as dim ghosts, so digit count n, digit height h
    (float) and origin are fitted by maximising (segment-centre brightness - counter-hole brightness);
    the largest n whose every cell shows all 7 ghosts wins.  A segment is lit above the midpoint
    between the ghost level and the brightest segment."""
    M = box_blur(a.max(-1), 1)
    H, W = M.shape
    ww = wl["x1"] - wl["x0"] + 2
    cands = []                      # (n, h0, ox0, oy0, hs, ds): fast path from the ink bbox, then a wide search
    sub = M[wl["y0"] + 2:wl["y1"] - 1, wl["x0"] + 2:wl["x1"] - 1]
    if sub.size:
        bg = float(np.median(sub))
        mad = float(np.median(np.abs(sub - bg))) + 1
        ys, xs = np.nonzero(sub > bg + max(10.0, 4 * mad))
        if len(ys) > 20:
            bh = ys.max() - ys.min() + 1
            bw = xs.max() - xs.min() + 1
            nn = round((bw / bh - 0.71) / SEG_PITCH) + 1
            if 1 <= nn <= 8:
                cands.append((nn, float(bh), wl["x0"] + 2 + xs.min(), wl["y0"] + 2 + ys.min(),
                              np.linspace(0.97, 1.03, 5), range(-1, 2)))
    for n in range(max(1, wl["n"] - 1), min(8, wl["n"] + 1) + 1):
        h0 = ww / (n * SEG_PITCH + WELL_PAD)
        if abs(h0 * WELL_H - (wl["y1"] - wl["y0"] + 2)) > 0.18 * h0 + 3:
            continue
        cands.append((n, h0, None, None, np.linspace(0.94, 1.06, 13), range(-3, 4)))
    best_by_n = {}
    for ci, (n, h0, ox0, oy0, hs, ds) in enumerate(cands):
        if ci > 0 and ci == 1 and _fast_ok(best_by_n):
            break
        fit = best_by_n.get(n)
        for h in h0 * hs:
            S, Ho = _centres(n, h)
            for dx in ds:
                for dy in ds:
                    if ox0 is None:
                        ox, oy = wl["x0"] - 1 + int(ORG_DX * h) + dx, wl["y0"] - 1 + int(ORG_DY * h) + dy
                    else:
                        ox, oy = ox0 + dx, oy0 + dy
                    sx = np.clip(np.round(S[:, 0] + ox).astype(int), 0, W - 1)
                    sy = np.clip(np.round(S[:, 1] + oy).astype(int), 0, H - 1)
                    hx = np.clip(np.round(Ho[:, 0] + ox).astype(int), 0, W - 1)
                    hy = np.clip(np.round(Ho[:, 1] + oy).astype(int), 0, H - 1)
                    sv, hv = M[sy, sx], M[hy, hx]
                    sc = float(np.minimum(sv, np.percentile(sv, 60)).mean() - hv.mean())
                    if fit is None or sc > fit[0]:
                        fit = (sc, h, sv.reshape(n, 7), float(np.median(hv)))
        if fit is not None:
            best_by_n[n] = fit
    if not best_by_n:
        return None, "no-fit"
    pick = None
    for n in sorted(best_by_n, reverse=True):
        sc, h, sv, bg = best_by_n[n]
        cell_min = sv.min(1)
        if sc > 8 and (cell_min > bg + 0.4 * (np.percentile(sv, 30) - bg)).all():
            pick = n
            break
    if pick is None:  # mostly-lit digits (8, 0, 6) push the 30th percentile onto lit bars: use the median cell floor
        for n in sorted(best_by_n, reverse=True):
            sc, h, sv, bg = best_by_n[n]
            cell_min = sv.min(1)
            ref = min(float(np.percentile(sv, 30)), float(np.median(cell_min)))
            if sc > 8 and ref - bg > 12 and (cell_min > bg + 0.4 * (ref - bg)).all():
                pick = n
                break
    if pick is None:  # two lit 8s leave no ghost in half the cells: every cell's dimmest segment still clears the holes
        for n in sorted(best_by_n, reverse=True):
            sc, h, sv, bg = best_by_n[n]
            if sc > 8 and float(sv.min(1).min()) - bg > 12:
                pick = n
                break
    if pick is None:
        return None, "no-ghosts"
    sc, h, sv, bg = best_by_n[pick]
    ghost = float(np.percentile(sv, 5))
    hi = float(sv.max())
    if hi - ghost < 30:
        return " " * pick, f"h={h:.1f} blank"
    thr = (ghost + hi) / 2
    chars = []
    for row in sv:
        lit = frozenset(k for k, v in zip(_SEG_ORDER, row) if v > thr)
        chars.append(SEG_LOOKUP.get(lit, "?"))
    margin = float(np.abs(sv - thr).min() / (hi - ghost))
    txt = "".join(chars)
    if "?" in txt:
        return None, f"bad-pattern {txt!r}"
    return txt, f"n={pick} h={h:.1f} margin={margin:.2f}"


def seg_value(txt):
    if txt is None:
        return None
    t = txt.strip()
    if not re.fullmatch(r"-?\d+", t or "x"):
        return None
    return int(t)


def seg_colour(a: np.ndarray, wl: dict):
    sub = a[wl["y0"]:wl["y1"] + 1, wl["x0"]:wl["x1"] + 1].reshape(-1, 3)
    br = sub[sub.max(1) > 150]
    sat = br[br.max(1) - br.min(1) > 60]  # a lit segment is saturated; a grey frame caught by the box is not
    br = sat if len(sat) >= 5 else br
    if len(br) < 5:
        return None
    return nearest(np.median(br, 0), SEG_COLOURS)


# ------------------------------------------------------------------------------------- answers
def tmin(s: str) -> int:
    h, m = s.split(":")
    return int(h) * 60 + int(m)


def agrees(task: dict, mine) -> bool:
    ans = task["answer"]
    tol = (task.get("meta") or {}).get("tolerance", 0) or 0
    if mine is None:
        return False
    if task.get("answer_type") == "int":
        try:
            return abs(int(mine) - int(ans)) <= tol
        except (TypeError, ValueError):
            return False
    if isinstance(ans, str) and TIME_RE.fullmatch(ans) and isinstance(mine, str) and TIME_RE.fullmatch(mine):
        d = abs(tmin(ans) - tmin(mine))
        return min(d, 1440 - d) <= tol
    return str(mine).strip().upper() == str(ans).strip().upper()


def tags_in(text: str) -> list:
    return TAG_RE.findall(text)


def closest_tag(t: str, pool) -> str | None:
    """Exact tag match, else the unique pool tag within one substitution."""
    if t in pool:
        return t
    near = [p for p in pool if len(p) == len(t) and sum(a != b for a, b in zip(p, t)) <= 1]
    return near[0] if len(near) == 1 else None


# ------------------------------------------------------------------------------------- d13+ bargraphs
def hue_mask(a: np.ndarray, ch: int, d: float) -> np.ndarray:
    """Pixels whose channel ch exceeds both other channels by more than d."""
    f = a[..., :3].astype(np.float32)
    o = [c for c in range(3) if c != ch]
    return f[..., ch] - np.maximum(f[..., o[0]], f[..., o[1]]) > d


def tick_marks(a: np.ndarray, ch: int, wmin: int = 22, wmax: int = 36):
    """Horizontal limit ticks (3 px bars of one hue, ~28 px wide) as components."""
    return [c for c in components(hue_mask(a, ch, 50), min_px=30)
            if wmin <= c["w"] <= wmax and 2 <= c["h"] <= 6 and c["n"] >= 0.4 * c["w"] * c["h"]]


def vbar_top(a: np.ndarray, x0: int, x1: int, ylo: int, yhi: int, max_gap: int = 6):
    """Topmost row of the green fill column inside cols x0..x1 and rows ylo..yhi, walking up from the
    lowest green row and stepping over gaps up to max_gap rows (ticks drawn across the fill)."""
    f = a[max(0, ylo):yhi, x0:x1 + 1, :3].astype(np.float32).mean(axis=1)
    g = (f[:, 1] - np.maximum(f[:, 0], f[:, 2])) > 25
    rows = np.nonzero(g)[0]
    if len(rows) == 0:
        raise Abstain("no-fill")
    top = rows[-1]
    for r in rows[::-1][1:]:
        if top - r > max_gap:
            break
        top = r
    return int(top + max(0, ylo)), int(rows[-1] + max(0, ylo))
