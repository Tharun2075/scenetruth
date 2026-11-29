"""Independent LCD checker: reads every faceplate (tag, PV/SP/OUT wells, lit mode button) from pixels
and answers the question from that reading alone.  No scenetruth imports."""
from __future__ import annotations

import re

import numpy as np

from . import core

MODES = {"CAS": core.CYAN, "AUT": core.OK, "MAN": core.WARN}
ROLE = {"green": "pv", "cyan": "sp", "amber": "out"}


def read_digits(a: np.ndarray, wl: dict):
    """Ghost-free 7-seg reader: split glyphs on empty columns, then sample the 7 segment positions
    inside each glyph box (a narrow glyph is a right-aligned '1', a short one a '-')."""
    M = a.max(-1).astype(float)
    sub = M[wl["y0"] + 2:wl["y1"] - 1, wl["x0"] + 2:wl["x1"] - 1]
    on = sub > float(np.median(sub)) + 60
    ys, xs = np.nonzero(on)
    if len(ys) < 10:
        raise core.Abstain("empty-well")
    oy, h = ys.min(), ys.max() - ys.min() + 1
    cols = on.any(0)
    runs, x = [], 0
    while x < len(cols):
        if cols[x]:
            x1 = x
            while x1 < len(cols) and cols[x1]:
                x1 += 1
            runs.append((x, x1))
            x = x1
        else:
            x += 1
    W = max(b - a_ for a_, b in runs)
    t = max(2, int(0.08 * h))
    rows = {"a": oy + t, "g": oy + h // 2, "d": oy + h - 1 - t, "u": oy + round(0.29 * h), "l": oy + round(0.70 * h)}
    out = ""
    for gx0, gx1 in runs:
        if gx1 - gx0 < 0.6 * W and not on[oy:oy + h // 3, gx0:gx1].any() and not on[oy + 2 * h // 3:oy + h, gx0:gx1].any():
            out += "-"
            continue
        L, R, C = gx1 - W + t, gx1 - 1 - t, gx1 - W // 2 - 1
        pts = {"a": (C, rows["a"]), "g": (C, rows["g"]), "d": (C, rows["d"]), "f": (L, rows["u"]),
               "b": (R, rows["u"]), "e": (L, rows["l"]), "c": (R, rows["l"])}
        lit = {k for k, (px, py) in pts.items() if 0 <= px < on.shape[1] and on[py, max(0, px - 1):px + 2].any()}
        ch = core.SEG_LOOKUP.get(frozenset(lit))
        if ch is None:
            raise core.Abstain(f"bad-digit {sorted(lit)}")
        out += ch
    try:
        return int(out)
    except ValueError:
        raise core.Abstain(f"bad-number {out}")


def parse(a: np.ndarray):
    wells = core.find_wells(a)
    if not wells:
        raise core.Abstain("no-wells")
    g = core.lum(a)
    loops = []
    for wl in wells:
        if core.seg_colour(a, wl) != "green":
            continue
        cx = (wl["x0"] + wl["x1"]) / 2
        same = [v for v in wells if abs((v["x0"] + v["x1"]) / 2 - cx) < 30 and 0 <= v["y0"] - wl["y0"] < 180]
        lp = {"x": wl["x0"], "y": wl["y0"]}
        for v in same:
            lp[ROLE.get(core.seg_colour(a, v), "x")] = read_digits(a, v)
        if not {"pv", "sp", "out"} <= set(lp):
            raise core.Abstain("incomplete-plate")
        x0 = wl["x0"] - 42
        best = None
        for dx in range(-8, 9, 4):
            txt, sc, _ = core.ocr_box(g, (x0 + 4 + dx, wl["y0"] - 41, x0 + 180 + dx, wl["y0"] - 25),
                                      [(12, False), (13, False), (12, True), (13, True)], ["AA-999", "AA-999s"])
            if best is None or sc > best[1]:
                best = (txt, sc)
        if best[1] < 0.7:
            raise core.Abstain(f"tag-ocr {best}")
        lp["tag"] = best[0]
        band = a[wl["y0"]:min(a.shape[0], wl["y0"] + 400), max(0, x0):x0 + 190]
        lit = None
        for m, rgb in MODES.items():
            n = int((core.cdist(band, rgb) < 30).sum())
            if lit is None or n > lit[1]:
                lit = (m, n)
        if lit[1] < 150:
            raise core.Abstain("no-lit-mode")
        lp["mode"] = lit[0]
        loops.append(lp)
    if not loops:
        raise core.Abstain("no-loops")
    g = core.lum(a)
    for y in sorted({lp["y"] for lp in loops}):
        row = g[y - 27] < 70                       # the dark title bar above each faceplate
        bars, x = 0, 0
        while x < len(row):
            if row[x]:
                x1 = x
                while x1 < len(row) and row[x1]:
                    x1 += 1
                bars += (x1 - x) > 120
                x = x1
            x += 1
        if bars != sum(lp["y"] == y for lp in loops):
            raise core.Abstain(f"missed-plate {bars} bars")
    return loops


def solve(loops, q: str):
    d = lambda l: l["pv"] - l["sp"]
    tagged = {l["tag"]: l for l in loops}
    mode = re.search(r"\b(CAS|AUT|MAN) mode", q)
    m = mode.group(1) if mode else None
    num = re.search(r"by more than (\d+)", q)
    thr = int(num.group(1)) if num else None
    tags = core.tags_in(q)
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


def check(rgb: np.ndarray, task: dict):
    loops = parse(rgb)
    try:
        return solve(loops, task["question"]), {"loops": len(loops)}
    except KeyError as e:                          # asked tag not among the plates we read
        raise core.Abstain(f"tag-not-read {e}")
