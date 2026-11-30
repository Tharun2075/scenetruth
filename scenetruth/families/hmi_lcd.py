"""HMI loop-controller faceplates: a row of PID faceplates, each with 7-segment PV / SP / OUT readouts,
a PV bargraph with an SP pointer and an AUT / MAN / CAS mode lamp row.

Templates: read one PV (digit reading), PV minus SP of one loop (read two readouts, signed arithmetic),
which loop is furthest from its setpoint (read everything, compare), and the output of the one loop in
MAN (find the lit lamp, then read a different readout on that faceplate).

Pixels: tags are OCR'd from the caption strips, every readout is decoded segment by segment, and the
mode is the one lamp whose fill matches its lit colour. ``render`` only gives layout boxes.
"""
from __future__ import annotations

from ..core import QA, Instance, Reject, options, pick
from . import _hmi as K

LEVELS = {1: (2, 999), 2: (3, 999), 3: (4, 1999), 4: (5, 1999), 5: (6, 1999),  # faceplates, PV max
          6: (7, 1999), 7: (8, 1999), 8: (9, 1999), 9: (9, 1999), 10: (9, 1999),
          11: (11, 1999), 12: (12, 1999), 13: (13, 1999), 14: (14, 1999)}  # d11+: wider screen, same plate size
DEV_DIV = {6: 10, 7: 16, 8: 25, 9: 25, 10: 25, 11: 30, 12: 30, 13: 40, 14: 40}  # d6+: PV within max / DEV_DIV of SP, so comparisons are close
# d6+ question sets: each level swaps easy lookups for longer chains (filter -> argmax -> second readout,
# signed sums over many faceplates, negated filters, ranks below the top, a spatial hop on the grid)
DEEP = {6: ("furthest", "count_above", "max_out_pv", "man_dev", "cas_below"),
        7: ("rank2", "count_mode", "mode_maxout_dev", "man_dev"),
        8: ("count_not", "mode_maxout_dev", "sum_mode", "below_dev"),
        9: ("rank3", "sum_not", "spread", "below_dev", "count_not"),
        10: ("sum_all", "spread", "rank3", "count_not", "sum_not"),
        11: ("rank3", "sum_not", "spread", "below_dev", "count_not"),
        12: ("sum_all", "spread", "rank3", "count_not", "sum_not"),
        13: ("rank3", "sum_not", "sum_all", "below_dev", "count_not"),
        14: ("sum_all", "sum_not", "rank3", "count_not", "spread")}
PLATE_W = 146  # d8 plate width (5 columns on the 768 screen); d11+ widen the screen to keep it
PREFIX = {"FC": "M3/H", "TC": "DEGC", "PC": "BAR", "LC": "%"}
MODES = ["AUT", "MAN", "CAS"]
LIT = {"AUT": K.OK, "MAN": K.WARN, "CAS": K.CYAN}
CAP = 12
SEG = dict(thick=0.17, gap=0.12, ghost=False, bar=True)  # bold segments, no unlit ghosts: legible after degrade


def _dev(loop):
    return loop["pv"] - loop["sp"]


def answer(facts, params):
    loops = facts["loops"]
    q = params["q"]
    if q in ("bar_above", "bar_outside"):  # d13+: bar fill height vs tick centres, px from the bar bottom
        return sum(l["f"] > l["hi"] or (q == "bar_outside" and l["f"] < l["lo"]) for l in loops)
    if q == "furthest":
        devs = sorted((abs(_dev(l)), l["tag"]) for l in loops)
        return devs[-1][1] if devs[-1][0] - devs[-2][0] >= 3 else None
    if q == "man_out":
        man = [l for l in loops if l["mode"] == "MAN"]
        return man[0]["out"] if len(man) == 1 else None
    if q == "count_above":
        return sum(_dev(l) > params["by"] for l in loops)
    if q == "max_out_pv":  # highest OUT, then the PV on that same faceplate
        outs = sorted((l["out"], i) for i, l in enumerate(loops))
        return loops[outs[-1][1]]["pv"] if outs[-1][0] - outs[-2][0] >= 2 else None
    if q == "man_dev":
        man = [l for l in loops if l["mode"] == "MAN"]
        return _dev(man[0]) if len(man) == 1 else None
    if q == "cas_below":
        return sum(l["mode"] == "CAS" and _dev(l) < 0 for l in loops)
    if q in ("rank2", "rank3"):  # k-th largest |PV - SP|, clear of its neighbours by >= 2
        k = 2 if q == "rank2" else 3
        devs = sorted(((abs(_dev(l)), l["tag"]) for l in loops), reverse=True)
        v = [x[0] for x in devs]
        ok = v[k - 2] - v[k - 1] >= 2 and (k >= len(v) or v[k - 1] - v[k] >= 2)
        return devs[k - 1][1] if ok else None
    if q in ("count_mode", "count_not"):  # loops (in / not in a mode) with PV below SP by more than `by`
        sel = [l for l in loops if (l["mode"] == params["mode"]) != (q == "count_not")]
        return sum(_dev(l) < -params["by"] for l in sel)
    if q == "mode_maxout_dev":  # among loops in a mode: highest OUT -> PV - SP on that faceplate
        sel = sorted(((l["out"], i) for i, l in enumerate(loops) if l["mode"] == params["mode"]), reverse=True)
        if len(sel) < 2 or sel[0][0] - sel[1][0] < 2:
            return None
        return _dev(loops[sel[0][1]])
    if q in ("sum_mode", "sum_not", "sum_all"):
        sel = [l for l in loops if q == "sum_all" or (l["mode"] == params["mode"]) != (q == "sum_not")]
        return sum(_dev(l) for l in sel) if sel else None
    if q == "unit_sum":  # d11+: loops whose PV unit is in the set (and, d13+, not in the excluded mode)
        sel = [l for l in loops if PREFIX[l["tag"][:2]] in params["units"] and l["mode"] != params.get("not_mode")]
        sign = lambda l: -1 if PREFIX[l["tag"][:2]] == params.get("flip") else 1  # d13+: SP minus PV for that unit
        return sum(sign(l) * _dev(l) for l in sel) if sel else None
    if q == "spread":
        devs = [_dev(l) for l in loops]
        return max(devs) - min(devs)
    if q == "below_dev":  # faceplate directly below the named one in the 2-row grid
        ncol = (len(loops) + 1) // 2
        i = next((i for i, l in enumerate(loops) if l["tag"] == params["tag"]), None)
        if i is None or i >= ncol or i + ncol >= len(loops):
            return None
        return _dev(loops[i + ncol])
    loop = next((l for l in loops if l["tag"] == params["tag"]), None)
    if loop is None:
        return None
    return loop["pv"] if q == "pv" else _dev(loop)


def _off(th):
    return tuple(int(0.55 * a + 0.45 * b) for a, b in zip(th["well"], th["face"]))


def generate(rng, d):
    if d >= 6:
        return _generate_deep(rng, d)
    n, pvmax = LEVELS[d]
    theme = pick(rng, ["dark", "light"])
    th = K.THEMES[theme]
    used: set = set()
    loops = []
    for _ in range(n):
        tg = K.tag(rng, pick(rng, list(PREFIX)), used)
        rng_max = int(pick(rng, [100, 200, 500, 1000, 2000] if pvmax > 999 else [100, 200, 500, 1000]))
        sp = int(rng.integers(rng_max // 5, rng_max * 4 // 5))
        dev = int(rng.integers(-rng_max // 6, rng_max // 6 + 1))
        pv = max(0, min(rng_max - 1, sp + dev))
        loops.append({"tag": tg, "pv": pv, "sp": sp, "out": int(rng.integers(0, 101)), "mode": "AUT",
                      "max": rng_max})
    # guide: exactly one loop in MAN, the rest AUT / CAS; a clear furthest-from-setpoint loop
    man = int(rng.integers(n))
    for i, l in enumerate(loops):
        l["mode"] = "MAN" if i == man else ("CAS" if rng.random() < 0.3 else "AUT")
    devs = sorted(abs(_dev(l)) for l in loops)
    if devs[-1] - devs[-2] < 3:
        far = loops[int(rng.integers(n))]
        bump = devs[-1] + int(rng.integers(3, 12)) - abs(_dev(far))
        far["pv"] = far["pv"] + bump if far["pv"] + bump < far["max"] else far["pv"] - abs(_dev(far)) * 2 - bump
        if not 0 <= far["pv"] < far["max"]:
            raise Reject("could not plant furthest loop")
    facts = {"loops": [{k: l[k] for k in ("tag", "pv", "sp", "out", "mode")} for l in loops]}

    img, dr, (x0, y0, x1, y1) = K.chassis(rng, theme, K.plant_name(rng), "LOOP FACEPLATES")
    gap = 6
    pw = min(196, (x1 - x0 - gap * (n - 1)) // n)
    left = x0 + ((x1 - x0) - (pw * n + gap * (n - 1))) // 2
    hp = int(min(32, (pw - 18) / 3.26))
    hs = min(hp, max(25, int(hp * 0.75)))  # small SP / OUT windows do not survive d5 blur
    render = {"plates": []}
    for i, l in enumerate(loops):
        px0 = left + i * (pw + gap)
        box = (px0, y0, px0 + pw, y1)
        ix0, iy, ix1, iy1 = K.panel(dr, box, th, l["tag"], cap_size=CAP)
        unit = PREFIX[l["tag"][:2]]
        rec = {"tag_xy": (px0 + 7, y0 + 5)}
        for key, h, nd, colour, label in (("pv", hp, 4, "green", "PV"), ("sp", hs, 4, "cyan", "SP"),
                                          ("out", hs, 3, "amber", "OUT")):
            K.draw_mono(dr, (ix0 + 4, iy + 2), label, 11, th["dim"], bold=True)
            u = "%" if key == "out" else unit
            K.draw_mono(dr, (ix1 - 4 - K.mono_w(u, 10), iy + 3), u, 10, th["dim"])
            ww = int(nd * K.digit_w(h) + 0.3 * h)
            org, win = K.seg_window(dr, (ix0 + (ix1 - ix0 - ww) // 2, iy + 17), th, nd, h)
            K.draw_7seg(dr, org, str(l[key]).rjust(nd), h, colour, th["well"], **SEG)
            rec[key] = {"org": org, "n": nd, "h": h}
            iy = win[3] + 8
        # PV bargraph with SP pointer (scale end labels make it readable, it is not measured)
        lamp_y = iy1 - 24
        bx0, by0, bx1, by1 = (ix0 + ix1) // 2 - 14, iy + 18, (ix0 + ix1) // 2 + 14, lamp_y - 22
        if by1 - by0 > 40:
            K.draw_mono(dr, (bx1 + 10, by0 - 6), str(l["max"]), 10, th["dim"])
            K.draw_mono(dr, (bx1 + 10, by1 - 6), "0", 10, th["dim"])
            dr.rectangle([bx0, by0, bx1, by1], fill=th["well"])
            K.bevel(dr, (bx0, by0, bx1, by1), th, sunken=True)
            fy = by1 - (by1 - by0) * l["pv"] / l["max"]
            dr.rectangle([bx0 + 4, fy, bx1 - 4, by1 - 3], fill=K.SEG_COLOURS["green"])
            sy = by1 - (by1 - by0) * l["sp"] / l["max"]
            dr.polygon([(bx0 - 9, sy - 5), (bx0 - 2, sy), (bx0 - 9, sy + 5)], fill=K.SEG_COLOURS["cyan"])
            for k in range(1, 5):
                ty = by0 + (by1 - by0) * k / 5
                dr.line([(bx1 + 2, ty), (bx1 + 6, ty)], fill=th["dim"])
        lw = (ix1 - ix0 - 8 - 2 * 4) // 3
        lamps = []
        for j, m in enumerate(MODES):
            lx = ix0 + 4 + j * (lw + 4)
            lb = (lx, lamp_y, lx + lw, lamp_y + 19)
            on = l["mode"] == m
            dr.rectangle(lb, fill=LIT[m] if on else _off(th))
            K.bevel(dr, lb, th, sunken=not on, width=1)
            K.draw_mono(dr, (lx + (lw - K.mono_w(m, 10)) // 2, lamp_y + 3), m, 10,
                        (16, 16, 16) if on else th["dim"], bold=on)
            lamps.append(lb)
        rec["lamps"] = lamps
        render["plates"].append(rec)
    img, deg = K.degrade(img, rng, d)
    scene = {"theme": theme, "loops": facts["loops"], "render": render, "degradation": deg}

    tags = [l["tag"] for l in loops]
    qas = []
    t = pick(rng, tags)
    qas.append(QA("read_pv", f"What is the process value (PV) shown on the {t} faceplate?", "int",
                  answer(facts, {"q": "pv", "tag": t}),
                  params={"q": "pv", "tag": t, "axes": K.axes("digits", 1, n, False, False, deg)}))
    t = pick(rng, tags)
    qas.append(QA("pv_minus_sp", f"What is PV minus SP for {t}? (Negative when PV is below setpoint.)", "int",
                  answer(facts, {"q": "dev", "tag": t}),
                  params={"q": "dev", "tag": t, "axes": K.axes("digits", 2, n, False, False, deg)}))
    far = answer(facts, {"q": "furthest"})
    if far is not None and n >= 2:
        qas.append(QA("furthest_loop", "Which loop's PV is furthest from its setpoint (largest |PV - SP|)?",
                      "choice", far, choices=options(rng, far, tags),
                      params={"q": "furthest", "axes": K.axes("digits", 2 * n, n, False, False, deg)}))
    qas.append(QA("manual_output", "One loop is in MAN mode. What output (OUT %) is it driving?", "int",
                  answer(facts, {"q": "man_out"}),
                  params={"q": "man_out", "axes": K.axes("colour+digits", 2, n, False, False, deg)}))
    if len(qas) < 3:
        raise Reject("too few questions")
    return Instance(image=img, scene=scene, qas=qas)


def _generate_deep(rng, d):
    """d6..d8: 7 / 8 / 9 (d11+: 11..14 on a wider screen) compact faceplates in two rows, PV close to SP (closer each level). Every
    question scans all faceplates and combines two readouts, or a lamp state and readouts."""
    if d >= 13:
        return _generate_bar(rng, d)
    n, _ = LEVELS[d]
    theme = pick(rng, ["dark", "light"])
    th = K.THEMES[theme]
    used: set = set()
    loops = []
    for _ in range(n):
        tg = K.tag(rng, pick(rng, list(PREFIX)), used)
        rng_max = int(pick(rng, [100, 200, 500, 1000, 2000]))
        sp = int(rng.integers(rng_max // 5, rng_max * 4 // 5))
        lim = max(4, rng_max // DEV_DIV[d])
        pv = sp + int(rng.integers(-lim, lim + 1))
        loops.append({"tag": tg, "pv": pv, "sp": sp, "out": int(rng.integers(5, 100)), "mode": "AUT",
                      "max": rng_max})
    man = int(rng.integers(n))
    for i, l in enumerate(loops):
        l["mode"] = "MAN" if i == man else ("CAS" if rng.random() < 0.35 else "AUT")
    # guide: a clear (>= 3) furthest loop and a clear (>= 2) highest output
    devs = sorted(abs(_dev(l)) for l in loops)
    if devs[-1] - devs[-2] < 3:
        far = loops[int(rng.integers(n))]
        far["pv"] = far["sp"] + (devs[-1] + int(rng.integers(3, 7))) * (1 if rng.random() < 0.5 else -1)
    outs = sorted(l["out"] for l in loops)
    if outs[-1] - outs[-2] < 2:
        top = loops[int(rng.integers(n))]
        top["out"] = min(100, outs[-1] + int(rng.integers(2, 5)))
    if any(not 0 <= l["pv"] <= 9999 for l in loops):
        raise Reject("PV out of display range")
    facts = {"loops": [{k: l[k] for k in ("tag", "pv", "sp", "out", "mode")} for l in loops]}

    gap = 6
    ncol = (n + 1) // 2
    w = max(K.W, 12 + ncol * PLATE_W + gap * (ncol - 1)) if d >= 11 else K.W
    img, dr, (x0, y0, x1, y1) = K.chassis(rng, theme, K.plant_name(rng), "LOOP FACEPLATES", w=w)
    pw = (x1 - x0 - gap * (ncol - 1)) // ncol
    ph = (y1 - y0 - gap) // 2
    render = {"plates": []}
    for i, l in enumerate(loops):
        r, c = divmod(i, ncol)
        px0 = x0 + c * (pw + gap)
        py0 = y0 + r * (ph + gap)
        ix0, iy, ix1, iy1 = K.panel(dr, (px0, py0, px0 + pw, py0 + ph), th, l["tag"], cap_size=CAP)
        unit = PREFIX[l["tag"][:2]]
        rec = {"tag_xy": (px0 + 7, py0 + 5)}
        iy += 2
        for key, h, nd, colour, label in (("pv", 28, 4, "green", "PV"), ("sp", 26, 4, "cyan", "SP"),
                                          ("out", 26, 3, "amber", "OUT")):
            u = "%" if key == "out" else unit
            ww = int(nd * K.digit_w(h) + 0.3 * h)
            wh = int(h * 1.36)
            K.draw_mono(dr, (ix0 + 3, iy + wh // 2 - 14), label, 11, th["dim"], bold=True)
            K.draw_mono(dr, (ix0 + 3, iy + wh // 2 + 1), u, 10, th["dim"])
            org, win = K.seg_window(dr, (ix1 - 3 - ww, iy), th, nd, h)
            K.draw_7seg(dr, org, str(l[key]).rjust(nd), h, colour, th["well"], **SEG)
            rec[key] = {"org": org, "n": nd, "h": h}
            iy = win[3] + 6
        lamp_y = iy1 - 21
        lw = (ix1 - ix0 - 8 - 2 * 4) // 3
        lamps = []
        for j, m in enumerate(MODES):
            lx = ix0 + 4 + j * (lw + 4)
            lb = (lx, lamp_y, lx + lw, lamp_y + 19)
            on = l["mode"] == m
            dr.rectangle(lb, fill=LIT[m] if on else _off(th))
            K.bevel(dr, lb, th, sunken=not on, width=1)
            K.draw_mono(dr, (lx + (lw - K.mono_w(m, 10)) // 2, lamp_y + 3), m, 10,
                        (16, 16, 16) if on else th["dim"], bold=on)
            lamps.append(lb)
        rec["lamps"] = lamps
        render["plates"].append(rec)
    img, deg = K.degrade(img, rng, d)
    scene = {"theme": theme, "loops": facts["loops"], "render": render, "degradation": deg}

    tags = [l["tag"] for l in loops]
    if d >= 11:  # one reasoning template: filter by the small unit label (and lamp), then sum signed deviations
        units = sorted(pick(rng, ["M3/H", "DEGC", "BAR"], 1 if d <= 12 else 2))
        nm = None if d <= 12 else "CAS"
        inu = [l for l in loops if PREFIX[l["tag"][:2]] in units]
        sel = [l for l in inu if l["mode"] != nm]
        if len(sel) < 3 or len(inu) - len(sel) < (0 if nm is None else 2) or len(loops) - len(inu) < 3:
            raise Reject("unit filter too thin")
        if nm is None:
            q = (f"Look only at the faceplates whose PV is shown in {units[0]}. Add up PV minus SP for them "
                 f"(negative when PV is below SP). What is the total?")
        else:  # d13+: the sign flips by unit, so the reader must keep two groups apart
            if min(sum(PREFIX[l["tag"][:2]] == u for l in sel) for u in units) < 2:
                raise Reject("sign group too thin")
            up, fl = units if rng.random() < 0.5 else units[::-1]
            q = (f"Look only at the faceplates that are NOT in {nm} mode and whose PV is shown in {up} or {fl}. "
                 f"For each {up} faceplate take PV minus SP; for each {fl} faceplate take SP minus PV instead. "
                 f"Add all of these signed values together. What is the total?")
        params = {"q": "unit_sum", "units": units, "not_mode": nm}
        if nm is not None:
            params["flip"] = fl
        params["axes"] = K.axes("text+colour+digits", 3 * len(sel) + n, n, False, False, deg)
        return Instance(image=img, scene=scene, qas=[QA("unit_sum", q, "int", answer(facts, params), params=params)])
    qas = []
    for key in DEEP[d]:
        qa = _deep_qa(rng, key, facts, loops, tags, n, ncol, deg)
        if qa is not None and qa.answer is not None:
            qas.append(qa)
    if len(qas) < 3:
        raise Reject("too few answerable questions")
    return Instance(image=img, scene=scene, qas=qas)


BAR_H = 64  # d13+ PV bargraph height (px)


def _bar_levels(rng, d, n):
    """Per faceplate (fill, hi, lo) in px from the bar bottom. The target count is drawn uniformly; every
    fill edge sits 8..13 px from the nearest tick centre (>= MARGIN_PX clear rows), so each read is a close
    call that stays decidable."""
    k = int(rng.integers(2, (10 if d == 13 else 11) + 1))
    targets = set(int(i) for i in rng.choice(n, size=k, replace=False))
    out = []
    for i in range(n):
        g = int(rng.integers(8, 14 if d == 13 else 11))  # centre distance 8..13 (d14: 8..10) -> >= 6 clear rows
        if d == 13:
            hi, lo = int(rng.integers(18, 49)), None
            f = hi + g if i in targets else hi - g
        else:
            lo = int(rng.integers(16, 21))
            hi = int(rng.integers(lo + 28, 50))
            if i in targets:
                f = hi + g if rng.random() < 0.5 else lo - g
            else:  # inside the band, close to one of the two ticks
                f = lo + g if rng.random() < 0.5 else hi - g
        f = max(2, min(BAR_H - 2, f))
        out.append((f, hi, lo))
    return out


def _generate_bar(rng, d):
    """d13/d14: the PV readout is replaced by a vertical bargraph with a red HI tick (d14: and a blue LO
    tick), no digits for PV or the limits. The question counts faceplates past their tick(s), so every
    faceplate is one fine graphical read and the errors compound over 13 / 14 reads."""
    n, _ = LEVELS[d]
    theme = pick(rng, ["dark", "light"])
    th = K.THEMES[theme]
    used: set = set()
    levels = _bar_levels(rng, d, n)
    loops = []
    for f, hi, lo in levels:
        tg = K.tag(rng, pick(rng, list(PREFIX)), used)
        mode = pick(rng, MODES)
        loops.append({"tag": tg, "f": f, "hi": hi, "lo": lo if lo is not None else -1,
                      "sp": int(rng.integers(20, 1900)), "out": int(rng.integers(5, 100)), "mode": mode})
    gaps = [min(K.edge_gap(l["f"], l["hi"]), K.edge_gap(l["f"], l["lo"]) if l["lo"] >= 0 else 99) for l in loops]
    if not all(K.margin_ok(g) for g in gaps):
        raise Reject("bar margin")
    facts = {"loops": [{k: l[k] for k in ("tag", "f", "hi", "lo")} for l in loops]}

    gap = 6
    ncol = (n + 1) // 2
    w = max(K.W, 12 + ncol * PLATE_W + gap * (ncol - 1))
    img, dr, (x0, y0, x1, y1) = K.chassis(rng, theme, K.plant_name(rng), "LOOP FACEPLATES", w=w)
    pw = (x1 - x0 - gap * (ncol - 1)) // ncol
    ph = (y1 - y0 - gap) // 2
    render = {"bars": []}
    for i, l in enumerate(loops):
        r, c = divmod(i, ncol)
        px0 = x0 + c * (pw + gap)
        py0 = y0 + r * (ph + gap)
        ix0, iy, ix1, iy1 = K.panel(dr, (px0, py0, px0 + pw, py0 + ph), th, l["tag"], cap_size=CAP)
        iy += 6
        box = (ix0 + 10, iy, ix0 + 26, iy + BAR_H)
        cols = {"well": th["well"], "frame": th["lo"]}
        K.draw_vbar(dr, box, l["f"] / BAR_H, l["hi"] / BAR_H, cols,
                    lo_frac=l["lo"] / BAR_H if l["lo"] >= 0 else None)
        K.draw_mono(dr, (ix0 + 9, iy + BAR_H + 5), "PV", 10, th["dim"], bold=True)
        wy = iy - 2
        for key, nd, colour, label in (("sp", 4, "cyan", "SP"), ("out", 3, "amber", "OUT")):
            h = 22
            ww = int(nd * K.digit_w(h) + 0.3 * h)
            wh = int(h * 1.36)
            K.draw_mono(dr, (ix0 + 36, wy + wh // 2 - 6), label, 10, th["dim"], bold=True)
            org, win = K.seg_window(dr, (ix1 - 3 - ww, wy), th, nd, h)
            K.draw_7seg(dr, org, str(l[key]).rjust(nd), h, colour, th["well"], **SEG)
            wy = win[3] + 6
        lamp_y = iy1 - 21
        lw = (ix1 - ix0 - 8 - 2 * 4) // 3
        for j, m in enumerate(MODES):
            lx = ix0 + 4 + j * (lw + 4)
            lb = (lx, lamp_y, lx + lw, lamp_y + 19)
            on = l["mode"] == m
            dr.rectangle(lb, fill=LIT[m] if on else _off(th))
            K.bevel(dr, lb, th, sunken=not on, width=1)
            K.draw_mono(dr, (lx + (lw - K.mono_w(m, 10)) // 2, lamp_y + 3), m, 10,
                        (16, 16, 16) if on else th["dim"], bold=on)
        render["bars"].append({"box": box, "tag_xy": (px0 + 7, py0 + 5)})
    img, deg = K.degrade(img, rng, d)
    scene = {"theme": theme, "loops": facts["loops"], "render": render, "degradation": deg}
    if d == 13:
        q = ("Each faceplate has a vertical PV bargraph (green fill rising from the bottom) with a red HI limit "
             "tick across it; the PV and the limit are not printed. How many faceplates have the green fill "
             "reaching above their red HI tick?")
        params = {"q": "bar_above"}
    else:
        q = ("Each faceplate has a vertical PV bargraph (green fill rising from the bottom) with a red HI tick "
             "and a blue LO tick across it; the PV and the limits are not printed. How many faceplates have "
             "their PV outside the band, i.e. the green fill reaching above the red HI tick or its top "
             "below the blue LO tick?")
        params = {"q": "bar_outside"}
    near = sum(1 for g in gaps if g <= 12)
    params.update(margin_px=int(min(gaps)), near_n=int(near),
                  axes=K.axes("graphical", n, n, False, False, deg))
    return Instance(image=img, scene=scene, qas=[QA(params["q"], q, "int", answer(facts, params), params=params)])


def _below_by(rng, loops):
    """A threshold that no deficit equals (no > / >= ambiguity), with at least one loop past it."""
    neg = sorted({-_dev(l) for l in loops if _dev(l) < 0})
    cand = [v for v in range(1, neg[-1]) if v not in neg] if neg else []
    near = [v for v in cand if any(abs(v - x) <= 2 for x in neg)]  # a deficit sits just either side
    return int(pick(rng, near or cand)) if cand else None


def _deep_qa(rng, key, facts, loops, tags, n, ncol, deg):
    def ax(kind, depth, cross=False):
        return K.axes(kind, depth, n, cross, False, deg)
    sign = "(each value negative when PV is below SP)"
    modes = [m for m in ("AUT", "CAS") if sum(l["mode"] == m for l in loops) >= 2]
    if key == "furthest":
        far = answer(facts, {"q": "furthest"})
        return QA("furthest_loop", "Which loop's PV is furthest from its setpoint (largest |PV - SP|)?",
                  "choice", far, choices=options(rng, far, tags, k=n) if far else None,
                  params={"q": "furthest", "axes": ax("digits", 2 * n)})
    if key == "count_above":
        pos = sorted({_dev(l) for l in loops if _dev(l) > 0})
        cand = [v for v in range(1, pos[-1]) if v not in pos and 1 <= sum(x > v for x in pos) <= n - 2] if pos else []
        if not cand:
            return None
        by = int(pick(rng, cand))
        return QA("count_above", f"How many loops have PV above SP by more than {by}?", "int",
                  answer(facts, {"q": "count_above", "by": by}),
                  params={"q": "count_above", "by": by, "axes": ax("digits", 2 * n)})
    if key == "max_out_pv":
        return QA("max_out_pv", "Find the loop with the highest output (OUT %). What is its PV?", "int",
                  answer(facts, {"q": "max_out_pv"}), params={"q": "max_out_pv", "axes": ax("digits", n + 1)})
    if key == "man_dev":
        return QA("man_dev", "One loop is in MAN mode. What is its PV minus SP? (Negative when PV is "
                  "below setpoint.)", "int", answer(facts, {"q": "man_dev"}),
                  params={"q": "man_dev", "axes": ax("colour+digits", 3)})
    if key == "cas_below":
        return QA("cas_below", "How many loops in CAS mode have PV below SP?", "int",
                  answer(facts, {"q": "cas_below"}), params={"q": "cas_below", "axes": ax("colour+digits", 3 * n)})
    if key in ("rank2", "rank3"):
        k = "second" if key == "rank2" else "third"
        t = answer(facts, {"q": key})
        return QA(f"{key}_loop", f"Rank the loops by |PV - SP|, largest first. Which loop is {k}?", "choice", t,
                  choices=options(rng, t, tags, k=n) if t else None,
                  params={"q": key, "axes": ax("digits", 2 * n + 2)})
    if key in ("count_mode", "count_not"):
        m = pick(rng, ["AUT", "CAS"])
        sel = [l for l in loops if (l["mode"] == m) != (key == "count_not")]
        by = _below_by(rng, sel)
        if by is None:
            return None
        who = f"in {m} mode" if key == "count_mode" else f"NOT in {m} mode"
        return QA(key, f"Count the loops {who} whose PV is below SP by more than {by}. How many?", "int",
                  answer(facts, {"q": key, "mode": m, "by": by}),
                  params={"q": key, "mode": m, "by": by, "axes": ax("colour+digits", 3 * n)})
    if key == "mode_maxout_dev":
        if not modes:
            return None
        m = pick(rng, modes)
        return QA(key, f"Among the loops in {m} mode, find the one with the highest OUT %. What is its PV "
                  "minus SP? (Negative when PV is below setpoint.)", "int",
                  answer(facts, {"q": key, "mode": m}),
                  params={"q": key, "mode": m, "axes": ax("colour+digits", n + 3)})
    if key in ("sum_mode", "sum_not", "sum_all"):
        m = pick(rng, modes or ["AUT"])
        who = {"sum_mode": f"every loop in {m} mode", "sum_not": f"every loop NOT in {m} mode",
               "sum_all": "every loop on the screen"}[key]
        return QA(key, f"Work out PV minus SP for {who} {sign}. What is their sum?", "int",
                  answer(facts, {"q": key, "mode": m}),
                  params={"q": key, "mode": m, "axes": ax("colour+digits", 3 * n)})
    if key == "spread":
        return QA("spread", f"Work out PV minus SP for every loop {sign}. What is the largest of these values "
                  "minus the smallest?", "int", answer(facts, {"q": "spread"}),
                  params={"q": "spread", "axes": ax("digits", 3 * n)})
    if key == "below_dev":
        top = [tags[i] for i in range(ncol) if i + ncol < n]
        t = pick(rng, top)
        return QA("below_dev", f"Look at the faceplate directly below {t} in the lower row. What is its PV minus "
                  "SP? (Negative when PV is below setpoint.)", "int", answer(facts, {"q": "below_dev", "tag": t}),
                  params={"q": "below_dev", "tag": t, "axes": ax("digits", 3, True)})
    raise ValueError(key)


def measure(arr, scene, mask):
    if "bars" in scene["render"]:
        loops = []
        for rec in scene["render"]["bars"]:
            lo = scene["loops"][0]["lo"] >= 0
            r = K.read_vbar(arr, rec["box"], lo=lo)
            if r is None:
                return None
            y1 = rec["box"][3]
            loops.append({"f": y1 - r["fill_top_y"], "hi": y1 - r["tick_y"],
                          "lo": y1 - r["lo_y"] if lo else -1})
        return {"loops": loops}
    th = K.THEMES[scene["theme"]]
    loops = []
    for rec in scene["render"]["plates"]:
        tg = K.read_tag(arr, rec["tag_xy"], CAP, True)
        if tg is None:
            return None
        loop = {"tag": tg}
        for key in ("pv", "sp", "out"):
            r = rec[key]
            s = K.read_7seg(arr, r["org"], r["n"], r["h"], thick=SEG["thick"], floor_q=10)
            if s is None or not s.strip().isdigit():
                return None
            loop[key] = int(s.strip())
        lit = []
        for m, (lx0, ly0, lx1, ly1) in zip(MODES, rec["lamps"]):
            c = K.classify(K.patch(arr, lx0 + 4, ly1 - 4, 1), {"on": LIT[m], "off": _off(th)}, 95)
            if c is None:
                return None
            if c == "on":
                lit.append(m)
        if len(lit) != 1:
            return None
        loop["mode"] = lit[0]
        loops.append(loop)
    return {"loops": loops}
