"""HMI instrument overview: needle dials, vertical bargraphs and 7-segment readouts, each tagged (PT-102A).

Templates: read one instrument (encoding-specific reading), count instruments above their HI limit
(each widget compared to its own red zone / HI label), headroom to HI (two readings + subtraction),
and highest reading among one transmitter type (cross-widget comparison across encodings).

Pixels: tags are OCR'd from each panel caption; needle angle from ink clusters in an annulus; the
dial's full-scale label is OCR'd; the red HI zone from red pixels on the rim / beside the bar; bar
fill height from the fill colour's top edge; 7-segment values from segment sampling. ``render``
only says where each widget sits.
"""
from __future__ import annotations

import math

import numpy as np

from ..core import QA, Instance, Reject, options, pick
from . import _hmi as K
from .gauge import _pt, _ring

KINDS = ["dial", "bar", "7seg"]
MAXES = [50, 100, 150, 200, 250]
# widgets per screen; d6..d8 add reasoning load (more widgets, readings close to their HI limit, two-step
# lookups) while the display degradation stays capped at the d5 level
LEVELS = {1: (2, 3), 2: (3, 4), 3: (4, 5), 4: (5, 6), 5: (6, 6), 6: (7, 7), 7: (8, 8), 8: (10, 10)}
# d11..d14 (hard): 12-20 instruments on a larger screen, each cell the d8 size, almost all near their limit
LEVELS.update({11: (12, 12), 12: (15, 15), 13: (18, 18), 14: (20, 20)})
BIG_COLS = {12: 6, 15: 5, 18: 6, 20: 5}
CELL_W, CELL_H = 151, 207
CAP = 13
FACE = {"dark": (24, 29, 35), "light": (238, 240, 242)}
NEEDLE = {"dark": (238, 242, 246), "light": (18, 22, 26)}
SEG = ["green", "amber", "cyan"]


def _tol(kind, mx):
    # an analogue scale reads to half a minor tick (minor tick = mx/10); a 7-segment readout is exact
    return 0 if kind == "7seg" else mx // 20


def _ang(v, mx):
    return -135 + 270 * v / mx


def _draw_dial(d, th, theme, inner, v, mx, hi, rng):
    x0, y0, x1, y1 = inner
    R = int(min(x1 - x0, y1 - y0) / 2 - 6)
    cx, cy = (x0 + x1) // 2, (y0 + y1) // 2 + 2
    d.ellipse([cx - R - 3, cy - R - 3, cx + R + 3, cy + R + 3], fill=th["lo"])
    d.ellipse([cx - R, cy - R, cx + R, cy + R], fill=FACE[theme])
    rz = 0.97 * R  # red HI zone on the rim, from the HI limit to full scale
    d.arc([cx - rz, cy - rz, cx + rz, cy + rz], _ang(hi, mx) - 90, 135 - 90, fill=K.ALARM, width=max(4, int(0.08 * R)))
    ink = NEEDLE[theme]
    for k in range(11):
        a = _ang(k * mx / 10, mx)
        d.line([_pt(cx, cy, a, (0.74 if k % 2 == 0 else 0.8) * R), _pt(cx, cy, a, 0.88 * R)], fill=ink,
               width=2 if k % 2 == 0 else 1)
    size = 11 if R > 60 else 10
    max_xy = None
    for k in range(6):
        val = k * mx // 5
        lx, ly = _pt(cx, cy, _ang(val, mx), 0.6 * R)
        s = str(val).rjust(3) if k == 5 else str(val)
        tx, ty = int(lx - K.mono_w(s, size) / 2), int(ly - K.line_h(size) / 2)
        K.draw_mono(d, (tx, ty), s, size, ink)
        if k == 5:
            max_xy = (tx, ty)
    a = _ang(v, mx)
    d.line([_pt(cx, cy, a, -0.12 * R), _pt(cx, cy, a, 0.46 * R)], fill=ink, width=3)
    d.ellipse([cx - 0.08 * R, cy - 0.08 * R, cx + 0.08 * R, cy + 0.08 * R], fill=ink)
    return {"cx": cx, "cy": cy, "R": R, "max_xy": max_xy, "size": size}


def _draw_bar(d, th, theme, inner, v, mx, hi, rng):
    x0, y0, x1, y1 = inner
    bw, size = 30, 11
    bx0 = (x0 + x1) // 2 - bw // 2 + 14
    by0, by1 = y0 + 12, y1 - 12
    K.bevel(d, (bx0 - 3, by0 - 3, bx0 + bw + 3, by1 + 3), th, sunken=True)
    d.rectangle([bx0 - 1, by0 - 1, bx0 + bw + 1, by1 + 1], fill=th["well"])
    top = by1 - round((by1 - by0) * v / mx)
    d.rectangle([bx0, top, bx0 + bw, by1], fill=K.CYAN)
    hy = by1 - round((by1 - by0) * hi / mx)
    d.rectangle([bx0 + bw + 6, by0, bx0 + bw + 11, hy], fill=K.ALARM)
    ink = th["text"]
    max_xy = None
    for k in range(11):
        yy = by1 - round((by1 - by0) * k / 10)
        d.line([(bx0 - (15 if k % 2 == 0 else 11), yy), (bx0 - 6, yy)], fill=ink, width=1)
        if k % 5 == 0:
            xy = (bx0 - 20 - K.mono_w("000", size), yy - K.line_h(size) // 2)
            K.draw_mono(d, xy, str(k * mx // 10).rjust(3), size, ink)
            if k == 10:
                max_xy = xy
    return {"bx0": bx0, "bw": bw, "by0": by0, "by1": by1, "max_xy": max_xy, "size": size}


def _seg_poly(p, q, t):
    """One segment as a bar with small bevelled joints (narrow gaps keep the digit shape continuous)."""
    (xa, ya), (xb, yb) = p, q
    g, e = t * 0.18, t / 2
    if abs(ya - yb) < 1e-6:
        xa, xb = xa + g, xb - g
        return [(xa, ya), (xa + e, ya - e), (xb - e, ya - e), (xb, ya), (xb - e, ya + e), (xa + e, ya + e)]
    ya, yb = ya + g, yb - g
    return [(xa, ya), (xa + e, ya + e), (xa + e, yb - e), (xa, yb), (xa - e, yb - e), (xa - e, ya + e)]


def _draw_digits(d, org, text, h, colour):
    """7-segment digits with only the lit segments drawn: no dim 'ghost 8' behind each digit, so a reader
    sees the digit itself (ghost segments made 1/7/4 look like 8 in the model probes). Same geometry as
    K.draw_7seg, so K.read_7seg samples the same segment centres."""
    on = K.SEG_COLOURS[colour]
    t = 0.13 * h
    for i, ch in enumerate(text):
        for name, (p, q) in K.seg_geom(org[0] + i * K.digit_w(h), org[1], h).items():
            if name in K.SEGS[ch]:
                d.polygon(_seg_poly(p, q, t), fill=on)


def _draw_seg(d, th, theme, inner, v, mx, hi, rng):
    x0, y0, x1, y1 = inner
    n = len(str(mx))
    h = int(min(64, (y1 - y0) * 0.42, (x1 - x0 - 24) / (n * 0.74 + 0.3)))
    ww = int(n * K.digit_w(h) + 0.3 * h)
    org, win = K.seg_window(d, ((x0 + x1) // 2 - ww // 2, y0 + int((y1 - y0) * 0.16)), th, n, h)
    _draw_digits(d, org, str(v).rjust(n), h, SEG[int(rng.integers(len(SEG)))])
    size = 16
    hx, hy = (x0 + x1) // 2 - K.mono_w("HI 000", size) // 2, win[3] + 12
    K.draw_mono(d, (hx, hy), f"HI {hi:>3}", size, K.ALARM if theme == "light" else (255, 96, 80), bold=True)
    return {"org": org, "n": n, "h": h, "hi_xy": (hx, hy), "size": size}


DRAW = {"dial": _draw_dial, "bar": _draw_bar, "7seg": _draw_seg}


def generate(rng, d):
    theme = pick(rng, ["dark", "light"])
    th = K.THEMES[theme]
    n = int(rng.integers(LEVELS[d][0], LEVELS[d][1] + 1))
    deep = d >= 6
    pa, pb = pick(rng, ["PT", "TT", "FT", "LT", "PI", "TI"], 2)
    maxes = {pa: pick(rng, MAXES), pb: pick(rng, MAXES)}
    kinds = KINDS if d >= 2 else ["dial", "7seg"]
    used: set = set()
    widgets = []
    for i in range(n):
        p = pa if (i < (3 if deep else 2) or rng.random() < 0.5) else pb
        mx = maxes[p]
        hi = mx * int(rng.integers(6, 10)) // 10
        v = hi
        if deep and rng.random() < (0.95 if d >= 11 else 0.8):  # close to the limit, but still a clear half-tick or more away from it
            off = float(rng.uniform(0.06, 0.17)) * mx
            v = int(round(min(0.97 * mx, hi + off) if rng.random() < 0.45 else hi - off))
            if v - hi < mx / 20 and v > hi - mx / 20:
                v = int(hi - off)
        while abs(v - hi) < mx / 20:  # keep every reading clearly on one side of its HI limit
            v = int(rng.integers(int(0.04 * mx), int(0.93 * mx) + 1))
        widgets.append({"tag": K.tag(rng, p, used), "kind": pick(rng, kinds), "max": mx, "hi": hi, "value": v,
                        "unit": K.PREFIX_UNITS[p]})
    widgets = [widgets[int(i)] for i in rng.permutation(n)]
    if d >= 11:
        cols = BIG_COLS[n]
        size = dict(w=12 + cols * CELL_W, h=66 + -(-n // cols) * CELL_H)
    else:
        cols, size = min(n, 3) if n <= 6 else (4 if n <= 8 else 5), {}
    img, dr, (cx0, cy0, cx1, cy1) = K.chassis(rng, theme, K.plant_name(rng), "INSTRUMENTS", **size)
    rows = -(-n // cols)
    cw, ch = (cx1 - cx0) // cols, (cy1 - cy0) // rows
    render = []
    for i, w in enumerate(widgets):
        r, c = divmod(i, cols)
        box = (cx0 + c * cw + 3, cy0 + r * ch + 3, cx0 + (c + 1) * cw - 3, cy0 + (r + 1) * ch - 3)
        inner = K.panel(dr, box, th, w["tag"], cap_size=CAP)
        K.draw_mono(dr, (box[2] - 9 - K.mono_w(w["unit"], 11), box[1] + 6), w["unit"], 11, th["header_text"])
        geo = DRAW[w["kind"]](dr, th, theme, inner, w["value"], w["max"], w["hi"], rng)
        render.append({"kind": w["kind"], "cap_xy": (box[0] + 7, box[1] + 5), **geo})
    img, deg = K.degrade(img, rng, d)
    scene = {"theme": theme, "widgets": widgets, "render": render, "degradation": deg}
    if deep:
        return Instance(image=img, scene=scene, qas=_deep_qas(rng, d, widgets, pa, pb, maxes, n, deg))

    qas = []
    t = pick(rng, widgets)
    qas.append(QA("read_value", f"What does {t['tag']} read, in {t['unit']}?", "int", t["value"],
                  tolerance=_tol(t["kind"], t["max"]),
                  params={"q": "value", "tag": t["tag"], "axes": K.axes(t["kind"], 1, n, False, False, deg)}))
    qas.append(QA("alarm_count", "How many instruments on this screen are above their HI alarm limit "
                  "(the red zone of a dial or bar, or the HI value under a digital readout)?", "int",
                  sum(w["value"] > w["hi"] for w in widgets),
                  params={"q": "count", "axes": K.axes("mixed", n, n, True, False, deg)}))
    u = pick(rng, widgets)
    qas.append(QA("headroom", f"How far is {u['tag']} below its HI alarm limit, in {u['unit']}? "
                  "(HI limit minus reading; negative if it is above)", "int", u["hi"] - u["value"],
                  tolerance=_tol(u["kind"], u["max"]),
                  params={"q": "headroom", "tag": u["tag"], "axes": K.axes(u["kind"], 2, n, False, False, deg)}))
    same = sorted((w for w in widgets if w["tag"].startswith(pa + "-")), key=lambda w: -w["value"])
    if len(same) >= 2 and same[0]["value"] - same[1]["value"] >= maxes[pa] / 10:
        best = same[0]["tag"]
        qas.append(QA("highest_of_type", f"Which {pa} transmitter shows the highest reading?", "choice", best,
                      choices=options(rng, best, [w["tag"] for w in same]),
                      params={"q": "highest", "prefix": pa, "axes": K.axes("mixed", 2, n, True, False, deg)}))
    return Instance(image=img, scene=scene, qas=qas)


def _deep_qas(rng, d, widgets, pa, pb, maxes, n, deg):
    """d6..d8: counting near-limit readings, per-type counts and two-step lookups across the screen."""
    qas = [QA("alarm_count", "How many instruments on this screen are above their HI alarm limit "
              "(the red zone of a dial or bar, or the HI value under a digital readout)?", "int",
              sum(w["value"] > w["hi"] for w in widgets),
              params={"q": "count", "axes": K.axes("mixed", n, n, True, False, deg)})]
    if d <= 7:
        u = pick(rng, widgets)
        qas.append(QA("headroom", f"How far is {u['tag']} below its HI alarm limit, in {u['unit']}? "
                      "(HI limit minus reading; negative if it is above)", "int", u["hi"] - u["value"],
                      tolerance=_tol(u["kind"], u["max"]),
                      params={"q": "headroom", "tag": u["tag"], "axes": K.axes(u["kind"], 2, n, False, False, deg)}))
    else:
        p = pb if sum(w["tag"].startswith(pb + "-") for w in widgets) >= 3 else pa
        qas.append(QA("type_alarm_count", f"How many {p} instruments on this screen are above their HI alarm "
                      "limit?", "int", sum(w["value"] > w["hi"] for w in widgets if w["tag"].startswith(p + "-")),
                      params={"q": "type_count", "prefix": p, "axes": K.axes("mixed", n, n, True, False, deg)}))
    same = sorted((w for w in widgets if w["tag"].startswith(pa + "-")), key=lambda w: -w["value"])
    unit = same[0]["unit"]
    if same[0]["value"] - same[1]["value"] >= maxes[pa] / 10:
        best = same[0]
        if d == 6:
            qas.append(QA("highest_of_type", f"Which {pa} transmitter shows the highest reading?", "choice",
                          best["tag"], choices=options(rng, best["tag"], [w["tag"] for w in same]),
                          params={"q": "highest", "prefix": pa, "axes": K.axes("mixed", 2, n, True, False, deg)}))
        qas.append(QA("hi_of_highest", f"Find the {pa} transmitter with the highest reading. What is its HI alarm "
                      f"limit, in {unit}?", "int", best["hi"],
                      params={"q": "hi_of_highest", "prefix": pa, "axes": K.axes("mixed", 3, n, True, False, deg)}))
    if d >= 7:
        room = sorted(same, key=lambda w: w["hi"] - w["value"])
        if (room[1]["hi"] - room[1]["value"]) - (room[0]["hi"] - room[0]["value"]) >= maxes[pa] / 10:
            t = room[0]["tag"]
            qas.append(QA("least_headroom", f"Which {pa} transmitter has the least headroom to its HI alarm limit "
                          "(HI limit minus reading; negative when it is already above)?", "choice", t,
                          choices=options(rng, t, [w["tag"] for w in same]),
                          params={"q": "least_headroom", "prefix": pa,
                                  "axes": K.axes("mixed", 3, n, True, False, deg)}))
    return qas


def _red(arr):
    a = arr[..., :3].astype(np.int32)
    return (a[..., 0] > 140) & (a[..., 0] - np.maximum(a[..., 1], a[..., 2]) > 90)


def _cyan(arr):
    a = arr[..., :3].astype(np.int32)
    return (a[..., 1] - a[..., 0] > 80) & (a[..., 2] - a[..., 0] > 80)


def _disc(m, cx, cy, R):
    out = np.zeros(m.shape, bool)
    out[cy - R:cy + R + 1, cx - R:cx + R + 1] = m[cy - R:cy + R + 1, cx - R:cx + R + 1]
    return out


def _angle_to_value(a, mx):
    return ((a + 180) % 360 - 180 + 135) / 270 * mx


def measure(arr, scene, mask):
    theme = scene["theme"]
    L = K.lum(arr)
    ink = L > 150 if theme == "dark" else L < 90
    red, cyan = _red(arr), _cyan(arr)
    facts = {}
    for g in scene["render"]:
        tag = K.read_tag(arr, g["cap_xy"], CAP, True)
        if tag is None or tag in facts:
            return None
        if g["kind"] == "7seg":
            s = K.read_7seg(arr, g["org"], g["n"], g["h"])
            hs = K.read_mono(arr, g["hi_xy"], 6, g["size"], theme == "dark", bold=True, pattern="AA 999")
            if s is None or not s.strip().isdigit() or not hs or not hs.startswith("HI "):
                return None
            facts[tag] = {"value": float(int(s)), "hi": float(int(hs[3:]))}
            continue
        s = K.read_mono(arr, g["max_xy"], 3, g["size"], theme == "dark", pattern="999")
        if not s or not s.isdigit():
            return None
        mx = int(s)
        if g["kind"] == "dial":
            cx, cy, R = g["cx"], g["cy"], g["R"]
            cl = [c for c in _ring(_disc(ink, cx, cy, R), cx, cy, 0.16 * R, 0.4 * R) if c[1] > 6]
            rc = [c for c in _ring(_disc(red, cx, cy, R), cx, cy, 0.86 * R, R) if c[1] > 20]
            if len(cl) != 1 or len(rc) != 1:
                return None
            value = _angle_to_value(cl[0][0], mx)
            # the red arc runs from the HI limit to full scale (+135 deg): its centre is halfway
            hi = _angle_to_value(2 * ((rc[0][0] + 180) % 360 - 180) - 135, mx)
        else:
            by0, by1, bx0, bw = g["by0"], g["by1"], g["bx0"], g["bw"]
            rows = np.nonzero(cyan[by0 - 2:by1 + 3, bx0 + 4:bx0 + bw - 3].mean(1) > 0.5)[0]
            rr = np.nonzero(red[by0 - 2:by1 + 3, bx0 + bw + 7:bx0 + bw + 11].mean(1) > 0.5)[0]
            if len(rows) == 0 or len(rr) == 0:
                return None
            value = (by1 - (rows.min() + by0 - 2)) / (by1 - by0) * mx
            hi = (by1 - (rr.max() + by0 - 2)) / (by1 - by0) * mx
        facts[tag] = {"value": value, "hi": round(hi / (mx / 10)) * (mx / 10)}  # HI sits on a minor tick
    return facts


def answer(facts, params):
    q = params["q"]
    if q == "count":
        return sum(f["value"] > f["hi"] for f in facts.values())
    if q == "type_count":
        return sum(f["value"] > f["hi"] for k, f in facts.items() if k.startswith(params["prefix"] + "-"))
    if q in ("highest", "hi_of_highest", "least_headroom"):
        same = {k: f for k, f in facts.items() if k.startswith(params["prefix"] + "-")}
        if len(same) < 2:
            return None
        if q == "least_headroom":
            return min(same, key=lambda k: same[k]["hi"] - same[k]["value"])
        best = max(same, key=lambda k: same[k]["value"])
        return best if q == "highest" else same[best]["hi"]
    f = facts.get(params["tag"])
    if f is None:
        return None
    return f["value"] if q == "value" else f["hi"] - f["value"]
