"""Independent gauge checker.  The instrument screen is a fixed grid of captioned panels (2..10); each panel
holds a needle dial, a vertical bargraph or a 7-segment readout with its HI limit printed below it.  The grid
is found from the caption strips (OCR), each panel's kind from its own geometry (rim ticks / red strip beside
a bar / dark display well), and each reading from pixels: needle angle + full-scale label + red arc start
(dial), cyan fill top + red strip end + scale labels (bar), lit segments + HI text (7-seg).  Every template
is then answered from the readings.  No scenetruth imports; the layout constants below were read from the
generator's drawing code only."""
from __future__ import annotations

import math
import re

import numpy as np

from . import core

MAXES = [50, 100, 150, 200, 250]
CAP = 13
CONTENT = (6, 36, 762, 450)                       # COPIED chassis content box
LAYOUTS = {(2, 1): (2, 2), (3, 1): (3, 3), (3, 2): (4, 6), (4, 2): (7, 8), (5, 2): (9, 10),  # grid -> n range
           (6, 2): (11, 12), (5, 3): (13, 15), (6, 3): (16, 18), (5, 4): (19, 20)}  # COPIED d11-d14 screens

def _ink(a: np.ndarray, theme: str) -> np.ndarray:
    g = core.lum(a)
    grey = a.max(2) - a.min(2) < 40
    return grey & ((g > 135) if theme == "dark" else (g < 90))


def _ray(m: np.ndarray, cx: float, cy: float, ang: float, r0: float, r1: float) -> float:
    rs = np.arange(r0, r1, 0.7)
    t = math.radians(ang)
    xs = np.rint(cx + rs * math.sin(t)).astype(int)
    ys = np.rint(cy - rs * math.cos(t)).astype(int)
    ok = (xs >= 0) & (ys >= 0) & (xs < m.shape[1]) & (ys < m.shape[0])
    return float(m[ys[ok], xs[ok]].mean()) if ok.any() else 0.0


def _label_region(cx, cy, R, ang):
    size = 11 if R > 60 else 10
    lx, ly = cx + 0.6 * R * math.sin(math.radians(ang)), cy - 0.6 * R * math.cos(math.radians(ang))
    p, lh = core.pitch(size), core.line_h(size)
    return size, (lx - 1.5 * p - 5, ly - lh / 2 - 5, lx + 1.5 * p + 6, ly + lh / 2 + 6)


def _scores(g, texts, size, region):
    sc = {}
    for t in texts:
        hits = core.find_text(g, t, [(size, False)], region=region, min_score=0.0)
        sc[t] = hits[0][0] if hits else 0.0
    return sc


def _joint_scale(g, a_texts, a_reg, b_texts, b_reg, size, tag):
    """Full scale from two printed labels at once: each candidate max is scored by BOTH of its labels
    (e.g. end '250' and first '50'), so one blurred or nested label ('25' inside '125') cannot decide alone."""
    sa, sb = _scores(g, a_texts, size, a_reg), _scores(g, b_texts, size, b_reg)
    j = {mx: (sa[ta] + sb[tb], min(sa[ta], sb[tb])) for mx, ta, tb in zip(MAXES, a_texts, b_texts)}
    best = sorted(MAXES, key=lambda m: j[m][0], reverse=True)
    m0, m1 = best[0], best[1]
    if j[m0][1] < 0.6 or j[m0][0] < 1.45 or j[m0][0] - j[m1][0] < 0.08:
        raise core.Abstain(f"{tag} {m0}:{j[m0][0]:.2f}/{j[m0][1]:.2f} {m1}:{j[m1][0]:.2f} sz{size}")
    return m0


def _ticks_ok(ink: np.ndarray, cx, cy, R) -> bool:
    """Major ticks (every 54 deg) must show ink near the rim; the gaps half-way between them must not."""
    def best(a):
        return max(_ray(ink, cx, cy, a + d, 0.76 * R, 0.84 * R) for d in np.arange(-2, 2.01, 0.5))
    on = [best(-135 + 54 * k) for k in range(6)]
    off = [_ray(ink, cx, cy, -135 + 54 * k + 40, 0.76 * R, 0.84 * R) for k in range(5)]
    return sum(v > 0.5 for v in on) >= 5 and max(off) < 0.3


def _needle(ink: np.ndarray, cx, cy, R) -> float:
    angs = np.arange(-140, 140.01, 0.25)
    sc = np.array([_ray(ink, cx, cy, a, 0.16 * R, 0.36 * R) for a in angs])
    i = int(sc.argmax())
    if sc[i] < 0.85:
        raise core.Abstain(f"needle-faint {sc[i]:.2f}")
    if (sc[np.abs(angs - angs[i]) > 12] > 0.5).any():
        raise core.Abstain("needle-ambiguous")
    w = (np.abs(angs - angs[i]) <= 4) & (sc > 0.5)
    return float((angs[w] * sc[w]).sum() / sc[w].sum())


def _full_scale(g: np.ndarray, cx, cy, R) -> int:
    """Full scale is read twice: the 135 deg end label and the first major label (mx/5); both must agree."""
    size, ra = _label_region(cx, cy, R, 135)
    _, rb = _label_region(cx, cy, R, -81)
    return _joint_scale(g, [str(mx).rjust(3) for mx in MAXES], ra, [str(mx // 5) for mx in MAXES], rb, size,
                        "label-unread")


def _dial_hi(a: np.ndarray, cx, cy, R, mx) -> int:
    red = (a[..., 0] - a[..., 1:].max(2)) > 80
    angs = np.arange(-135, 135.01, 0.5)
    on = np.array([_ray(red, cx, cy, t, 0.9 * R, 0.95 * R) > 0.5 for t in angs])
    if not on.any() or not on[angs > 120].all():
        raise core.Abstain("no-red-arc")
    start = float(angs[int(np.argmax(on))])
    k = round((start + 135) / 27)
    if abs(start - (-135 + 27 * k)) > 5 or not 6 <= k <= 9 or on[angs < start].any():
        raise core.Abstain(f"red-arc-odd {start:.1f}")
    return mx * k // 10


# ------------------------------------------------------------------------------------------ layout
def _cells(cols, rows, shape=(480, 768)):
    x0, y0 = CONTENT[:2]  # larger d11+ screens keep the same frame margins
    x1, y1 = shape[1] - (768 - CONTENT[2]), shape[0] - (480 - CONTENT[3])
    cw, ch = (x1 - x0) // cols, (y1 - y0) // rows
    return [(x0 + c * cw + 3, y0 + r * ch + 3, x0 + (c + 1) * cw - 3, y0 + (r + 1) * ch - 3)
            for r in range(rows) for c in range(cols)]


def _cap(g, box):
    x0, y0 = box[0], box[1]
    p = core.pitch(CAP)
    strip = (x0 + 5, y0 + 4, min(box[2] - 40, x0 + 9 + 8 * p), y0 + 6 + core.line_h(CAP))
    txt, sc, _ = core.ocr_box(g, strip, [(CAP, False)], ["AA-999", "AA-999s"])
    if txt is None or sc < 0.6 or not core.TAG_RE.fullmatch(txt):
        return None
    return txt


def _suffix_cap(g, layout, tag):
    """Caption OCR can drop a faint suffix letter ('FT-110A' read as 'FT-110'): when the bare tag is on
    screen, match the full question tag in that caption strip and require it to beat the other suffixes."""
    if not tag[-1].isalpha():
        return None
    boxes = [b for t, b in layout if t == tag[:-1]]
    if len(boxes) != 1:
        return None
    x0, y0, x1, _ = boxes[0]
    p = core.pitch(CAP)
    strip = (x0 + 3, y0 + 2, min(x1 - 38, x0 + 11 + 8 * p), y0 + 8 + core.line_h(CAP))
    hits = core.find_text(g, tag, [(CAP, False)], region=strip, min_score=0.6)
    if not hits:
        return None
    _, x, y, _, _ = hits[0]
    lh = core.line_h(CAP)
    sc = _scores(g, list("ABC"), CAP, (x + 6 * p - 2, y - 2, x + 7 * p + 3, y + lh + 2))
    others = max(v for c, v in sc.items() if c != tag[-1])
    return tag[:-1] if sc[tag[-1]] >= 0.7 and sc[tag[-1]] - others >= 0.1 else None


def _layout(g):
    """The grid whose caption strips read as tags in a prefix of its cells, with the count in its range."""
    found = []
    for (cols, rows), (lo, hi) in LAYOUTS.items():
        boxes = _cells(cols, rows, g.shape)
        caps = [_cap(g, b) for b in boxes]
        n = sum(c is not None for c in caps)
        if lo <= n <= hi and all(c is not None for c in caps[:n]) and len(set(caps[:n])) == n:
            found.append(list(zip(caps[:n], boxes[:n])))
    # row 0 of a 3x2 grid is a 3x1 grid, etc.: the true grid is the one whose cells all carry a caption,
    # so a smaller grid that fits is a subset of it -- take the most captions, abstain on a tie
    found.sort(key=len, reverse=True)
    if not found or (len(found) > 1 and len(found[0]) == len(found[1])):
        raise core.Abstain(f"layout {len(found)}")
    return found[0]


def _inner(box):
    x0, y0, x1, y1 = box
    return x0 + 5, y0 + core.line_h(CAP) + 10, x1 - 5, y1 - 5


# ------------------------------------------------------------------------------------------ bar
def _bar_geo(inner):
    x0, y0, x1, y1 = inner
    bx0 = (x0 + x1) // 2 - 15 + 14
    return bx0, y0 + 12, y1 - 12


def _is_bar(a, inner):
    bx0, by0, by1 = _bar_geo(inner)
    red = (a[..., 0] - a[..., 1:].max(2)) > 80
    return red[by0 + 1:by0 + 6, bx0 + 37:bx0 + 41].mean() > 0.8 and not red[by0 + 1:by0 + 6, bx0 + 5:bx0 + 25].any()


def _bar(a, g, inner):
    bx0, by0, by1 = _bar_geo(inner)
    L = by1 - by0
    sl = slice(bx0 + 6, bx0 + 25)
    cyan = (core.cdist(a[by0 - 1:by1 + 2, sl], core.CYAN) < 90).mean(1) > 0.5
    rows = np.flatnonzero(cyan)
    if not len(rows) or rows[-1] < L - 1 or len(rows) != rows[-1] - rows[0] + 1:
        raise core.Abstain("bar-fill")
    top = by0 - 1 + rows[0]
    red = ((a[by0 - 1:by1 + 2, bx0 + 37:bx0 + 41, 0] - a[by0 - 1:by1 + 2, bx0 + 37:bx0 + 41, 1:].max(-1)) > 80
           ).mean(1) > 0.5
    rr = np.flatnonzero(red)
    if not len(rr) or len(rr) != rr[-1] - rr[0] + 1:
        raise core.Abstain("bar-red")
    hy = by0 - 1 + rr[-1]
    lx = bx0 - 20 - 3 * core.pitch(11)
    lh = core.line_h(11)
    reg = lambda yy: (lx - 6, yy - lh // 2 - 6, lx + 3 * core.pitch(11) + 6, yy - lh // 2 + lh + 6)
    mx = _joint_scale(g, [str(m).rjust(3) for m in MAXES], reg(by0), [str(m // 2) for m in MAXES], reg(by0 + L // 2),
                      11, "bar-scale")
    k = (by1 - hy) / L * 10
    if abs(k - round(k)) > 0.3 or not 6 <= round(k) <= 9:
        raise core.Abstain(f"bar-hi {k:.2f}")
    return round((by1 - top) / L * mx), mx * round(k) // 10, mx


# ------------------------------------------------------------------------------------------ 7-seg
def _seg_geo(inner, n):
    x0, y0, x1, y1 = inner
    h = int(min(64, (y1 - y0) * 0.42, (x1 - x0 - 24) / (n * 0.74 + 0.3)))
    ww = int(n * 0.74 * h + 0.3 * h)
    wx, wy = (x0 + x1) // 2 - ww // 2, y0 + int((y1 - y0) * 0.16)
    return h, (wx, wy, wx + ww, wy + int(h * 1.36)), (wx + int(0.2 * h), wy + int(0.18 * h))


def _is_seg(g, inner, n, well_max=45):
    h, (wx0, wy0, wx1, wy1), _ = _seg_geo(inner, n)
    ym = slice(wy0 + 4, wy1 - 3)
    well = float(np.median(np.r_[g[ym, wx0 + 3], g[ym, wx1 - 3]]))
    out = float(np.median(np.r_[g[ym, wx0 - 5], g[ym, wx1 + 5]]))
    return well < well_max and out - well > 18


def _local_ink(a, g, cx, cy, R):
    """Glare, low contrast and resampling push thin dial ink past the fixed theme threshold: ink here is any
    grey pixel far from this dial's own face brightness (median of the disc between hub and labels)."""
    yy, xx = np.ogrid[:g.shape[0], :g.shape[1]]
    rr = np.hypot(xx - cx, yy - cy)
    face = float(np.median(g[(rr > 0.5 * R) & (rr < 0.7 * R)]))
    grey = a.max(2) - a.min(2) < 40
    return grey & (np.abs(g - face) > 70) & (rr < 1.2 * R)


def _seg(a, g, theme, inner, n):
    h, (wx0, wy0, wx1, wy1), (ox, oy) = _seg_geo(inner, n)
    lit = (a.max(2) > 120) & (a.max(2) - a.min(2) > 60)
    r = max(1, int(0.04 * h))
    txt = ""
    for i in range(n):
        on = set()
        for s, (x, y) in core.seg_centres(ox, oy, h, i).items():
            f = lit[int(round(y)) - r:int(round(y)) + r + 1, int(round(x)) - r:int(round(x)) + r + 1].mean()
            if 0.25 < f < 0.75:
                raise core.Abstain(f"seg-unsure {f:.2f}")
            if f >= 0.75:
                on.add(s)
        ch = core.SEG_LOOKUP.get(frozenset(on), " " if not on and txt.strip() == "" else None)
        if ch is None:
            raise core.Abstain(f"seg-pattern {sorted(on)}")
        txt += ch
    if not txt.strip() or not txt.strip().isdigit():
        raise core.Abstain(f"seg-text {txt!r}")
    # the HI text is red in both themes: a redness image turns it into light-on-dark for the OCR
    gg = np.clip((a[..., 0] - a[..., 1:].max(2)) * 2.0, 0, 255)
    p16, lh = core.pitch(16), core.line_h(16)
    hx = (inner[0] + inner[2]) // 2 - 6 * p16 // 2
    hy = wy1 + 12
    hi_head, hs, _, _ = core.read_at(gg, hx, hy, 16, True, "AA", search=2)
    ink3 = (gg[hy:hy + lh, hx + 3 * p16 + 2:hx + 4 * p16 - 2] > 100).mean()
    if hi_head != "HI" or hs < 0.6 or 0.01 < ink3 < 0.04:
        raise core.Abstain(f"seg-hi-head {hi_head} {ink3:.3f}")
    pat, x = ("999", hx + 3 * p16) if ink3 >= 0.04 else ("99", hx + 4 * p16)
    t, sc, _, _ = core.read_at(gg, x, hy, 16, True, pat, search=2)
    if t is None or sc < 0.7:
        raise core.Abstain("seg-hi-unread")
    hi = int(t)
    mxs = [50] if n == 2 else MAXES[1:]
    legal = {m * k // 10 for m in mxs for k in range(6, 10)}
    if hi not in legal:
        raise core.Abstain(f"seg-hi {hi}")
    return int(txt), hi, None


# ------------------------------------------------------------------------------------------ panel
def _panel(a, g, theme, ink, box):
    inner = _inner(box)
    x0, y0, x1, y1 = inner
    R = int(min(x1 - x0, y1 - y0) / 2 - 6)
    cx, cy = (x0 + x1) // 2, (y0 + y1) // 2 + 2
    kinds = []
    if _is_bar(a, inner):
        kinds.append("bar")
    segs = [n for n in (2, 3) if _is_seg(g, inner, n)]
    if segs:
        kinds.append("7seg")
    if _ticks_ok(ink, cx, cy, R):
        kinds.append("dial")
    if not kinds:
        # degraded screen: the same three tests, against this panel's own face and a light-theme well
        # that glare and contrast loss lifted above the fixed limit
        segs = [n for n in (2, 3) if _is_seg(g, inner, n, 45 if theme == "dark" else 90)]
        if segs:
            kinds.append("7seg")
        ink = _local_ink(a, g, cx, cy, R)
        if _ticks_ok(ink, cx, cy, R):
            kinds.append("dial")
    if len(kinds) == 1 and segs == [2, 3]:
        # a narrow panel's window is as wide as the panel for both digit counts: the count whose segment
        # pattern, HI head and legal HI value all read is the one drawn
        reads = []
        for n in segs:
            try:
                reads.append(("7seg",) + _seg(a, g, theme, inner, n))
            except core.Abstain:
                pass
        if len(reads) == 1:
            return reads[0]
        raise core.Abstain(f"seg-count {len(reads)}")
    if len(kinds) != 1 or len(segs) > 1:
        raise core.Abstain(f"kind {kinds} {segs}")
    k = kinds[0]
    if k == "bar":
        return ("bar",) + _bar(a, g, inner)
    if k == "7seg":
        return ("7seg",) + _seg(a, g, theme, inner, segs[0])
    ang = _needle(ink, cx, cy, R)
    mx = _full_scale(g, cx, cy, R)
    return "dial", round((ang + 135) / 270 * mx), _dial_hi(a, cx, cy, R, mx), mx


def read_screen(a: np.ndarray, only: str | None = None) -> dict:
    g = core.lum(a)
    theme = core.theme_of(a)
    ink = _ink(a, theme)
    out = {}
    for tag, box in _layout(g):
        if only is None or tag == only:
            out[tag] = _panel(a, g, theme, ink, box)
    return out


def check(rgb: np.ndarray, task: dict):
    q = task["question"]
    a = rgb.astype(np.float64)
    m = re.match(r"(What does|How far is) ([A-Z]{2}-\d{3}[ABC]?) (read|below its HI)", q)
    if m:
        tag = m.group(2)
        lay = _layout(core.lum(a))
        tags = [t for t, _ in lay]
        near = core.closest_tag(tag, tags) or _suffix_cap(core.lum(a), lay, tag)
        if near is None:
            raise core.Abstain("tag-not-on-screen")
        r = read_screen(a, only=near)
        tag = near
        kind, v, hi, mx = r[tag]
        info = {"kind": kind, "v": v, "hi": hi, "max": mx}
        return (v if m.group(1) == "What does" else hi - v), info
    r = read_screen(a)
    info = {t: list(w) for t, w in r.items()}
    if q.startswith("How many instruments on this screen are above"):
        return sum(w[1] > w[2] for w in r.values()), info
    m = re.match(r"(How many|Which|Find the) ([A-Z]{2}) (instruments|transmitter)", q)
    if not m:
        raise core.Abstain("template")
    same = {t: w for t, w in r.items() if t.startswith(m.group(2) + "-")}
    if not same:
        raise core.Abstain("no-prefix")
    if m.group(1) == "How many":
        return sum(w[1] > w[2] for w in same.values()), info
    if "least headroom" in q:
        key = lambda t: same[t][2] - same[t][1]
    else:
        key = lambda t: -same[t][1]
    order = sorted(same, key=key)
    if len(order) < 2 or key(order[1]) - key(order[0]) < 2:
        raise core.Abstain("too-close")
    best = order[0]
    if m.group(1) == "Find the":
        return same[best][2], info
    pick = core.closest_tag(best, task.get("choices") or [])
    if pick is None:
        raise core.Abstain("choice")
    return pick, info
