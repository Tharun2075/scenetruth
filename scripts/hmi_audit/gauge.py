"""Independent gauge checker for round dials: finds the named panel caption, the dial hub below it, the
dial rim, the needle angle (ray scan) and the full-scale label (template match), and the HI limit from where
the red rim arc starts.  Answers 'read' and 'headroom' questions on dials only; bar and 7-segment widgets
and every other template abstain.  No scenetruth imports."""
from __future__ import annotations

import math
import re

import numpy as np

from . import core

MAXES = [50, 100, 150, 200, 250]
CAP_FONTS = [(13, False), (13, True)]


def _ink(a: np.ndarray, theme: str) -> np.ndarray:
    g = core.lum(a)
    grey = a.max(2) - a.min(2) < 40
    return grey & ((g > 135) if theme == "dark" else (g < 90))


def _erode(m: np.ndarray, r: int = 2) -> np.ndarray:
    out = m.copy()
    for dy in range(-r, r + 1):
        for dx in range(-r, r + 1):
            out &= np.roll(np.roll(m, dy, 0), dx, 1)
    return out


def _ray(m: np.ndarray, cx: float, cy: float, ang: float, r0: float, r1: float) -> float:
    rs = np.arange(r0, r1, 0.7)
    t = math.radians(ang)
    xs = np.rint(cx + rs * math.sin(t)).astype(int)
    ys = np.rint(cy - rs * math.cos(t)).astype(int)
    ok = (xs >= 0) & (ys >= 0) & (xs < m.shape[1]) & (ys < m.shape[0])
    return float(m[ys[ok], xs[ok]].mean()) if ok.any() else 0.0


def _caption(g: np.ndarray, tag: str):
    hits = core.find_text(g, tag, CAP_FONTS, min_score=0.7, polarity=1)
    if not hits:
        raise core.Abstain("caption-not-found")
    return hits[0][1] - 7, hits[0][2] - 5


def _hub(ink: np.ndarray, x0: int, y0: int):
    cand = [c for c in core.components(_erode(ink), min_px=1) if c["cx"] > x0 + 20 and c["cy"] > y0 + 30]
    if not cand:
        raise core.Abstain("no-hub")
    c = min(cand, key=lambda c: (c["cx"] - x0) + (c["cy"] - y0))
    return float(c["cx"]), float(c["cy"])


def _rim(g: np.ndarray, cx: float, cy: float) -> float:
    """Walk straight down from the hub (no ticks or labels there) until the face colour ends."""
    xs = slice(int(cx) - 3, int(cx) + 4)
    col = np.median(g[:, xs], axis=1)
    y = int(cy)
    ref = np.median(col[y + 14:y + 24])
    noise = max(6.0, 3 * float(np.std(col[y + 14:y + 24])))
    for yy in range(y + 24, min(g.shape[0] - 1, y + 200)):
        if abs(col[yy] - ref) > noise and abs(col[yy + 1] - ref) > noise:
            return float(yy - cy)
    raise core.Abstain("no-rim")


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


def _label(g, cx, cy, R, ang, texts):
    size = 11 if R > 60 else 10
    lx, ly = cx + 0.6 * R * math.sin(math.radians(ang)), cy - 0.6 * R * math.cos(math.radians(ang))
    p, lh = core.pitch(size), core.line_h(size)
    region = (lx - 1.5 * p - 5, ly - lh / 2 - 5, lx + 1.5 * p + 6, ly + lh / 2 + 6)
    sc = {}
    for t in texts:
        hits = core.find_text(g, t, [(size, False)], region=region, min_score=0.0)
        sc[t] = hits[0][0] if hits else 0.0
    best = sorted(sc, key=sc.get, reverse=True)
    if sc[best[0]] < 0.7 or sc[best[0]] - sc[best[1]] < 0.08:
        raise core.Abstain(f"label-unread {sc[best[0]]:.2f}")
    return best[0]


def _full_scale(g: np.ndarray, cx, cy, R) -> int:
    """Full scale is read twice: the 135 deg end label and the first major label (mx/5); both must agree."""
    end = int(_label(g, cx, cy, R, 135, [str(mx).rjust(3) for mx in MAXES]))
    first = int(_label(g, cx, cy, R, -81, [str(mx // 5) for mx in MAXES]))
    if first * 5 != end:
        raise core.Abstain(f"scale-mismatch {end} {first}")
    return end


def _hi(a: np.ndarray, cx, cy, R, mx) -> int:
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


def check(rgb: np.ndarray, task: dict):
    q = task["question"]
    m = re.match(r"(What does|How far is) ([A-Z]{2}-\d{3}[ABC]?) (read|below its HI)", q)
    if not m:
        raise core.Abstain("template")
    a = rgb.astype(np.float64)
    g = core.lum(a)
    theme = core.theme_of(a)
    ink = _ink(a, theme)
    x0, y0 = _caption(g, m.group(2))
    cx, cy = _hub(ink, x0, y0)
    R = _rim(g, cx, cy)
    # the dial must sit inside the captioned panel: below its header strip and right of its left edge
    # (a dial far below or right of the caption belongs to another panel: abstain rather than guess)
    inside = y0 + 18 < cy - R - 3 < y0 + 70 and x0 < cx - R - 3 < x0 + 130
    if not (35 <= R <= 200 and inside and _ticks_ok(ink, cx, cy, R)):
        raise core.Abstain("not-a-dial")
    ang = _needle(ink, cx, cy, R)
    mx = _full_scale(g, cx, cy, R)
    v = round((ang + 135) / 270 * mx)
    info = {"angle": round(ang, 1), "R": round(R), "max": mx}
    if m.group(1) == "What does":
        return v, info
    return _hi(a, cx, cy, R, mx) - v, info
