"""Shared toolkit for the industrial control-room HMI / SCADA modules.

Drawing: panel chassis (dark #1E242B or light grey theme), bevels, header bar with a plant/unit name,
ISA-style tag IDs, 7-segment polygon digits with dim unlit segments, bargraphs, and a bundled mono
font (DejaVu Sans Mono, Bitstream Vera licence, scenetruth/assets/LICENSE_DEJAVU).

Reading: every module re-derives its answer from the PIXELS. Text is drawn one character per fixed
integer pitch cell (fontmode "1"), so ``read_mono`` can OCR any string cell by cell with normalised
cross-correlation against the font's own glyphs -- no candidate list from the scene graph.
``read_7seg`` samples each segment's centre and splits lit from dim against the display window.
Layout geometry (where a widget sits) comes from ``scene["render"]``; values, states and tags never do.

Degradation: seeded scanlines, glare gradient, contrast loss, downsample and noise. Same rng -> same bytes.
"""
from __future__ import annotations

from functools import lru_cache

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

from ..core import ASSETS

MONO_PATH = ASSETS / "DejaVuSansMono.ttf"
MONO_BOLD_PATH = ASSETS / "DejaVuSansMono-Bold.ttf"

W, H = 768, 480
HEADER_H = 30
FOOTER_H = 24

THEMES = {
    "dark": dict(bg=(30, 36, 43), face=(40, 48, 57), hi=(72, 82, 94), lo=(14, 17, 21), header=(20, 25, 31),
                 header_text=(222, 228, 234), text=(208, 214, 220), dim=(120, 130, 140), well=(12, 15, 18),
                 grid=(58, 68, 78), pipe=(150, 160, 170), accent=(70, 160, 220)),
    "light": dict(bg=(192, 196, 200), face=(212, 215, 218), hi=(244, 245, 246), lo=(128, 133, 138),
                  header=(52, 62, 74), header_text=(236, 240, 244), text=(22, 26, 30), dim=(110, 116, 122),
                  well=(18, 22, 26), grid=(178, 182, 186), pipe=(70, 78, 86), accent=(30, 96, 170)),
}
# ISA-101 style status colours (shared by both themes; kept well apart for pixel classification)
ALARM = (226, 36, 36)
WARN = (244, 178, 20)
OK = (36, 176, 76)
CYAN = (40, 200, 220)
SEG_COLOURS = {"red": (255, 64, 48), "green": (60, 255, 110), "amber": (255, 180, 30), "cyan": (70, 220, 255)}

UNITS = ["UNIT-1", "UNIT-2", "UNIT-3", "UNIT-4", "UNIT-5", "UNIT-7", "AREA-2", "AREA-6"]
SYSTEMS = ["COOLING LOOP", "FEEDWATER", "CRUDE HEATER", "COMPRESSOR TRAIN", "BOILER DRUM", "CHILLER SKID",
           "STEAM HEADER", "AMINE REGEN", "FLARE KO DRUM", "SEPARATOR", "HP TURBINE", "WATER TREAT"]
PREFIX_UNITS = {"PT": "BAR", "TT": "DEGC", "FT": "M3/H", "LT": "%", "PI": "BAR", "TI": "DEGC", "FI": "M3/H",
                "LI": "%", "AT": "PPM", "ST": "RPM"}
CHARSET = "ABCDEFGHIJKLMNPQRSTUVWXYZ0123456789-.:/%#"


# ---------------------------------------------------------------- fonts / mono text
@lru_cache(maxsize=32)
def mono(size: int, bold: bool = False) -> ImageFont.FreeTypeFont:
    return ImageFont.truetype(str(MONO_BOLD_PATH if bold else MONO_PATH), size)


def pitch(size: int) -> int:
    return int(round(mono(size).getlength("M")))


def line_h(size: int) -> int:
    a, d = mono(size).getmetrics()
    return a + d


def mono_w(text: str, size: int) -> int:
    return len(text) * pitch(size)


def draw_mono(draw: ImageDraw.ImageDraw, xy, text: str, size: int, fill, bold: bool = False) -> tuple:
    """Draw text one glyph per integer cell; returns the (x0, y0, x1, y1) cell box."""
    f, p = mono(size, bold), pitch(size)
    draw.fontmode = "1"
    x, y = int(xy[0]), int(xy[1])
    for i, ch in enumerate(text):
        if ch != " ":
            draw.text((x + i * p, y), ch, fill=fill, font=f, anchor="la")
    return (x, y, x + len(text) * p, y + line_h(size))


@lru_cache(maxsize=None)
def _glyphs(size: int, bold: bool) -> tuple[str, np.ndarray]:
    p, h = pitch(size), line_h(size)
    out = []
    for ch in CHARSET:
        im = Image.new("L", (p, h), 0)
        d = ImageDraw.Draw(im)
        d.fontmode = "1"
        d.text((0, 0), ch, fill=255, font=mono(size, bold), anchor="la")
        g = np.asarray(im, np.float64) / 255.0
        out.append(g)
    return CHARSET, np.stack(out)


def lum(arr: np.ndarray) -> np.ndarray:
    return arr[..., :3].astype(np.float64) @ np.array([0.299, 0.587, 0.114])


def _ncc(cell: np.ndarray, glyphs: np.ndarray) -> np.ndarray:
    c = cell - cell.mean()
    g = glyphs - glyphs.mean(axis=(1, 2), keepdims=True)
    num = (g * c).sum(axis=(1, 2))
    den = np.sqrt((g * g).sum(axis=(1, 2)) * (c * c).sum()) + 1e-9
    return num / den


CLASSES = {"A": set("ABCDEFGHIJKLMNPQRSTUVWXYZ"), "9": set("0123456789"), "s": set("ABC")}
TAG_PATTERN = "AA-999s"  # PT-102A: letters, dash, digits, optional A/B/C suffix


def read_mono(arr: np.ndarray, xy, ncells: int, size: int, bright_text: bool, bold: bool = False,
              min_contrast: float = 18.0, pattern: str | None = None) -> str | None:
    """OCR ``ncells`` mono cells starting at xy. Blank cells read as spaces; result is stripped.
    ``pattern`` optionally limits each cell to a class (A letters, 9 digits, s A/B/C, other = literal,
    '*' any): a format prior like a real tag parser, it never sees the scene's answer.
    Returns None when any non-blank cell is not a confident, unique glyph match."""
    chars, glyphs = _glyphs(size, bold)
    p, h = pitch(size), line_h(size)
    x0, y0 = int(xy[0]), int(xy[1])
    L = lum(arr)
    if not bright_text:
        L = 255.0 - L
    out = []
    for i in range(ncells):
        x = x0 + i * p
        cell = L[y0:y0 + h, x:x + p]
        if cell.shape != (h, p):
            return None
        if cell.max() - np.median(cell) < min_contrast:
            out.append(" ")
            continue
        s = _ncc(cell, glyphs)
        if s.max() < 0.35:  # glare / scanline texture, not a glyph: every real glyph scores > 0.6
            out.append(" ")
            continue
        if pattern is not None and i < len(pattern) and pattern[i] != "*":
            ok = CLASSES.get(pattern[i], {pattern[i]})
            s = np.where([c in ok for c in chars], s, -1.0)
        order = np.argsort(s)[::-1]
        best, second = s[order[0]], s[order[1]]
        if best < 0.5 or best - second < 0.05:
            return None
        out.append(chars[order[0]])
    return "".join(out).strip()


def read_tag(arr: np.ndarray, xy, size: int, bright_text: bool, bold: bool = False) -> str | None:
    t = read_mono(arr, xy, len(TAG_PATTERN), size, bright_text, bold, pattern=TAG_PATTERN)
    return t if t and len(t) >= 6 and t[2] == "-" else None


# ---------------------------------------------------------------- tags / names
def tag(rng, prefix: str | None = None, used: set | None = None) -> str:
    """ISA-style tag ID, e.g. PT-102A."""
    used = used if used is not None else set()
    pref = list(PREFIX_UNITS)
    for _ in range(200):
        p = prefix or pref[int(rng.integers(len(pref)))]
        t = f"{p}-{int(rng.integers(1, 10))}{int(rng.integers(0, 10))}{int(rng.integers(0, 10))}"
        if rng.random() < 0.4:
            t += "ABC"[int(rng.integers(3))]
        if t not in used:
            used.add(t)
            return t
    raise RuntimeError("tag space exhausted")


def plant_name(rng) -> str:
    return f"{UNITS[int(rng.integers(len(UNITS)))]} {SYSTEMS[int(rng.integers(len(SYSTEMS)))]}"


# ---------------------------------------------------------------- chassis
def bevel(draw: ImageDraw.ImageDraw, box, th: dict, sunken: bool = False, width: int = 2) -> None:
    x0, y0, x1, y1 = box
    a, b = (th["lo"], th["hi"]) if sunken else (th["hi"], th["lo"])
    for k in range(width):
        draw.line([(x0 + k, y1 - k), (x0 + k, y0 + k), (x1 - k, y0 + k)], fill=a)
        draw.line([(x0 + k, y1 - k), (x1 - k, y1 - k), (x1 - k, y0 + k)], fill=b)


def chassis(rng, theme: str, title: str, screen: str, w: int = W, h: int = H,
            nav: tuple = ("OVERVIEW", "TRENDS", "ALARMS", "FACEPLATE")):
    """Full-screen HMI frame. Returns (img, draw, content_box)."""
    th = THEMES[theme]
    img = Image.new("RGB", (w, h), th["bg"])
    d = ImageDraw.Draw(img)
    d.rectangle([0, 0, w - 1, HEADER_H - 1], fill=th["header"])
    d.line([(0, HEADER_H - 1), (w, HEADER_H - 1)], fill=th["accent"], width=2)
    draw_mono(d, (10, 8), title, 14, th["header_text"], bold=True)
    draw_mono(d, (w - 10 - mono_w(screen, 12), 9), screen, 12, th["header_text"])
    # footer navigation bar (decor)
    fy = h - FOOTER_H
    d.rectangle([0, fy, w - 1, h - 1], fill=th["header"])
    x = 8
    active = int(rng.integers(len(nav)))
    for i, n in enumerate(nav):
        bw = mono_w(n, 11) + 16
        box = (x, fy + 3, x + bw, h - 4)
        d.rectangle(box, fill=th["accent"] if i == active else th["face"])
        bevel(d, box, th, width=1)
        draw_mono(d, (x + 8, fy + 6), n, 11, th["header_text"] if i == active else th["text"])
        x += bw + 6
    return img, d, (6, HEADER_H + 6, w - 6, fy - 6)


def panel(draw: ImageDraw.ImageDraw, box, th: dict, caption: str | None = None, cap_size: int = 11) -> tuple:
    """Raised bevelled sub-panel; returns its inner box (below the caption strip)."""
    x0, y0, x1, y1 = box
    draw.rectangle(box, fill=th["face"])
    bevel(draw, box, th)
    top = y0 + 4
    if caption:
        draw.rectangle([x0 + 3, y0 + 3, x1 - 3, y0 + 3 + line_h(cap_size) + 3], fill=th["header"])
        draw_mono(draw, (x0 + 7, y0 + 5), caption, cap_size, th["header_text"])
        top = y0 + line_h(cap_size) + 10
    return (x0 + 5, top, x1 - 5, y1 - 5)


# ---------------------------------------------------------------- 7-segment
#  a
# f b
#  g
# e c
#  d
SEGS = {"0": "abcdef", "1": "bc", "2": "abged", "3": "abgcd", "4": "fgbc", "5": "afgcd", "6": "afgedc",
        "7": "abc", "8": "abcdefg", "9": "abcdfg", "-": "g", " ": ""}
SEG_LOOKUP = {frozenset(v): k for k, v in SEGS.items()}


def seg_geom(x: float, y: float, h: float, thick: float = 0.13) -> dict:
    """Segment centre lines for one digit cell of height h at (x, y): name -> ((xa, ya), (xb, yb))."""
    w = 0.52 * h
    t = thick * h
    l, r, top, mid, bot = x + t / 2, x + w - t / 2, y + t / 2, y + h / 2, y + h - t / 2
    return {"a": ((l, top), (r, top)), "g": ((l, mid), (r, mid)), "d": ((l, bot), (r, bot)),
            "f": ((l, top), (l, mid)), "b": ((r, top), (r, mid)), "e": ((l, mid), (l, bot)),
            "c": ((r, mid), (r, bot))}


def digit_w(h: float) -> float:
    return 0.52 * h + 0.22 * h


def _seg_poly(p, q, t, gap: float = 0.62, bar: bool = False):
    (xa, ya), (xb, yb) = p, q
    g = t * gap  # gap at the joints
    if bar:  # plain bars that run over the corners (block LCD look; legible when small or blurred)
        e = t / 2 - g
        if abs(ya - yb) < 1e-6:
            return [(xa - e, ya - t / 2), (xb + e, ya - t / 2), (xb + e, ya + t / 2), (xa - e, ya + t / 2)]
        return [(xa - t / 2, ya - e), (xa + t / 2, ya - e), (xa + t / 2, yb + e), (xa - t / 2, yb + e)]
    if abs(ya - yb) < 1e-6:  # horizontal
        xa, xb = xa + g, xb - g
        return [(xa, ya), (xa + t / 2, ya - t / 2), (xb - t / 2, ya - t / 2), (xb, ya), (xb - t / 2, ya + t / 2),
                (xa + t / 2, ya + t / 2)]
    ya, yb = ya + g, yb - g
    return [(xa, ya), (xa + t / 2, ya + t / 2), (xa + t / 2, yb - t / 2), (xa, yb), (xa - t / 2, yb - t / 2),
            (xa - t / 2, ya + t / 2)]


def draw_7seg(draw: ImageDraw.ImageDraw, xy, text: str, h: int, colour: str, well: tuple,
              thick: float = 0.13, gap: float = 0.62, ghost: bool = True, bar: bool = False) -> tuple:
    """Right-aligned digits are the caller's job; text uses 0-9, '-', ' ' and '.' after a digit.
    Unlit segments are drawn dim (``ghost=False``: not drawn at all). ``thick`` is the segment
    thickness as a fraction of h and ``gap`` the joint gap as a fraction of the thickness; the
    defaults are the original look, ``bar=True`` draws plain bars (pass the same ``thick`` to read_7seg). Returns the window box."""
    on = SEG_COLOURS[colour]
    off = tuple(int(0.11 * c + 0.89 * w) for c, w in zip(on, well))
    x, y = xy
    cells = _cells(text)
    t = thick * h
    for i, (ch, dp) in enumerate(cells):
        cx = x + i * digit_w(h)
        lit = SEGS[ch]
        for name, (p, q) in seg_geom(cx, y, h, thick).items():
            if name in lit or ghost:
                draw.polygon(_seg_poly(p, q, t, gap, bar), fill=on if name in lit else off)
        dx, dy = cx + 0.52 * h + 0.06 * h, y + h - t
        if dp or ghost:
            draw.ellipse([dx, dy - t / 2, dx + t, dy + t / 2], fill=on if dp else off)
    return (x, y, x + len(cells) * digit_w(h), y + h)


def _cells(text: str) -> list:
    cells = []
    for ch in text:
        if ch == "." and cells:
            cells[-1] = (cells[-1][0], True)
        else:
            cells.append((ch, False))
    return cells


def seg_window(draw, box, th, n: int, h: int) -> tuple:
    """Recessed display well sized for n digits of height h inside box (x0, y0); returns digit origin."""
    x0, y0 = box
    ww, wh = int(n * digit_w(h) + 0.3 * h), int(h * 1.36)
    draw.rectangle([x0, y0, x0 + ww, y0 + wh], fill=th["well"])
    bevel(draw, (x0, y0, x0 + ww, y0 + wh), th, sunken=True)
    return (x0 + int(0.2 * h), y0 + int(0.18 * h)), (x0, y0, x0 + ww, y0 + wh)


def read_7seg(arr: np.ndarray, xy, n: int, h: int, thick: float = 0.13, floor_q: float = 50) -> str | None:
    """Read n digit cells: sample the brightest channel at each segment's centre and split lit / dim
    halfway between the display-well floor and the brightest segment. Unknown pattern -> None."""
    x, y = xy
    M = arr[..., :3].astype(np.float64).max(-1)
    t = thick * h
    r = max(1, int(t * 0.3))
    samples = []
    for i in range(n):
        cx = x + i * digit_w(h)
        row = {}
        for name, ((xa, ya), (xb, yb)) in seg_geom(cx, y, h, thick).items():
            mx, my = int(round((xa + xb) / 2)), int(round((ya + yb) / 2))
            row[name] = float(M[my - r:my + r + 1, mx - r:mx + r + 1].mean())
        dx, dy = cx + 0.52 * h + 0.06 * h + t / 2, y + h - t
        row["dp"] = float(M[int(dy) - r:int(dy) + r + 1, int(dx) - r:int(dx) + r + 1].mean())
        samples.append(row)
    floor = float(np.percentile(M[int(y + 0.25 * h), int(x):int(x + n * digit_w(h))], floor_q))
    top = max(v for s in samples for v in s.values())
    if top - floor < 60:
        return None
    thr = (top + floor) / 2
    out = ""
    for s in samples:
        lit = frozenset(k for k, v in s.items() if k != "dp" and v > thr)
        # reject anything sitting near the threshold: a half-lit segment is unreadable
        if any(abs(v - thr) < 0.12 * (top - floor) for v in s.values()):
            return None
        if lit not in SEG_LOOKUP:
            return None
        out += SEG_LOOKUP[lit] + ("." if s["dp"] > thr else "")
    return out


# ---------------------------------------------------------------- colour helpers
def near(arr: np.ndarray, rgb, tol: float = 60) -> np.ndarray:
    d = arr[..., :3].astype(np.int32) - np.array(rgb, np.int32)
    return (d * d).sum(-1) <= tol * tol


def classify(px, palette: dict, max_d: float = 90) -> str | None:
    px = np.asarray(px, np.float64)
    best, bd = None, 1e9
    for k, v in palette.items():
        dd = float(np.sqrt(((px - np.array(v)) ** 2).sum()))
        if dd < bd:
            best, bd = k, dd
    return best if bd <= max_d else None


def patch(arr: np.ndarray, x: float, y: float, r: int = 2) -> np.ndarray:
    x, y = int(round(x)), int(round(y))
    return arr[y - r:y + r + 1, x - r:x + r + 1, :3].reshape(-1, 3).astype(np.float64).mean(0)


# ---------------------------------------------------------------- degradation
def degrade(img: Image.Image, rng, difficulty: int) -> tuple[Image.Image, dict]:
    """Seeded display degradation; strength grows with difficulty. Returns (img, axis description)."""
    a = np.asarray(img, np.float64)
    hgt, wid = a.shape[:2]
    info = {"scanlines": 0.0, "glare": 0.0, "contrast": 1.0, "downsample": 1.0, "noise": 0.0}
    lvl = min(4, max(0, difficulty - 1))  # 0..4; levels 6-12 add reasoning load, not more noise
    if difficulty >= 13:  # hard d13/d14: one more step of display wear on top of the reasoning load
        lvl = difficulty - 8
    if lvl >= 1 and rng.random() < 0.7:
        k = float(rng.uniform(0.04, 0.05 + 0.025 * lvl))
        a[::3] *= (1 - k)
        info["scanlines"] = round(k, 3)
    if lvl >= 2 and rng.random() < 0.7:
        g = float(rng.uniform(10, 10 + 8 * lvl))
        cx, cy = float(rng.uniform(0, wid)), float(rng.uniform(0, hgt))
        yy, xx = np.mgrid[0:hgt, 0:wid]
        rr = np.sqrt((xx - cx) ** 2 + (yy - cy) ** 2) / np.hypot(wid, hgt)
        a += (g * np.clip(1 - 1.6 * rr, 0, 1))[..., None]
        info["glare"] = round(g, 1)
    if lvl >= 2 and rng.random() < 0.6:
        c = float(rng.uniform(1 - 0.06 * lvl, 0.98))
        m = a.mean()
        a = m + (a - m) * c
        info["contrast"] = round(c, 3)
    if lvl >= 3 and rng.random() < 0.5:
        s = float(rng.choice([0.85, 0.8] if lvl < 5 else [0.75, 0.7]))
        im = Image.fromarray(np.clip(a, 0, 255).astype(np.uint8))
        small = im.resize((int(wid * s), int(hgt * s)), Image.BILINEAR)
        a = np.asarray(small.resize((wid, hgt), Image.BILINEAR), np.float64)
        info["downsample"] = s
    if lvl >= 1:
        sig = float(rng.uniform(1.0, 1.5 + 1.0 * lvl))
        a += rng.normal(0, sig, a.shape).clip(-3 * sig, 3 * sig)
        info["noise"] = round(sig, 2)
    return Image.fromarray(np.clip(np.rint(a), 0, 255).astype(np.uint8)), info


def degradation_level(info: dict) -> int:
    return int(info["scanlines"] > 0) + int(info["glare"] > 0) + int(info["contrast"] < 1) + \
        int(info["downsample"] < 1) + int(info["noise"] > 2.5)


def axes(modality: str, routing_depth: int, density: int, cross_panel: bool, temporal: bool, deg: dict) -> dict:
    """The named variation axes, stored in qa.params['axes'] (-> task meta.params)."""
    return {"encoding": modality, "routing_depth": int(routing_depth), "clutter": int(density),
            "cross_panel_multihop": bool(cross_panel), "temporal": bool(temporal),
            "degradation": degradation_level(deg), "degradation_detail": deg}


# d13+ graphical threshold reads: a fill bar against a 3 px limit tick. The fill edge sits at least
# MARGIN_PX clear rows from the tick edge before degrade (>= 4 px after the 0.7 downsample).
MARGIN_PX = 6
TICK_PX = 3
BAR_FILL = (60, 220, 100)
TICK_HI = (226, 36, 36)
TICK_LO = (70, 120, 255)


def margin_ok(gap_px: int) -> bool:
    """gap_px = clear rows between the fill edge and the tick edge."""
    return abs(gap_px) >= MARGIN_PX


def edge_gap(fill_px: int, tick_px: int) -> int:
    """Fill height and tick centre, both in px from the bar bottom -> clear rows between them."""
    return abs(fill_px - tick_px) - TICK_PX // 2 - 1


def draw_vbar(dr, box, frac, tick_frac, colours, lo_frac=None) -> dict:
    """Vertical bar in box (x0, y0, x1, y1; rows y0..y1-1), fill rising from the bottom, a 3 px tick
    reaching 6 px past both bar edges. Fractions are of the bar height; returns the pixel rows."""
    x0, y0, x1, y1 = box
    h = y1 - y0
    dr.rectangle((x0 - 2, y0 - 2, x1 + 1, y1 + 1), fill=colours.get("frame", (90, 98, 108)))
    dr.rectangle((x0, y0, x1 - 1, y1 - 1), fill=colours["well"])
    fill_top_y = y1 - int(round(frac * h))
    if fill_top_y < y1:
        dr.rectangle((x0, fill_top_y, x1 - 1, y1 - 1), fill=colours.get("fill", BAR_FILL))
    out = {"fill_top_y": fill_top_y}
    for key, f, col in (("tick_y", tick_frac, colours.get("tick", TICK_HI)),
                        ("lo_y", lo_frac, colours.get("lo", TICK_LO))):
        if f is None:
            continue
        ty = y1 - int(round(f * h))
        dr.rectangle((x0 - 6, ty - TICK_PX // 2, x1 + 5, ty + TICK_PX // 2), fill=col)
        out[key] = ty
    return out


def _hue_rows(block: np.ndarray, ch: int, d: float) -> np.ndarray:
    m = block.astype(float).mean(axis=1)
    other = np.delete(m, ch, axis=1).max(axis=1)
    return np.nonzero(m[:, ch] - other > d)[0]


def read_vbar(arr: np.ndarray, box, lo: bool = False) -> dict | None:
    """Read a draw_vbar bar from (degraded) pixels: topmost fill row inside the bar, tick centres from
    the tick stubs outside the bar edges. None when a part cannot be found."""
    x0, y0, x1, y1 = box
    ya, yb = y0 - 4, y1 + 4
    inner = arr[ya:yb, x0 + 3:x1 - 3, :3]
    stubs = np.concatenate([arr[ya:yb, x0 - 5:x0 - 2, :3], arr[ya:yb, x1 + 2:x1 + 5, :3]], axis=1)
    g = _hue_rows(inner, 1, 25)
    t = _hue_rows(stubs, 0, 40)
    if len(g) == 0 or len(t) == 0:
        return None
    out = {"fill_top_y": int(ya + g.min()), "tick_y": float(ya + t.mean())}
    if lo:
        b = _hue_rows(stubs, 2, 40)
        if len(b) == 0:
            return None
        out["lo_y"] = float(ya + b.mean())
    return out


__all__ = ["THEMES", "chassis", "panel", "bevel", "draw_mono", "read_mono", "read_tag", "draw_7seg", "read_7seg", "degrade",
           "axes", "tag", "plant_name", "pitch", "line_h", "mono_w", "seg_window", "ImageFilter",
           "MARGIN_PX", "margin_ok", "edge_gap", "draw_vbar", "read_vbar"]
