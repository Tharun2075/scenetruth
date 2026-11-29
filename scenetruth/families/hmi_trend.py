"""HMI trend display: 2-4 coloured pens of one transmitter group over a 30/60-minute window, with a
dashed red HI alarm line, a value scale and HH:MM time gridlines; the legend maps pen colour to tag.

Templates: read a pen at a given time (scale + time-axis lookup, interpolating between gridlines at
higher difficulty), time of a pen's maximum (search along time), number of excursions above the HI
line (event counting over time), and which pen was highest at a time (cross-pen comparison).

Pixels: tags are OCR'd from the legend and matched to pens by the swatch colour; the scale top and
the first two time labels are OCR'd; each pen's value at every minute is re-fitted from its colour
mask (segment extrapolation from both sides of the minute column); HI from the red dashed row.
``render`` only says where the plot, labels and legend sit.
"""
from __future__ import annotations

import numpy as np

from ..core import QA, Instance, Reject, options, pick
from . import _hmi as K

PENS = {"yellow": (240, 220, 40), "cyan": (60, 210, 240), "magenta": (226, 92, 232), "green": (110, 232, 84)}
# d6..d8 palette: two more pens, told apart by nearest-colour masks (the d1..5 palette and masks are unchanged)
PENS_DEEP = {**PENS, "white": (236, 236, 236), "blue": (84, 120, 255)}
# pens per trend; d6..d8 add reasoning load (more pens, first-crossing / end-state / two-step questions) while
# the display degradation stays capped at the d5 level
LEVELS = {1: 2, 2: 2, 3: 3, 4: 3, 5: 4, 6: 5, 7: 6, 8: 6}
YMAXES = [100, 150, 200, 250]
WELL, GRID, MINOR = (12, 15, 19), (52, 60, 70), (32, 38, 45)
HI_RED = (236, 44, 44)
LAB = 11
X0, X1, Y0, Y1 = 62, 744, 72, 366


def _hhmm(m):
    m %= 1440
    return f"{m // 60:02d}:{m % 60:02d}"


def _series(rng, n, ymax, hi, margin):
    v = np.empty(n)
    v[0] = rng.uniform(0.2, 0.75) * ymax
    vel = 0.0
    for i in range(1, n):
        vel = 0.7 * vel + rng.normal(0, 0.035 * ymax)
        v[i] = np.clip(v[i - 1] + vel + 0.03 * (0.5 * ymax - v[i - 1]), 0.05 * ymax, 0.95 * ymax)
    v = np.rint(v)
    near = np.abs(v - hi) < margin  # no sample sits on the HI line: every crossing is unambiguous
    v[near] = np.where(v[near] >= hi, hi + margin, hi - margin)
    return v.astype(int)


def generate(rng, d):
    theme = pick(rng, ["dark", "light"])
    th = K.THEMES[theme]
    prefix = pick(rng, ["TT", "PT", "FT", "LT", "TI", "PI"])
    unit = K.PREFIX_UNITS[prefix]
    ymax = pick(rng, YMAXES)
    step = 5 if d <= 2 else pick(rng, [5, 10])
    n_min = 6 * step + 1
    t0 = int(rng.integers(0, 23 * 60 // step)) * step
    hi = int(ymax * int(rng.integers(11, 17)) / 20)
    margin = max(3, ymax // 25)
    deep = d >= 6
    pal = PENS_DEEP if deep else PENS
    names = pick(rng, list(pal), LEVELS[d])
    used: set = set()
    pens = [{"tag": K.tag(rng, prefix, used), "colour": c, "values": _series(rng, n_min, ymax, hi, margin).tolist()}
            for c in names]
    pk = int(rng.integers(len(pens)))  # one pen gets a clear spike, so its peak time is unambiguous on screen
    v = pens[pk]["values"]
    i = int(rng.integers(2, n_min - 2))
    top = min(int(0.97 * ymax), max(v) + ymax // 10)
    if top - max(v[:max(0, i - 1)] + v[i + 2:]) >= ymax / 15 and abs(top - hi) >= margin:
        v[i] = top
        for j in (i - 1, i + 1):  # shoulders make it a process surge, not a one-sample glitch
            sh = top - ymax // 7
            if sh > v[j] and abs(sh - hi) >= margin:
                v[j] = sh

    img, dr, (cx0, cy0, cx1, cy1) = K.chassis(rng, theme, K.plant_name(rng), "TRENDS")
    K.panel(dr, (cx0, cy0, cx1, cy1), th, f"TREND GROUP {prefix}  {unit}", cap_size=12)
    dr.rectangle([X0, Y0, X1, Y1], fill=WELL)
    K.bevel(dr, (X0 - 2, Y0 - 2, X1 + 2, Y1 + 2), th, sunken=True)
    px_min = (X1 - X0) / (n_min - 1)
    if d >= 3:
        for k in range(1, 10):
            y = round(Y1 - k * (Y1 - Y0) / 10)
            for x in range(X0 + 1, X1, 4):
                dr.point((x, y), fill=MINOR)
    labs = []
    for k in range(6):
        y = round(Y1 - k * (Y1 - Y0) / 5)
        if 0 < k:
            dr.line([(X0 + 1, y), (X1 - 1, y)], fill=GRID)
        txt = str(ymax * k // 5).rjust(3)
        xy = (X0 - 7 - K.mono_w(txt, LAB), y - K.line_h(LAB) // 2)
        K.draw_mono(dr, xy, txt, LAB, th["text"])
        labs.append(xy)
    tlabs = []
    for k in range(7):
        x = round(X0 + k * step * px_min)
        if 0 < k < 6:
            dr.line([(x, Y0 + 1), (x, Y1 - 1)], fill=GRID)
        xy = (x - K.mono_w("00:00", LAB) // 2, Y1 + 6)
        K.draw_mono(dr, xy, _hhmm(t0 + k * step), LAB, th["text"])
        tlabs.append(xy)
    yh = round(Y1 - hi / ymax * (Y1 - Y0))
    for x in range(X0 + 1, X1 - 1, 12):
        dr.line([(x, yh), (min(x + 7, X1 - 1), yh)], fill=HI_RED, width=2)
    K.draw_mono(dr, (X1 - 6 - K.mono_w(f"HI {hi}", LAB), yh - K.line_h(LAB) - 2), f"HI {hi}", LAB, HI_RED, bold=True)
    for p in pens:
        pts = [(X0 + i * px_min, Y1 - v / ymax * (Y1 - Y0)) for i, v in enumerate(p["values"])]
        dr.line([(round(x), round(y)) for x, y in pts], fill=pal[p["colour"]], width=3, joint="curve")
    legend = []
    lx, ly = X0, Y1 + 28
    for p in pens:
        dr.rectangle([lx, ly + 3, lx + 16, ly + 11], fill=pal[p["colour"]])
        dr.rectangle([lx, ly + 3, lx + 16, ly + 11], outline=th["lo"])
        K.draw_mono(dr, (lx + 24, ly), p["tag"], 13, th["text"])
        legend.append({"sw": (lx + 8, ly + 7), "tag_xy": (lx + 24, ly)})
        lx += 24 + K.mono_w("PT-000A", 13) + (20 if deep else 36)
    img, deg = K.degrade(img, rng, d)
    scene = {"theme": theme, "ymax": ymax, "hi": hi, "t0": t0, "step": step, "unit": unit, "pens": pens,
             "degradation": deg,
             "render": {"plot": (X0, Y0, X1, Y1), "ylab_top": labs[5], "tlab": tlabs[:2], "legend": legend}}
    if deep:
        scene["render"]["palette"] = "deep"

    def sep(i, j_list, gap):
        return all(abs(pens[a]["values"][i] - pens[b]["values"][i]) >= gap
                   for a in j_list for b in range(len(pens)) if b != a)

    if deep:
        qas = _deep_qas(rng, d, pens, sep, t0, step, n_min, hi, ymax, unit, pk, deg)
        if len(qas) < 2:
            raise Reject("too few unambiguous deep trend questions")
        return Instance(image=img, scene=scene, qas=qas)
    qas = []
    np_ = len(pens)
    tol = ymax // 20
    for _ in range(12):  # a reading time where the asked pen is clear of the others (no overdraw)
        i = int(rng.integers(0, 7)) * step if d <= 2 else int(rng.integers(1, n_min - 1))
        a = int(rng.integers(np_))
        if all(sep(j, [a], ymax / 12) for j in range(max(0, i - 1), min(n_min, i + 2))):
            p = pens[a]
            qas.append(QA("value_at", f"On this trend, what did {p['tag']} read at {_hhmm(t0 + i)}, in {unit}?",
                          "int", p["values"][i], tolerance=tol,
                          params={"q": "value", "tag": p["tag"], "time": _hhmm(t0 + i),
                                  "axes": K.axes("trend", 2, np_, False, True, deg)}))
            break
    a = pk
    v = np.array(pens[a]["values"])
    i = int(np.argmax(v))
    rest = np.delete(v, range(max(0, i - 1), min(n_min, i + 2)))
    if v[i] - rest.max() >= ymax / 15 and sep(i, [a], ymax / 12):
        qas.append(QA("peak_time", f"At what time (HH:MM) did {pens[a]['tag']} reach its highest value in this "
                      "window?", "str", _hhmm(t0 + i), tolerance=1 if step == 5 else 2, norm="time",
                      params={"q": "peak", "tag": pens[a]["tag"], "axes": K.axes("trend", 2, np_, False, True, deg)}))
    a = int(rng.integers(np_))
    if pens[a]["values"][0] < hi:
        qas.append(QA("hi_excursions", f"How many separate times did {pens[a]['tag']} rise above the dashed HI "
                      "alarm line in this window?", "int", _excursions(pens[a]["values"], hi),
                      params={"q": "excursions", "tag": pens[a]["tag"],
                              "axes": K.axes("trend", 2, np_, False, True, deg)}))
    i = int(rng.integers(0, 7)) * step
    col = sorted(((p["values"][i], p["tag"]) for p in pens), reverse=True)
    if col[0][0] - col[1][0] >= ymax / 10:
        best = col[0][1]
        qas.append(QA("highest_at", f"Which pen was highest at {_hhmm(t0 + i)}?", "choice", best,
                      choices=options(rng, best, [p["tag"] for p in pens]),
                      params={"q": "highest", "time": _hhmm(t0 + i),
                              "axes": K.axes("trend", np_, np_, True, True, deg)}))
    if not qas:
        raise Reject("no unambiguous trend question")
    return Instance(image=img, scene=scene, qas=qas)


def _deep_qas(rng, d, pens, sep, t0, step, n_min, hi, ymax, unit, pk, deg):
    """d6..d8 templates; every one needs several pens or a search along time."""
    qas, np_, tol = [], len(pens), ymax // 20
    ax = lambda depth, cross: K.axes("trend", depth, np_, cross, True, deg)  # noqa: E731
    if d == 6:
        for _ in range(12):
            i, a = int(rng.integers(1, n_min - 1)), int(rng.integers(np_))
            if all(sep(j, [a], ymax / 12) for j in range(i - 1, i + 2)):
                p = pens[a]
                qas.append(QA("value_at", f"On this trend, what did {p['tag']} read at {_hhmm(t0 + i)}, in {unit}?",
                              "int", p["values"][i], tolerance=tol,
                              params={"q": "value", "tag": p["tag"], "time": _hhmm(t0 + i), "axes": ax(2, False)}))
                break
    v = np.array(pens[pk]["values"])
    ipk = int(np.argmax(v))
    rest = np.delete(v, range(max(0, ipk - 1), min(n_min, ipk + 2)))
    spike = v[ipk] - rest.max() >= ymax / 15 and sep(ipk, [pk], ymax / 12)
    if spike and d <= 7:
        qas.append(QA("peak_time", f"At what time (HH:MM) did {pens[pk]['tag']} reach its highest value in this "
                      "window?", "str", _hhmm(t0 + ipk), tolerance=1 if step == 5 else 2, norm="time",
                      params={"q": "peak", "tag": pens[pk]["tag"], "axes": ax(2, False)}))
    if spike and d == 8:
        col = sorted((p["values"][ipk], p["tag"]) for p in pens)
        if col[1][0] - col[0][0] >= ymax / 10:
            low = col[0][1]
            qas.append(QA("lowest_at_peak", f"At the moment {pens[pk]['tag']} reached its highest value in this "
                          "window, which pen was lowest?", "choice", low,
                          choices=options(rng, low, [p["tag"] for p in pens]),
                          params={"q": "lowest_at_peak", "tag": pens[pk]["tag"], "axes": ax(np_ + 1, True)}))
    crossers = [k for k, p in enumerate(pens) if p["values"][0] < hi and max(p["values"]) > hi]
    if crossers:
        p = pens[pick(rng, crossers)]
        i = next(j for j, x in enumerate(p["values"]) if x > hi)
        qas.append(QA("first_cross", f"At what time (HH:MM) did {p['tag']} first rise above the dashed HI alarm "
                      "line?", "str", _hhmm(t0 + i), tolerance=1 if step == 5 else 2, norm="time",
                      params={"q": "first_cross", "tag": p["tag"], "axes": ax(2, False)}))
    if d >= 7:
        a = int(rng.integers(np_))
        if pens[a]["values"][0] < hi:
            qas.append(QA("hi_excursions", f"How many separate times did {pens[a]['tag']} rise above the dashed HI "
                          "alarm line in this window?", "int", _excursions(pens[a]["values"], hi),
                          params={"q": "excursions", "tag": pens[a]["tag"], "axes": ax(2, False)}))
        end = n_min - 1
        qas.append(QA("above_at_end", f"How many pens are above the dashed HI alarm line at the end of the window "
                      f"({_hhmm(t0 + end)})?", "int", sum(p["values"][end] > hi for p in pens),
                      params={"q": "above_end", "axes": ax(np_, True)}))
    for _ in range(12):  # any minute, not only a gridline: the time axis must be interpolated
        i = int(rng.integers(1, n_min - 1))
        col = sorted(((p["values"][i], p["tag"]) for p in pens), reverse=True)
        if col[0][0] - col[1][0] >= ymax / 10:
            best = col[0][1]
            qas.append(QA("highest_at", f"Which pen was highest at {_hhmm(t0 + i)}?", "choice", best,
                          choices=options(rng, best, [p["tag"] for p in pens]),
                          params={"q": "highest", "time": _hhmm(t0 + i), "axes": ax(np_, True)}))
            break
    return qas


def _excursions(vals, hi):
    return int(sum(1 for a, b in zip(vals, vals[1:]) if a < hi < b))


def _centre_rows(m, x):
    ys = np.nonzero(m[:, x])[0]
    if len(ys) == 0 or (len(ys) > 1 and np.diff(ys).max() > 4):
        return None  # empty, or two separate runs (vertex / crossing): no single line centre in this column
    return float(ys.mean())


def measure(arr, scene, mask):
    r = scene["render"]
    x0, y0, x1, y1 = r["plot"]
    bright = scene["theme"] == "dark"
    s = K.read_mono(arr, r["ylab_top"], 3, LAB, bright, pattern="999")
    ta = K.read_mono(arr, r["tlab"][0], 5, LAB, bright, pattern="99:99")
    tb = K.read_mono(arr, r["tlab"][1], 5, LAB, bright, pattern="99:99")
    if not s or not s.isdigit() or not ta or not tb or len(ta) != 5 or len(tb) != 5:
        return None
    ymax = int(s)
    t0 = int(ta[:2]) * 60 + int(ta[3:])
    step = (int(tb[:2]) * 60 + int(tb[3:]) - t0) % 1440
    if step not in (5, 10):
        return None
    n_min = 6 * step + 1
    px_min = (x1 - x0) / (n_min - 1)
    to_v = lambda y: (y1 - y) / (y1 - y0) * ymax  # noqa: E731
    sub = arr[y0 + 1:y1, x0 + 1:x1]
    red = K.near(sub, HI_RED, 60)
    rows = red.sum(1)
    if rows.max() < 0.3 * (x1 - x0):
        return None
    yh = float(np.average(np.nonzero(rows >= 0.5 * rows.max())[0])) + y0 + 1 - 0.5
    hi = round(to_v(yh) / (ymax / 20)) * (ymax / 20)
    pens = {}
    deep = r.get("palette") == "deep"
    pal = PENS_DEEP if deep else PENS
    if deep:  # nearest-colour labels, so two pens (or a pen and the HI line / grid) never share pixels
        refs = list(pal.values()) + [HI_RED, WELL, GRID, MINOR]
        sq = np.stack([((sub.astype(np.int32) - np.array(c, np.int32)) ** 2).sum(-1) for c in refs])
        lab, near_ok = sq.argmin(0), sq.min(0) <= 95 * 95
    for lg in r["legend"]:
        c = K.classify(K.patch(arr, *lg["sw"], r=2), pal, 90)
        tag = K.read_tag(arr, lg["tag_xy"], 13, bright)
        if c is None or tag is None or tag in pens:
            return None
        m = np.zeros(arr.shape[:2], bool)
        m[y0 + 1:y1, x0 + 1:x1] = (lab == list(pal).index(c)) & near_ok if deep else K.near(sub, PENS[c], 95)
        vals = []
        for i in range(n_min):
            xm = x0 + i * px_min
            ests = []
            for sgn in (-1, 1):  # extend the segment on each side of the minute column back to it
                if not (0 <= i + sgn < n_min):
                    continue
                d1, d2 = 0.25 * px_min, 0.55 * px_min
                ya = _centre_rows(m, int(round(xm + sgn * d1)))
                yb = _centre_rows(m, int(round(xm + sgn * d2)))
                if ya is not None and yb is not None:
                    xa, xb = round(xm + sgn * d1), round(xm + sgn * d2)
                    ests.append(ya + (yb - ya) * (xm - xa) / (xb - xa) if xb != xa else ya)
            if not ests:
                vals.append(None)
                continue
            vals.append(to_v(float(np.mean(ests)) + 0.5))
        for i in range(1, n_min - 1):  # a minute hidden under a crossing pen: bridge it from both neighbours
            if vals[i] is None and vals[i - 1] is not None and vals[i + 1] is not None:
                vals[i] = (vals[i - 1] + vals[i + 1]) / 2
        pens[tag] = vals
    return {"ymax": ymax, "t0": t0, "step": step, "hi": hi, "pens": pens}


def _idx(facts, hhmm):
    m = int(hhmm[:2]) * 60 + int(hhmm[3:])
    i = (m - facts["t0"]) % 1440
    return i if i <= 6 * facts["step"] else None


def answer(facts, params):
    q = params["q"]
    if q == "above_end":
        end = [v[-1] for v in facts["pens"].values()]
        return None if any(v is None for v in end) else sum(v > facts["hi"] for v in end)
    if q == "highest":
        i = _idx(facts, params["time"])
        col = {t: v[i] for t, v in facts["pens"].items()} if i is not None else {}
        if not col or any(v is None for v in col.values()):
            return None
        return max(col, key=col.get)
    vals = facts["pens"].get(params["tag"])
    if vals is None:
        return None
    if q == "value":
        i = _idx(facts, params["time"])
        return None if i is None else vals[i]
    if any(v is None for v in vals):
        return None
    if q == "peak":
        return _hhmm(facts["t0"] + int(np.argmax(vals)))
    if q == "first_cross":
        if vals[0] >= facts["hi"]:
            return None
        i = next((j for j, x in enumerate(vals) if x > facts["hi"]), None)
        return None if i is None else _hhmm(facts["t0"] + i)
    if q == "lowest_at_peak":
        i = int(np.argmax(vals))
        col = {t: v[i] for t, v in facts["pens"].items()}
        return None if any(v is None for v in col.values()) else min(col, key=col.get)
    if q == "excursions":
        return None if vals[0] >= facts["hi"] else _excursions(vals, facts["hi"])
    raise KeyError(q)
