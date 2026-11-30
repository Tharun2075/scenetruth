"""Independent LCD checker: reads every faceplate (tag, PV/SP/OUT wells, lit mode button) from pixels
and answers the question from that reading alone.  No scenetruth imports."""
from __future__ import annotations

import re

import numpy as np

from . import core

MODES = {"AUT": core.OK, "MAN": core.WARN, "CAS": core.CYAN}  # lamp order left to right
ROLE = {"green": "pv", "cyan": "sp", "amber": "out"}


def _seg_points(h: float, n: int) -> np.ndarray:
    """Segment centres (a..g per cell) relative to the digit origin, generator geometry (pitch 0.74h, thick 0.17h)."""
    w, t = 0.52 * h, 0.17 * h
    pts = []
    for i in range(n):
        x = i * 0.74 * h
        l, r, top, mid, bot = x + t / 2, x + w - t / 2, t / 2, h / 2, h - t / 2
        pts += [((l + r) / 2, top), (r, (top + mid) / 2), (r, (mid + bot) / 2), ((l + r) / 2, bot),
                (l, (mid + bot) / 2), (l, (top + mid) / 2), ((l + r) / 2, mid)]     # a b c d e f g
    return np.array(pts)


def read_digits(a: np.ndarray, wl: dict):
    """The fixed geometry can sit a few px off the drawn well (frame bar in the crop, glyph cut at the bottom):
    the placed well is read first, then small vertical shifts; each must pass the segment-fit gate on its own."""
    err = None
    for dy in (0, 4, -4, 2, 6, -2, 8):
        w = dict(wl, y0=wl["y0"] + dy, y1=wl["y1"] + dy)
        if w["y0"] < 0 or w["y1"] > a.shape[0]:
            continue
        try:
            return _read_digits(a, w, 60.0)
        except core.Abstain as e:
            err = err or e
    raise err


def _read_digits(a: np.ndarray, wl: dict, delta: float):
    """Ghost-free bold 7-seg reader: the digits are anchored on the ink (glyph top, right edge of the last cell)
    and each segment is sampled at its centre (3x3 mean) over a small digit-height and +-2 px origin search;
    a segment is lit above the midpoint between the well floor and the brightest segment."""
    M = a.max(-1).astype(float)
    n = wl["n"]
    sub = M[wl["y0"] + 2:wl["y1"] - 1, wl["x0"] + 2:wl["x1"] - 1]
    floor = float(np.median(sub))
    on = sub > floor + delta
    on[on.mean(1) > 0.7] = False                       # bevel / frame lines, never glyph ink
    on[:, on.mean(0) > 0.9] = False
    on[:, on.sum(0) < 3] = False
    edge = np.r_[0:2, on.shape[1] - 2:on.shape[1]]     # a well-frame column cut by the well box: never a glyph
    on[:, edge[on[:, edge].mean(0) > 0.1]] = False      # 0.1: a rounded frame corner leaves ~5 px there
    ys, xs_ = np.nonzero(on.sum(1) >= 3)[0], np.nonzero(on.any(0))[0]
    if len(ys) < 5 or len(xs_) < 2:
        raise core.Abstain("empty-well")
    right, top = xs_.max() + 1, ys.min()            # in well-crop coordinates
    ink_h = ys.max() - ys.min() + 1                 # bars span the full cell height (+-1 px of resampling)
    thr = floor + delta
    best = None
    for h in np.arange(ink_h - 1.5, ink_h + 1.51, 0.25):
        t, e = 0.17 * h, 0.38 * 0.17 * h            # bar thickness, bar overrun past the corner centres
        ox0 = right - ((n - 1) * 0.74 * h + 0.52 * h)
        for dx in (-1, 0, 1):
            for dy in (-1, 0, 1):
                ox, oy = ox0 + dx, top + dy
                P = _seg_points(h, n) + [ox, oy]
                xi, yi = np.round(P[:, 0]).astype(int), np.round(P[:, 1]).astype(int)
                if xi.min() < 0 or yi.min() < 0 or xi.max() >= on.shape[1] or yi.max() >= on.shape[0]:
                    continue
                lit = sub[yi, xi] > thr
                pred = np.zeros_like(on)
                for (px, py), k, L in zip(P, "abcdefg" * n, lit):
                    if not L:
                        continue
                    if k in "adg":
                        hw, hh = 0.26 * h - t / 2 + e, t / 2
                    else:
                        hw, hh = t / 2, 0.25 * h - t / 2 + e
                    pred[max(0, int(np.ceil(py - hh))):int(py + hh) + 1, max(0, int(np.ceil(px - hw))):int(px + hw) + 1] = True
                iou = (pred & on).sum() / max(1, (pred | on).sum())
                if best is None or iou > best[0]:
                    best = (iou, lit, sub[yi, xi])
    if best is None:
        raise core.Abstain("empty-well")
    iou, litv, vals = best
    if iou < 0.7:
        raise core.Abstain(f"seg-fit {iou:.2f}")
    if np.abs((vals - thr) / max(1.0, vals.max() - floor)).min() < 0.05:  # a worn segment on the threshold: 4 vs 9
        raise core.Abstain("seg-ambiguous")
    out = ""
    for i in range(n):
        lit = frozenset(k for k, L in zip("abcdefg", litv[7 * i:7 * i + 7]) if L)
        if not lit and not out.strip("-"):
            out += " "
            continue
        ch = core.SEG_LOOKUP.get(lit)
        if ch is None:
            raise core.Abstain(f"bad-digit {sorted(lit)}")
        out += ch
    try:
        return int(out.strip())
    except ValueError:
        raise core.Abstain(f"bad-number {out}")


CX0, CY0, CX1, CY1, GAP = 6, 36, 762, 450, 6      # chassis content box and plate gap (layout only)


def layouts(width: int = 768):
    """Every faceplate grid the screen can show: n = 2..6 plates in one centred row, 7..9 in two rows;
    d11+ screens (11..14 plates, two rows of 146 px plates) are wider than 768 px."""
    if width != 768:
        for n in range(11, 15):
            ncol = (n + 1) // 2
            if max(768, 12 + ncol * 146 + GAP * (ncol - 1)) == width:
                ph = (CY1 - CY0 - GAP) // 2
                yield n, True, [(CX0 + c * 152, CY0 + r * (ph + GAP), CX0 + c * 152 + 146,
                                 CY0 + r * (ph + GAP) + ph) for r, c in (divmod(i, ncol) for i in range(n))]
    if width != 768:
        return
    W = CX1 - CX0
    for n in range(2, 7):
        pw = min(196, (W - GAP * (n - 1)) // n)
        left = CX0 + (W - (pw * n + GAP * (n - 1))) // 2
        yield n, False, [(left + i * (pw + GAP), CY0, left + i * (pw + GAP) + pw, CY1) for i in range(n)]
    for n in (7, 8, 9):
        ncol = (n + 1) // 2
        pw = (W - GAP * (ncol - 1)) // ncol
        ph = (CY1 - CY0 - GAP) // 2
        yield n, True, [(CX0 + c * (pw + GAP), CY0 + r * (ph + GAP), CX0 + c * (pw + GAP) + pw,
                         CY0 + r * (ph + GAP) + ph) for r, c in (divmod(i, ncol) for i in range(n))]


def _row_score(T: np.ndarray, boxes) -> float:
    """Caption-strip columns minus gap columns, in the strip rows of the first plate row."""
    p = np.median(T[CY0 + 5:CY0 + 20, :], 0)
    S = np.zeros(T.shape[1], bool)
    N = np.zeros(T.shape[1], bool)
    N[CX0:T.shape[1] - 6] = True
    for x0, y0, x1, y1 in boxes:
        if y0 == CY0:
            S[x0 + 4:x1 - 4] = True
            N[x0 + 1:x1 - 1] = False
    return float(p[S].mean() - p[N].mean()) if N.any() else float(p[S].mean())


def _ncc(u: np.ndarray, v: np.ndarray) -> float:
    u, v = u - u.mean(), v - v.mean()
    return float((u * v).sum() / (np.sqrt((u * u).sum() * (v * v).sum()) + 1e-9))


def pick_layout(a: np.ndarray):
    """Column count from the first row of caption strips; second-row plates by matching each slot's
    strip patch against the plate above it (a deep grid repeats the strip, a shallow plate does not)."""
    g = core.lum(a)
    href, fref = float(np.median(g[4:26, CX0:-6])), float(np.median(g[CY0 + 30:CY0 + 40, CX0:-6]))
    if abs(href - fref) < 6:
        raise core.Abstain("strip contrast")
    T = (g - fref) / (href - fref)
    groups = {}
    for n, deep, boxes in layouts(a.shape[1]):
        ncol = sum(1 for b in boxes if b[1] == CY0)
        groups.setdefault(ncol, []).append((n, deep, boxes))
    gs = sorted(((max(_row_score(T, b) for _, _, b in c), k) for k, c in groups.items()), reverse=True)
    if not groups:
        raise core.Abstain(f"screen width {a.shape[1]}")
    if gs[0][0] < 0.15 or (len(gs) > 1 and gs[1][0] > 0.7 * gs[0][0]):
        raise core.Abstain(f"layout cols {round(gs[0][0], 2)} vs {round(gs[1][0], 2)}")
    cands = groups[gs[0][1]]
    deep = [c for c in cands if c[1]]
    if not deep:
        return cands[0]
    top = [b for b in deep[0][2] if b[1] == CY0]
    y2 = CY0 + (CY1 - CY0 - GAP) // 2 + GAP
    present = []
    for x0, y0, x1, y1 in top:
        cols = np.r_[x0 - 2:x0 + 5, x0 + 72:x1 + 3]
        u, v = g[y0 - 2:y0 + 27][:, cols], g[y2 - 2:y2 + 27][:, cols]
        r = _ncc(u, v)
        if 0.3 <= r <= 0.6:
            raise core.Abstain(f"row2 slot ncc {round(r, 2)}")
        present.append(r > 0.6)
    for c in cands:
        if sum(present) == sum(1 for b in c[2] if b[1] != CY0) and all(present[:sum(present)]):
            return c
    raise core.Abstain(f"row2 pattern {present}")


def read_mode(a: np.ndarray, box, deep: bool):
    x0, y0, x1, y1 = box
    ix0, ix1, iy1 = x0 + 5, x1 - 5, y1 - 5
    ly = iy1 - (21 if deep else 24)
    lw = (ix1 - ix0 - 16) // 3
    fr = []
    for j, (m, rgb) in enumerate(MODES.items()):
        lx = ix0 + 4 + j * (lw + 4)
        sub = a[ly + 3:ly + 17, lx + 3:lx + lw - 2]
        fr.append(float((core.cdist(sub, rgb) < 70).mean()))
    order = np.argsort(fr)[::-1]
    if fr[order[0]] < 0.35 or fr[order[1]] > 0.15:
        raise core.Abstain(f"mode {[round(f, 2) for f in fr]}")
    return list(MODES)[order[0]]


def wells(box, deep: bool):
    """The three display wells of one faceplate, placed by the fixed faceplate geometry."""
    x0, y0, x1, y1 = box
    ix0, iy, ix1 = x0 + 5, y0 + 22, x1 - 5
    if deep:
        hs = [28, 26, 26]
        iy += 2
    else:
        hp = int(min(32, (x1 - x0 - 18) / 3.26))
        hs = [hp, min(hp, max(25, int(hp * 0.75)))] * 1
        hs.append(hs[1])
    for key, h, nd in zip(("pv", "sp", "out"), hs, (4, 4, 3)):
        ww, wh = int(nd * 0.74 * h + 0.3 * h), int(h * 1.36)
        wx, wy = (ix1 - 3 - ww, iy) if deep else (ix0 + (ix1 - ix0 - ww) // 2, iy + 17)
        yield key, dict(x0=wx, y0=wy, x1=wx + ww, y1=wy + wh, h=float(h), n=nd)
        iy = wy + wh + (6 if deep else 8)


UNITS = ("M3/H", "DEGC", "BAR", "%")


def read_unit(g, box):
    """The small unit label left of the PV well (deep faceplates): best of the four stamps, clear margin."""
    x0, y0, x1, _ = box
    reg = (x0 + 5, y0 + 24, x0 + 5 + 50, y0 + 24 + 40)
    sc = sorted(((core.find_text(g, u, [(10, False)], region=reg, min_score=0.0) or [(0.0,)])[0][0], u)
                for u in UNITS)
    if sc[-1][0] < 0.5 or sc[-1][0] - sc[-2][0] < 0.04:
        return None
    return sc[-1][1]


def parse(a: np.ndarray):
    g = core.lum(a)
    n, deep, boxes = pick_layout(a)
    loops = []
    for box in boxes:
        x0, y0, x1, y1 = box
        lp = {"x": x0, "y": y0}
        for key, v in wells(box, deep):
            role = ROLE.get(core.seg_colour(a, v))
            if role != key:
                raise core.Abstain(f"well-role {role} at {key}")
            lp[key] = read_digits(a, v)
        tb = (x0 + 5, y0 + 4, min(x1 - 5, x0 + 80), y0 + 21)
        bb = core.ink_bbox(g, tb, 0.45)
        if bb is None:
            raise core.Abstain("tag-ink")
        pat = min(["AA-999", "AA-999s"], key=lambda q: abs(bb[2] - bb[0] + 1 - (len(q) * core.pitch(12) - 1)))
        txt, s, _ = core.ocr_box(g, tb, [(12, False)], [pat])
        if s < 0.7:
            raise core.Abstain(f"tag-ocr {txt} {round(s, 2)}")
        lp["tag"] = txt
        lp["mode"] = read_mode(a, box, deep)
        if deep:
            lp["unit"] = read_unit(g, box)
        loops.append(lp)
    if len({l["tag"] for l in loops}) != len(loops):
        raise core.Abstain("dup-tag")
    return loops


def solve(loops, q: str):
    d = lambda l: l["pv"] - l["sp"]
    tagged = {l["tag"]: l for l in loops}
    mode = re.search(r"\b(CAS|AUT|MAN) mode", q)
    m = mode.group(1) if mode else None
    num = re.search(r"by more than (\d+)", q)
    thr = int(num.group(1)) if num else None
    tags = core.tags_in(q)
    un = re.match(r"Look only at the faceplates whose PV is shown in (\S+?)(?: or (\S+?))?(?: and that are NOT in "
                  r"(CAS|AUT|MAN) mode)?\. Add up PV minus SP", q)
    if un:
        if any(l.get("unit") is None for l in loops):
            raise core.Abstain("unit-unclear")
        want = {u for u in un.group(1, 2) if u}
        return sum(d(l) for l in loops if l["unit"] in want and l["mode"] != un.group(3))
    fl = re.match(r"Look only at the faceplates that are NOT in (CAS|AUT|MAN) mode and whose PV is shown in (\S+) or "
                  r"(\S+)\. For each \S+ faceplate take PV minus SP; for each \S+ faceplate take SP minus PV", q)
    if fl:
        if any(l.get("unit") is None for l in loops):
            raise core.Abstain("unit-unclear")
        sg = {fl.group(2): 1, fl.group(3): -1}
        return sum(sg[l["unit"]] * d(l) for l in loops if l["unit"] in sg and l["mode"] != fl.group(1))
    if "faceplate directly below" in q:
        up = tagged[tags[0]]
        below = [l for l in loops if abs(l["x"] - up["x"]) < 30 and l["y"] > up["y"] + 50]
        return d(min(below, key=lambda l: l["y"]))
    if q.startswith("What is the process value"):
        return tagged[tags[0]]["pv"]
    if q.startswith("What is PV minus SP for"):
        return d(tagged[tags[0]])
    if "One loop is in MAN mode" in q:
        man = [l for l in loops if l["mode"] == "MAN"]
        if len(man) != 1:
            raise core.Abstain("man-count")
        return man[0]["out"] if "OUT %" in q else d(man[0])
    if "Among the loops in" in q:
        return d(max([l for l in loops if l["mode"] == m], key=lambda l: l["out"]))
    if "highest output" in q:
        return max(loops, key=lambda l: l["out"])["pv"]
    if "largest of these values minus the smallest" in q:
        v = [d(l) for l in loops]
        return max(v) - min(v)
    if "What is their sum" in q:
        sel = loops
        if " NOT in " in q:
            sel = [l for l in loops if l["mode"] != m]
        elif m:
            sel = [l for l in loops if l["mode"] == m]
        return sum(d(l) for l in sel)
    if "furthest from its setpoint" in q or q.startswith("Rank the loops"):
        r = sorted(loops, key=lambda l: -abs(d(l)))
        i = 0 if "furthest" in q else (1 if "second" in q else 2)
        return r[i]["tag"]
    if q.startswith("How many loops") or q.startswith("Count the loops"):
        sel = loops
        if " NOT in " in q:
            sel = [l for l in loops if l["mode"] != m]
        elif m:
            sel = [l for l in loops if l["mode"] == m]
        if "below SP" in q:
            return sum(1 for l in sel if -d(l) > (thr or 0))
        if "above SP" in q:
            return sum(1 for l in sel if d(l) > (thr or 0))
    raise core.Abstain("unknown-template")


def bars(rgb: np.ndarray, lo: bool):
    """d13+: one record per red HI tick: fill top, tick centre (and the blue LO tick centre) in rows."""
    blues = core.tick_marks(rgb, 2) if lo else []
    out = []
    for t in core.tick_marks(rgb, 0):
        cx = (t["x0"] + t["x1"]) / 2
        hw = max(2, int(t["w"] * 0.18))
        top, _ = core.vbar_top(rgb, int(cx - hw), int(cx + hw), int(t["cy"]) - 70, int(t["cy"]) + 70)
        rec = {"top": top, "hi": t["cy"]}
        if lo:
            m = [b for b in blues if abs((b["x0"] + b["x1"]) / 2 - cx) < 5 and 0 < b["cy"] - t["cy"] < 70]
            if len(m) != 1:
                raise core.Abstain("lo-tick-pair")
            rec["lo"] = m[0]["cy"]
        for k in ("hi", "lo"):
            if k in rec and abs(rec["top"] - rec[k]) < 4:
                raise core.Abstain("margin<2px")
        out.append(rec)
    if len(out) not in (13, 14):
        raise core.Abstain(f"tick-count {len(out)}")
    return out


def check(rgb: np.ndarray, task: dict):
    q = task["question"]
    if "bargraph" in q:
        lo = "blue LO tick" in q
        bs = bars(rgb, lo)
        return sum(b["top"] < b["hi"] or (lo and b["top"] > b["lo"]) for b in bs), {"bars": len(bs)}
    loops = parse(rgb)
    try:
        return solve(loops, task["question"]), {"loops": len(loops)}
    except KeyError as e:                          # asked tag not among the plates we read
        raise core.Abstain(f"tag-not-read {e}")
