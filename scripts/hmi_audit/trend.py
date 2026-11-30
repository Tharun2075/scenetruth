"""Independent trend checker: OCRs the y-axis top label (ymax), the first two time labels (t0, step) and
the legend tags, reads each pen's colour trace one minute column at a time, finds the dashed HI line by
its red dashes, and answers from that reading alone.  Any reading too close to a decision boundary
abstains.  No scenetruth imports; plot geometry and palette are COPIED render-spec literals."""
from __future__ import annotations

import re

import numpy as np

from . import core

X0, X1, Y0, Y1 = 62, 744, 72, 366  # COPIED plot box
PENS = {"yellow": (240, 220, 40), "cyan": (60, 210, 240), "magenta": (226, 92, 232), "green": (110, 232, 84),
        "white": (236, 236, 236), "blue": (84, 120, 255)}  # COPIED pen palette (white/blue only at d>=6)
BACK = {"well": (12, 15, 19), "grid": (52, 60, 70), "minor": (32, 38, 45), "hi": (236, 44, 44)}
LAB = 11
LEVELS = {1: 2, 2: 2, 3: 3, 4: 3, 5: 4, 6: 5, 7: 6, 8: 6, 11: 6, 12: 6, 13: 6, 14: 6}  # COPIED pens per difficulty
TAG_PATS = ["AA-999", "AA-999s"]
GUARD = 3.0  # px: a reading this close to a boundary (HI line, another pen) abstains


def _ocr(go, box, pats, size=LAB, bold=False):
    txt, sc, _ = core.ocr_box(go, box, [(size, bold)], pats)
    if txt is None or sc < 0.5:
        raise core.Abstain(f"ocr {box} {txt}")
    return txt


def axes(go):
    top = _ocr(go, (X0 - 40, Y0 - 9, X0 - 4, Y0 + 9), ["999"])
    ymax = int(top)
    if ymax not in (100, 150, 200, 250):
        raise core.Abstain(f"ymax {ymax}")
    lw = 5 * core.pitch(LAB)
    box = lambda k: (X0 + k * (X1 - X0) / 6 - lw / 2 - 3, Y1 + 4,  # noqa: E731
                     X0 + k * (X1 - X0) / 6 + lw / 2 + 3, Y1 + 6 + core.line_h(LAB) + 1)
    try:
        ts = [_ocr(go, box(k), ["99:99"]) for k in (0, 1)]
        t0 = core.tmin(ts[0])
        step = (core.tmin(ts[1]) - t0) % 1440
        if step not in (5, 10):
            raise core.Abstain(f"step {step}")
        return ymax, t0, step
    except core.Abstain as e:
        return (ymax, *_ticks_agree(go, box, e))


def _ticks_agree(go, box, err):
    """Dim, noisy time labels: read all seven ticks at any score and keep the (t0, step) that 5+ of them
    spell exactly; a lone low-score read is never trusted, and a tie or fewer than 5 keeps the abstain."""
    reads = []
    for k in range(7):
        txt, _, _ = core.ocr_box(go, box(k), [(LAB, False)], ["99:99"])
        ok = txt is not None and len(txt) == 5 and txt[2] == ":" and int(txt[:2]) < 24 and int(txt[3:]) < 60
        reads.append(core.tmin(txt) if ok else None)
    votes = {}
    for k, m in enumerate(reads):
        for step in (5, 10):
            if m is not None:
                c = ((m - k * step) % 1440, step)
                votes[c] = sum(1 for kk, mm in enumerate(reads) if mm == (c[0] + kk * step) % 1440)
    best = sorted(votes.items(), key=lambda kv: -kv[1])
    if not best or best[0][1] < 5 or (len(best) > 1 and best[1][1] == best[0][1]):
        raise err
    return best[0][0]


def classify(a, refs=None):
    """Per-pixel nearest palette entry inside the plot; -1 for background/grid/HI/unsure.  refs (pen name ->
    swatch colour read off this image's legend) replaces the nominal colour so faded pens still classify."""
    sub = a[Y0 + 1:Y1, X0 + 1:X1]
    names = list(PENS) + list(BACK)
    pens = [refs.get(n, (1e4, 1e4, 1e4)) if refs else c for n, c in PENS.items()]  # pens off the legend never match
    d = np.stack([core.cdist(sub, c) for c in pens + list(BACK.values())], -1)
    k = d.argmin(-1)
    k[d.min(-1) > 70] = -1
    k[k >= len(PENS)] = -1
    return k, names


def legend(a, go, need, deep):
    """Legend slots sit at COPIED fixed x steps; each slot's swatch interior is matched to the nearest pen
    colour (with a clear margin to the runner-up, so faded swatches still read) and its tag is OCR'd."""
    out, swatch = {}, {}
    ly = Y1 + 28
    step = 24 + 7 * core.pitch(13) + (20 if deep else 36)
    names, cols = list(PENS), np.array(list(PENS.values()), float)
    for k in range(need):
        lx = X0 + k * step
        patch = a[ly + 5:ly + 10, lx + 3:lx + 14].reshape(-1, 3)
        if patch.std(0).max() > 30:
            raise core.Abstain(f"legend-swatch {k}")
        d = np.sqrt(((cols - np.median(patch, 0)) ** 2).sum(1))
        o = np.argsort(d)
        if d[o[0]] > 100 or d[o[1]] - d[o[0]] < 20:
            raise core.Abstain(f"legend-colour {k}")
        name = names[o[0]]
        x = lx + 24
        tag, sc, _ = core.ocr_box(go, (x - 2, ly - 1, x + 7 * core.pitch(13) + 2, ly + core.line_h(13)),
                                  [(13, False)], TAG_PATS)
        if tag is None or sc < 0.5:
            raise core.Abstain(f"legend-tag {name}")
        if name in out:
            raise core.Abstain(f"legend-dup {name}")
        out[name] = (names.index(name), tag)
        swatch[name] = tuple(np.median(patch, 0))
    if len(out) < 2 or len({t for _, t in out.values()}) != len(out):
        raise core.Abstain("legend")
    return out, swatch


def _centre(k, ci, x):
    """Centre row of pen ci in plot column x (plot-local), None if absent or split by another pen."""
    if not 0 <= x < k.shape[1]:
        return None
    ys = np.nonzero(k[:, x] == ci)[0]
    if len(ys) < 2 or np.diff(ys).max() > 1:
        return None
    return (ys[0] + ys[-1]) / 2


def _seg_fit(k, ci, xv, s, px):
    """Vertex y from a least-squares line through the visible pen centres strictly inside one segment
    (2 px clear of both vertices); None unless 3+ columns span 3+ px and every one sits within 0.75 px of the line."""
    ds = [d for d in range(2, int(px) - 1) if 0 <= xv + s * d < k.shape[1]]
    pts = [(d, c) for d in ds if (c := _centre(k, ci, xv + s * d)) is not None]
    if len(pts) < 3 or pts[-1][0] - pts[0][0] < 3:
        return None
    d, c = np.array(pts, float).T
    b, a = np.polyfit(d, c, 1)
    if np.abs(a + b * d - c).max() > 0.75:
        return None
    return float(a)


def trace(k, ci, n_min):
    """Pixel y (image rows) at every minute vertex, from straight-segment extrapolation on both sides."""
    px = (X1 - X0) / (n_min - 1)
    out = []
    for i in range(n_min):
        xv = round(i * px) - 1  # plot-local column of the vertex
        ests = []
        for s in (-1, 1):
            c2, c4 = _centre(k, ci, xv + 2 * s), _centre(k, ci, xv + 4 * s)
            if c2 is not None and c4 is not None:
                ests.append(2 * c2 - c4)
            else:  # gap-aware: the segment to the next vertex is straight, so fit it from any visible columns on it
                e = _seg_fit(k, ci, xv, s, px)
                if e is not None:
                    ests.append(e)
        c0 = _centre(k, ci, xv)
        if not ests and c0 is not None:
            ests = [c0]
        if not ests or (len(ests) == 2 and abs(ests[0] - ests[1]) > 4):
            out.append(None)
        else:
            out.append(Y0 + 1 + float(np.mean(ests)))
    return _chain(k, ci, out, px)


def _chain(k, ci, out, px):
    """Gap-aware second pass: a hidden vertex next to a read one lies on the straight segment through the
    read vertex and any visible pen centre on that segment at least half a segment away from it (so a centre
    error grows at most 2x).  Read from the left, then the right; both must agree within 2 px."""
    res = list(out)
    for i in [i for i, y in enumerate(out) if y is None]:
        ests = []
        for s in (-1, 1):
            j = i + s
            if not 0 <= j < len(out) or out[j] is None:
                continue
            xa, xb = round(j * px) - 1, round(i * px) - 1  # plot-local columns: read vertex, hidden vertex
            ya = out[j] - Y0 - 1
            for x in sorted(range(min(xa, xb) + 1, max(xa, xb)), key=lambda x: abs(x - xb)):
                f = (x - xa) / (xb - xa)
                if f < 0.5 or abs(x - xb) < 2:
                    continue
                c = _centre(k, ci, x)
                if c is not None:
                    ests.append(ya + (c - ya) / f)
                    break
        if ests and max(ests) - min(ests) <= 2:
            res[i] = Y0 + 1 + float(np.mean(ests))
    return res


def hi_row(a):
    sub = a[Y0 + 1:Y1, X0 + 1:X1]
    rows = (core.cdist(sub, BACK["hi"]) < 60).sum(1)
    if rows.max() < 0.3 * (X1 - X0):
        raise core.Abstain("no-hi-line")
    ys = np.nonzero(rows >= 0.5 * rows.max())[0]
    if ys[-1] - ys[0] > 3:
        raise core.Abstain("hi-rows")
    return Y0 + 1 + (ys[0] + ys[-1]) / 2


class Reading:
    def __init__(self, a, go, need, deep):
        self.ymax, self.t0, self.step = axes(go)
        self.n = 6 * self.step + 1
        self.leg, sw = legend(a, go, need, deep)
        self.a = a
        self.k, _ = classify(a, sw)
        self.tag2pen = {t: (name, ci) for name, (ci, t) in self.leg.items()}
        self.yh = hi_row(a)
        self.hi_px = self.yh
        self._tr = {}

    def px(self, tag):
        if tag not in self.tag2pen:
            raise core.Abstain(f"tag-not-in-legend {tag}")
        if tag not in self._tr:
            self._tr[tag] = trace(self.k, self.tag2pen[tag][1], self.n)
        return self._tr[tag]

    def val(self, y):
        return (Y1 - y) / (Y1 - Y0) * self.ymax

    def at(self, tag, i):
        y = self.px(tag)[i]
        if y is None:
            raise core.Abstain(f"hidden {tag}@{i}")
        return y

    def full(self, tag):
        ys = list(self.px(tag))
        for i, y in enumerate(ys):  # one hidden minute is bridged only when both neighbours sit on one side of HI
            if y is None:
                nb = [ys[j] for j in (i - 1, i + 1) if 0 <= j < len(ys) and ys[j] is not None]
                if len(nb) < 1 or len({v < self.yh for v in nb}) != 1 or (i in (0, len(ys) - 1)) != (len(nb) == 1):
                    raise core.Abstain(f"hidden {tag}@{i}")
                ys[i] = float(np.mean(nb))
        return ys

    def above(self, y):
        if abs(y - self.yh) < GUARD:
            raise core.Abstain("margin<2px")
        return y < self.yh

    def minute(self, hhmm):
        i = (core.tmin(hhmm) - self.t0) % 1440
        if not 0 <= i < self.n:
            raise core.Abstain("time-off-axis")
        return i

    def tags(self):
        return [t for _, t in sorted(self.leg.values())]


def _clear_far(r, ia, ib, up):
    """True when the far side of HI between visible minutes ia and ib holds only well, grid and HI
    pixels: a pen that left its side there sits 6+ px past HI, so it would show (or be covered by
    something that shows) in that band.  Any other pixel, pen or cover, keeps the abstain."""
    pm = (X1 - X0) / (r.n - 1)
    xa, xb = int(X0 + ia * pm) + 2, int(np.ceil(X0 + ib * pm)) - 1
    ya, yb = (int(r.yh) + 4, Y1) if up else (Y0 + 1, int(r.yh) - 3)
    band = r.a[ya:yb, xa:xb]
    if band.size == 0:
        return False
    d = np.min(np.stack([core.cdist(band, c) for c in BACK.values()]), 0)
    return bool(d.max() < 40)


def _sides(r, tag, run=2):
    """Above/below-HI flag per minute for crossing counts: a hidden run of up to ``run`` minutes is
    bridged from its visible neighbours; the generator keeps every pen on one side of HI for 3+ minutes,
    so a gap of up to ``run`` minutes with the same side at both ends hides no crossing, and one of up to
    2*run+1 minutes with different sides hides exactly one (a second and third crossing need 3+3 hidden minutes)."""
    ys = list(r.px(tag))
    ab = [None if y is None else r.above(y) for y in ys]
    i = 0
    while i < len(ab):
        if ab[i] is not None:
            i += 1
            continue
        j = i
        while j < len(ab) and ab[j] is None:
            j += 1
        nb = {ab[k] for k in (i - 1, j) if 0 <= k < len(ab)}
        if not nb or j - i > (2 * run + 1 if len(nb) == 2 else run):  # two hidden crossings need 6+ minutes
            if not (len(nb) == 1 and 0 < i and j < len(ab) and _clear_far(r, i - 1, j, ab[i - 1])):
                raise core.Abstain(f"hidden {tag}@{i}+{j - i}")
        ab[i:j] = [ab[i - 1] if i > 0 else ab[j]] * (j - i)
        i = j
    return ab


def _ups(r, ys):
    ab = [r.above(y) for y in ys]
    return [j for j in range(1, len(ab)) if ab[j] and not ab[j - 1]]


def _rank(r, i, rank):
    col = sorted((r.at(t, i), t) for t in r.tags())  # smallest y = highest value
    for j in (rank - 2, rank - 1):
        if 0 <= j and j + 1 < len(col) and col[j + 1][0] - col[j][0] < GUARD:
            raise core.Abstain("rank-tie")
    return col[rank - 1][1]


def _peak(r, tag):
    ys = r.full(tag)
    i = int(np.argmin(ys))
    rest = [y for j, y in enumerate(ys) if abs(j - i) > 1]
    if min(rest) - ys[i] < GUARD:
        raise core.Abstain("peak-tie")
    return i


def _hhmm(m):
    return f"{(m // 60) % 24:02d}:{m % 60:02d}"


def solve(r, q):
    m = re.match(r"On this trend, what did (\S+) read at (\d\d:\d\d)", q)
    if m:
        return int(round(r.val(r.at(m.group(1), r.minute(m.group(2))))))
    m = re.match(r"At what time \(HH:MM\) did (\S+) reach its highest", q)
    if m:
        return _hhmm(r.t0 + _peak(r, m.group(1)))
    m = re.match(r"How many separate times did (\S+) rise above the dashed HI", q)
    if m:
        return len(_ups(r, r.full(m.group(1))))
    m = re.match(r"Which pen was highest at (\d\d:\d\d)\?", q)
    if m:
        return _rank(r, r.minute(m.group(1)), 1)
    m = re.match(r"At (\d\d:\d\d), which pen had the (\w+) highest value\?", q)
    if m:
        return _rank(r, r.minute(m.group(1)), ["first", "second", "third", "fourth", "fifth"].index(m.group(2)) + 1)
    m = re.match(r"How many pens were above the dashed HI alarm line at (\d\d:\d\d)\?", q)
    if m:
        i = r.minute(m.group(1))
        return sum(r.above(r.at(t, i)) for t in r.tags())
    m = re.match(r"What did (\S+) read at the moment (\S+) reached its highest", q)
    if m:
        return int(round(r.val(r.at(m.group(1), _peak(r, m.group(2))))))
    m = re.match(r"For how many minutes in total was (\S+) above the dashed HI", q)
    if m:
        return sum(r.above(y) for y in r.full(m.group(1)))
    if q.startswith("Which pen spent the most time in total above"):
        mins = sorted((sum(r.above(y) for y in r.full(t)), t) for t in r.tags())
        if mins[-1][0] - mins[-2][0] < 2:
            raise core.Abstain("minutes-tie")
        return mins[-1][1]
    m = re.match(r"Which pen was the (first|SECOND|THIRD)( one)? to cross", q)
    if m:
        n = {"first": 1, "SECOND": 2, "THIRD": 3}[m.group(1)]
        firsts = []
        for t in r.tags():
            u = _ups(r, r.full(t))
            if u:
                firsts.append((u[0], t))
        firsts.sort()
        if len(firsts) < n:
            raise core.Abstain("few-crossings")
        if any(abs(firsts[j][0] - firsts[j + 1][0]) < 1 for j in range(len(firsts) - 1) if j <= n):
            raise core.Abstain("cross-tie")
        return firsts[n - 1][1]
    m = re.match(r"At the moment (\S+) reached its highest value in this window, how many OTHER", q)
    if m:
        i = _peak(r, m.group(1))
        return sum(r.above(r.at(t, i)) for t in r.tags() if t != m.group(1))
    if q.startswith(("Look at every time a pen crosses the dashed HI alarm line going upward. Count only",
                     "Look at every time a pen crosses the solid red HI alarm line going upward.")):
        tags = r.tags()
        ab = {t: _sides(r, t) for t in tags}
        raw = {t: [y is None for y in r.px(t)] for t in tags}
        unsure = {}  # minutes inside a hidden run whose visible ends sit on different sides of HI
        for t in tags:
            u, h, i = [False] * len(raw[t]), raw[t], 0
            while i < len(h):
                j = i
                while j < len(h) and h[j]:
                    j += 1
                if j > i and (i == 0 or j == len(h) or ab[t][i - 1] != ab[t][j]):
                    u[i:j] = [True] * (j - i)
                i = j + 1 if j == i else j
            unsure[t] = u
        n = 0
        for t in tags:
            for j in range(1, len(ab[t])):
                if not ab[t][j] or ab[t][j - 1]:
                    continue
                # gap-aware: a crossing inside a hidden run (bridged with its left side, so found at the run's
                # first visible minute j) happened at some step j0 in [run start, j]; it counts only when every
                # such j0 gives the same crowded/not-crowded answer from the other pens' sure sides at j0 - 1
                j0 = j
                while j0 > 1 and unsure[t][j0 - 1]:
                    j0 -= 1
                votes = set()
                for jj in range(j0, j + 1):
                    sure = [ab[o][jj - 1] for o in tags if o != t and not unsure[o][jj - 1]]
                    votes.add(True if any(sure) else False if len(sure) == len(tags) - 1 else None)
                if votes != {True} and votes != {False}:
                    raise core.Abstain(f"bridged-crossing {t}@{j}")
                n += votes == {True}
        return n
    if q.startswith("Count every time ANY pen crosses the dashed HI alarm line going upward"):
        return sum(sum(1 for j in range(1, len(ab)) if ab[j] and not ab[j - 1]) for ab in map(lambda t: _sides(r, t), r.tags()))
    raise core.Abstain("unknown-template")


def check(rgb: np.ndarray, task: dict):
    a = rgb.astype(np.float64)
    g = core.lum(a)
    # glyph bank is light-on-dark; the plot well is always dark, so polarity comes from the page margin
    go = g if np.median(g[Y1 + 4:Y1 + 50, X0 - 60:X0 - 4]) < 128 else 255.0 - g
    d = task.get("difficulty") or 0
    if d not in LEVELS:
        raise core.Abstain(f"difficulty {d}")
    r = Reading(a, go, LEVELS[d], d >= 6)
    ans = solve(r, task["question"])
    if task.get("choices") and isinstance(ans, str) and ans not in task["choices"]:
        raise core.Abstain(f"not-a-choice {ans}")
    return ans, {"ymax": r.ymax, "t0": _hhmm(r.t0), "step": r.step, "pens": len(r.leg)}
