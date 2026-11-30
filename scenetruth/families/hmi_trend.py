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

import itertools

import numpy as np

from ..core import QA, Instance, Reject, options, pick
from . import _hmi as K

PENS = {"yellow": (240, 220, 40), "cyan": (60, 210, 240), "magenta": (226, 92, 232), "green": (110, 232, 84)}
# d6..d8 palette: two more pens, told apart by nearest-colour masks (the d1..5 palette and masks are unchanged)
PENS_DEEP = {**PENS, "white": (236, 236, 236), "blue": (84, 120, 255)}
# pens per trend; d6..d8 add reasoning load (more pens, first-crossing / end-state / two-step questions) while
# the display degradation stays capped at the d5 level
LEVELS = {1: 2, 2: 2, 3: 3, 4: 3, 5: 4, 6: 5, 7: 6, 8: 6}
# hard levels: the full six-pen palette, deeper ranks (4th/5th), the THIRD upward crossing, and at d13+ the
# dense 60-minute window (61 samples on the same plot width); every answer is still re-fitted from the pens
LEVELS.update({11: 6, 12: 6, 13: 6, 14: 6})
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
    step = 5 if d <= 2 else 10 if d >= 13 else pick(rng, [5, 10])
    n_min = 6 * step + 1
    t0 = int(rng.integers(0, 23 * 60 // step)) * step
    hi = int(ymax * int(rng.integers(11, 17)) / 20)
    margin = max(3, ymax // 25)
    deep = d >= 6
    pal = PENS_DEEP if deep else PENS
    names = pick(rng, list(pal), LEVELS[d])
    if d >= 13:  # hard levels: samples sit 6-10 px off a solid HI line, so each side read is fine but decisive
        margin = max(1, -(-K.MARGIN_PX * ymax // (Y1 - Y0)))

    def make_pens():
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
        if deep and d >= 11:  # hard levels: every pen stays 3+ minutes on a side of HI, so no crossing hides under the line
            for k, p in enumerate(pens):
                v = p["values"]
                cap, flo = int(0.95 * ymax) - k * margin, int(0.05 * ymax) + k * margin  # pens never pile up at the rails
                v[:] = [min(cap, max(flo, x)) if abs(min(cap, max(flo, x)) - hi) >= margin else x for x in v]
                while True:
                    runs = [(k, len(list(g))) for k, g in itertools.groupby(x > hi for x in v)]
                    short = [i for i, (_, n) in enumerate(runs) if n < 3]
                    if len(runs) < 2 or not short:
                        break
                    i = short[0]
                    s = sum(n for _, n in runs[:i])
                    lo, up = (int(0.05 * ymax), hi - margin) if runs[i][0] else (hi + margin, int(0.95 * ymax))
                    v[s:s + runs[i][1]] = [min(up, max(lo, 2 * hi - x)) for x in v[s:s + runs[i][1]]]  # mirror across HI

        if d >= 13:  # near-miss humps: local peaks pulled to 6-10 px from HI on their own side (no new crossing)
            for p in pens:
                v = p["values"]
                peaks = [j for j in range(1, n_min - 1) if v[j] >= v[j - 1] and v[j] >= v[j + 1]]
                for j in pick(rng, peaks, min(len(peaks), 1 + (d >= 14))) if peaks else []:
                    off = max(margin, round(int(rng.integers(K.MARGIN_PX, 11)) * ymax / (Y1 - Y0)))
                    v[j] = hi + off if v[j] > hi else hi - off
                    if v[j] < hi:  # a raised peak gets shoulders, so its apex is a broad hump, not a one-sample spike
                        for u in (j - 1, j + 1):
                            v[u] = max(v[u], v[j] - ymax // 15)
        return pens, pk

    if d >= 13:  # uniform answer: the crowded-crossing count is drawn first and the pens rejection-sampled to it
        target = int(rng.integers(2, 10))
        for _ in range(600):
            pens, pk = make_pens()
            allv = {k: p["values"] for k, p in enumerate(pens)}
            total = sum(_excursions(v, hi) for v in allv.values())
            runs = [len(list(g)) for v in allv.values() for _, g in itertools.groupby(x > hi for x in v)]
            near = min(abs(x - hi) for v in allv.values() for x in v) * (Y1 - Y0) / ymax
            if _crowd_ups(allv, hi) == target and total - target >= 2 and total >= 5 and min(runs) >= 3 and near >= K.MARGIN_PX:
                break
        else:
            raise Reject("crowded count target")
    else:
        pens, pk = make_pens()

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
    if d >= 13:  # solid: a hump peaking under a dash gap would be unreadable
        dr.line([(X0 + 1, yh), (X1 - 2, yh)], fill=HI_RED, width=2)
    else:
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
        if len(qas) < (1 if d >= 11 else 2):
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


def _filled(vals, max_gap=6):
    """Series with interior runs of up to ``max_gap`` hidden minutes interpolated and up to 2 hidden
    end minutes copied from the nearest one; None if more is missing."""
    out = list(vals)
    for rng_ in (range(len(out)), range(len(out) - 1, -1, -1)):
        idx = list(rng_)
        k = next((n for n, j in enumerate(idx) if out[j] is not None), None)
        if k is None or k > 2:
            return None
        for j in idx[:k]:
            out[j] = out[idx[k]]
    j = 0
    while j < len(out):
        if out[j] is None:
            k = j
            while out[k] is None:
                k += 1
            if k - j > max_gap:
                return None
            for m in range(j, k):
                out[m] = out[j - 1] + (out[k] - out[j - 1]) * (m - j + 1) / (k - j + 1)
            j = k
        j += 1
    return out


def _ups(vals, hi):
    """Minute indices where a pen crosses the HI line going up."""
    return [j for j in range(1, len(vals)) if vals[j - 1] < hi < vals[j]]


def _deep_qas(rng, d, pens, sep, t0, step, n_min, hi, ymax, unit, pk, deg):
    """d6..d8 templates: a quantity derived per pen over the whole window (minutes above HI, first
    upward crossing) compared across pens, a rank among several pens at an interpolated minute, or a
    two-hop lookup (pen B's peak minute -> pen A's value / the other pens' state there). The display
    stays at the d5 level; only the reasoning grows."""
    qas, np_, tol = [], len(pens), ymax // 20
    ax = lambda depth, cross: K.axes("trend", depth, np_, cross, True, deg)  # noqa: E731
    tags = [p["tag"] for p in pens]
    tgap = 3 if step == 5 else 4  # derived times must differ by more than the time axis can blur
    offgrid = [i for i in range(2, n_min - 2) if i % step]
    above = [sum(x > hi for x in p["values"]) for p in pens]
    first_up = [(_ups(p["values"], hi) or [None])[0] for p in pens]
    v = np.array(pens[pk]["values"])
    ipk = int(np.argmax(v))
    rest = np.delete(v, range(max(0, ipk - 1), min(n_min, ipk + 2)))
    spike = v[ipk] - rest.max() >= ymax / 15 and sep(ipk, [pk], ymax / 12)
    ups = sorted((j, k) for k, j in enumerate(first_up) if j is not None)

    if d in (6, 7):  # count of pens above HI at an interpolated minute
        i = pick(rng, offgrid)
        qas.append(QA("count_above_at", f"How many pens were above the dashed HI alarm line at {_hhmm(t0 + i)}?",
                      "int", int(sum(p["values"][i] > hi for p in pens)),
                      params={"q": "count_above_at", "time": _hhmm(t0 + i), "axes": ax(np_ + 1, True)}))
    if d == 6 and spike:  # two hops: B's peak minute, then A's value there
        cand = [a for a in range(np_) if a != pk and all(sep(j, [a], ymax / 12) for j in range(ipk - 1, ipk + 2)
                                                          if 0 <= j < n_min)]
        if cand:
            a = pick(rng, cand)
            qas.append(QA("value_at_peak", f"What did {tags[a]} read at the moment {tags[pk]} reached its highest "
                          f"value in this window, in {unit}?", "int", pens[a]["values"][ipk], tolerance=tol,
                          params={"q": "value_at_peak", "tag": tags[a], "ref": tags[pk], "axes": ax(3, True)}))
    if d in (6, 7) and len(ups) >= 2 and ups[1][0] - ups[0][0] >= tgap:
        best = tags[ups[0][1]]
        qas.append(QA("first_to_cross", "Which pen was the first to cross the dashed HI alarm line going upward in "
                      "this window?", "choice", best, choices=options(rng, best, tags),
                      params={"q": "first_to_cross", "n": 1, "axes": ax(np_ * 2, True)}))
    if d == 7:  # duration above HI for one pen, summed over all its excursions
        cand = [k for k in range(np_) if 0 < above[k] < n_min - 1 and first_up[k] is not None]
        if cand:
            a = pick(rng, cand)
            qas.append(QA("minutes_above", f"For how many minutes in total was {tags[a]} above the dashed HI alarm "
                          "line in this window?", "int", int(above[a]), tolerance=2 if step == 5 else 4,
                          params={"q": "minutes_above", "tag": tags[a], "axes": ax(4, False)}))
    if d >= 6:  # rank at an interpolated minute (2nd highest at d6, 3rd at d7, 3rd or 4th at d8)
        for _ in range(12):
            i = pick(rng, offgrid)
            r = {6: 1, 7: 2}.get(d) or int(rng.integers(2, 4) if d < 11 else rng.integers(3, 5))
            col = sorted(((p["values"][i], p["tag"]) for p in pens), reverse=True)
            if r + 1 < len(col) and min(col[r - 1][0] - col[r][0], col[r][0] - col[r + 1][0]) >= ymax / 12:
                ans = col[r][1]
                word = {1: "second", 2: "third", 3: "fourth", 4: "fifth"}[r]
                qas.append(QA("rank_at", f"At {_hhmm(t0 + i)}, which pen had the {word} highest value?", "choice",
                              ans, choices=options(rng, ans, tags),
                              params={"q": "rank_at", "time": _hhmm(t0 + i), "rank": r + 1, "axes": ax(np_, True)}))
                break
    if d >= 12 and len(ups) >= 4 and min(ups[j + 1][0] - ups[j][0] for j in range(3)) >= tgap:
        best = tags[ups[2][1]]
        qas.append(QA("third_to_cross", "Which pen was the THIRD one to cross the dashed HI alarm line going "
                      "upward in this window (count each pen only at its first upward crossing)?", "choice",
                      best, choices=options(rng, best, tags),
                      params={"q": "first_to_cross", "n": 3, "axes": ax(np_ * 2, True)}))
    if d >= 11 and d != 12:  # duration above HI for one pen (as d7), on the six-pen screen
        cand = [k for k in range(np_) if 0 < above[k] < n_min - 1 and first_up[k] is not None]
        if cand:
            a = pick(rng, cand)
            qas.append(QA("minutes_above", f"For how many minutes in total was {tags[a]} above the dashed HI alarm "
                          "line in this window?", "int", int(above[a]), tolerance=2 if step == 5 else 4,
                          params={"q": "minutes_above", "tag": tags[a], "axes": ax(4, False)}))
    if d >= 8:
        if len(ups) >= 3 and min(ups[1][0] - ups[0][0], ups[2][0] - ups[1][0]) >= tgap:
            best = tags[ups[1][1]]
            qas.append(QA("second_to_cross", "Which pen was the SECOND one to cross the dashed HI alarm line going "
                          "upward in this window (count each pen only at its first upward crossing)?", "choice",
                          best, choices=options(rng, best, tags),
                          params={"q": "first_to_cross", "n": 2, "axes": ax(np_ * 2, True)}))
        top = sorted(((m, k) for k, m in enumerate(above)), reverse=True)
        if top[0][0] - top[1][0] >= tgap + 1:
            best = tags[top[0][1]]
            qas.append(QA("most_minutes_above", "Which pen spent the most time in total above the dashed HI alarm "
                          "line in this window?", "choice", best, choices=options(rng, best, tags),
                          params={"q": "most_minutes_above", "axes": ax(np_ * 3, True)}))
        if spike:
            qas.append(QA("count_above_at_peak", f"At the moment {tags[pk]} reached its highest value in this window, "
                          "how many OTHER pens were above the dashed HI alarm line?", "int",
                          int(sum(p["values"][ipk] > hi for k, p in enumerate(pens) if k != pk)),
                          params={"q": "count_above_at_peak", "tag": tags[pk], "axes": ax(np_ + 2, True)}))
    if d >= 11:  # hard levels: one whole-screen count, every upward HI crossing of every pen added up
        near = min(abs(x - hi) for p in pens for x in p["values"])
        total = sum(_excursions(p["values"], hi) for p in pens)
        runs = [len(list(g)) for p in pens for _, g in itertools.groupby(v > hi for v in p["values"])]
        if (near * (Y1 - Y0) / ymax < K.MARGIN_PX if d >= 13 else near < ymax / 40) or min(runs) < 3 \
                or total < 4 + (d >= 13):  # >=3 min per side: a short dip is never hidden
            raise Reject("crossing count unclear")
        qas = [QA("total_crossings", "Count every time ANY pen crosses the dashed HI alarm line going upward in this "
                  "window (a pen that rises above it three separate times counts 3). How many upward crossings are "
                  "there in total, over all pens?", "int", total, params={"q": "total_ups", "axes": ax(np_ * 3, True)})]
        if d >= 13:  # only the crossings made while another pen is already in alarm
            crowd = _crowd_ups({p["tag"]: p["values"] for p in pens}, hi)
            if crowd < 2 or total - crowd < 2:
                raise Reject("crowded crossing count trivial")
            px = [abs(x - hi) * (Y1 - Y0) / ymax for p in pens for x in p["values"]]
            qas = [QA("crowded_crossings", "Look at every time a pen crosses the solid red HI alarm line going upward. "
                      "Count only the crossings where at least one OTHER pen was already above the HI line just before "
                      "the crossing (a pen that rises above it three such times counts 3). How many such crossings are "
                      "there in total, over all pens?", "int", crowd,
                      params={"q": "crowd_ups", "axes": ax(np_ * 4, True), "margin_px": int(min(px)),
                              "near_n": int(sum(x <= 10 for x in px))})]
    return qas


def _excursions(vals, hi):
    return int(sum(1 for a, b in zip(vals, vals[1:]) if a < hi < b))


def _crowd_ups(allv, hi):
    """Upward HI crossings (minute j-1 below, j above) where another pen is above HI at minute j-1."""
    return int(sum(1 for t, v in allv.items() for j in range(1, len(v)) if v[j - 1] < hi < v[j]
                   and any(o[j - 1] > hi for u, o in allv.items() if u != t)))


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
    if q in ("count_above_at", "rank_at"):
        i = _idx(facts, params["time"])
        col = {t: v[i] for t, v in facts["pens"].items()} if i is not None else {}
        if not col or any(v is None for v in col.values()):
            return None
        if q == "rank_at":
            return sorted(col, key=col.get, reverse=True)[params["rank"] - 1]
        return sum(v > facts["hi"] for v in col.values())
    # deep whole-window questions: minutes hidden under other pens are bridged linearly from both sides
    allv = {t: _filled(v) for t, v in facts["pens"].items()}
    if q in ("first_to_cross", "most_minutes_above", "count_above_at_peak", "value_at_peak", "total_ups", "crowd_ups"):
        if any(v is None for v in allv.values()):
            return None
    if q == "total_ups":
        return None if any(v is None for v in allv.values()) else sum(_excursions(v, facts["hi"]) for v in allv.values())
    if q == "crowd_ups":
        return _crowd_ups(allv, facts["hi"])
    if q in ("first_to_cross", "most_minutes_above"):
        if q == "most_minutes_above":
            return max(allv, key=lambda t: sum(x > facts["hi"] for x in allv[t]))
        ups = sorted((u[0], t) for t, v in allv.items() if (u := _ups(v, facts["hi"])))
        return ups[params["n"] - 1][1] if len(ups) >= params["n"] else None
    if q in ("value_at_peak", "count_above_at_peak"):
        ref = allv.get(params.get("ref", params["tag"]))
        if ref is None:
            return None
        i = int(np.argmax(ref))
        if q == "value_at_peak":
            vals = facts["pens"].get(params["tag"])
            return None if vals is None else vals[i]
        return sum(v[i] > facts["hi"] for t, v in allv.items() if t != params["tag"])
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
    if q == "minutes_above":
        return sum(x > facts["hi"] for x in vals)
    raise KeyError(q)
