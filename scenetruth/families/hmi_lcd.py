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
          6: (7, 1999), 7: (8, 1999), 8: (9, 1999)}
DEV_DIV = {6: 10, 7: 16, 8: 25}  # d6+: PV within max / DEV_DIV of SP, so the comparisons are close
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
    """d6..d8: 7 / 8 / 9 compact faceplates in two rows, PV close to SP (closer each level). Every
    question scans all faceplates and combines two readouts, or a lamp state and readouts."""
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

    img, dr, (x0, y0, x1, y1) = K.chassis(rng, theme, K.plant_name(rng), "LOOP FACEPLATES")
    gap = 6
    ncol = (n + 1) // 2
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
    pos = sorted({_dev(l) for l in loops if _dev(l) > 0})
    cand = [v for v in range(1, pos[-1]) if v not in pos and 1 <= sum(x > v for x in pos) <= n - 2] if pos else []
    qas = []
    far = answer(facts, {"q": "furthest"})
    qas.append(QA("furthest_loop", "Which loop's PV is furthest from its setpoint (largest |PV - SP|)?",
                  "choice", far, choices=options(rng, far, tags, k=n) if far else None,
                  params={"q": "furthest", "axes": K.axes("digits", 2 * n, n, False, False, deg)}))
    if cand:
        by = int(pick(rng, cand))
        qas.append(QA("count_above", f"How many loops have PV above SP by more than {by}?", "int",
                      answer(facts, {"q": "count_above", "by": by}),
                      params={"q": "count_above", "by": by,
                              "axes": K.axes("digits", 2 * n, n, False, False, deg)}))
    qas.append(QA("max_out_pv", "Find the loop with the highest output (OUT %). What is its PV?", "int",
                  answer(facts, {"q": "max_out_pv"}),
                  params={"q": "max_out_pv", "axes": K.axes("digits", n + 1, n, False, False, deg)}))
    qas.append(QA("man_dev", "One loop is in MAN mode. What is its PV minus SP? (Negative when PV is "
                  "below setpoint.)", "int", answer(facts, {"q": "man_dev"}),
                  params={"q": "man_dev", "axes": K.axes("colour+digits", 3, n, False, False, deg)}))
    qas.append(QA("cas_below", "How many loops in CAS mode have PV below SP?", "int",
                  answer(facts, {"q": "cas_below"}),
                  params={"q": "cas_below", "axes": K.axes("colour+digits", 3 * n, n, False, False, deg)}))
    if any(qa.answer is None for qa in qas):
        raise Reject("unanswerable question")
    return Instance(image=img, scene=scene, qas=qas)


def measure(arr, scene, mask):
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
