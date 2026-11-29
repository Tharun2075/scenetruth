"""HMI annunciator window: one or two panels of tagged alarm tiles (red = ALARM, amber = WARN,
unlit = NORMAL) with numbered rows. The old grid / attribute-binding family is folded in here:
tag-to-position-to-colour binding is what three of the four templates test.

Templates: count tiles in a state (across both panels at d>=3), which tag is the one tile of a state in
a numbered row (row + colour binding), state of the tile right of a tag (spatial binding), and which
row has the most lit tiles (aggregate then compare).

Pixels: every tile's state is classified from its fill colour, its tag is OCR'd with the text polarity
that state implies, and row numbers are OCR'd from the row labels. ``render`` only gives tile boxes.
"""
from __future__ import annotations

from ..core import QA, Instance, Reject, options, pick
from . import _hmi as K

LEVELS = {1: (1, 3, 4), 2: (1, 4, 5), 3: (2, 4, 3), 4: (2, 4, 4), 5: (2, 5, 4)}  # panels, rows, cols
NORMAL = {"dark": (58, 64, 72), "light": (206, 210, 215)}
NORMAL_TEXT = {"dark": (156, 162, 170), "light": (84, 90, 98)}
FILL = {"ALARM": K.ALARM, "WARN": K.WARN}
TEXT = {"ALARM": (255, 255, 255), "WARN": (24, 24, 24)}
DESC = {"PT": ["HI PRESS", "LO PRESS"], "TT": ["HI TEMP", "LO TEMP"], "FT": ["LO FLOW", "HI FLOW"],
        "LT": ["HI LEVEL", "LO LEVEL"], "AT": ["HI H2S", "LO O2"], "ST": ["OVERSPEED", "LO SPEED"]}
TAG, LBL = 12, 11
STATES = ["ALARM", "WARN", "NORMAL"]


def _palette(theme):
    return {"ALARM": K.ALARM, "WARN": K.WARN, "NORMAL": NORMAL[theme]}


def _cells(facts, panels):
    return [c for p in panels for row in facts["panels"][p]["rows"] for c in row["tiles"]]


def answer(facts, params):
    q = params["q"]
    if q == "count":
        return sum(s == params["state"] for _, s in _cells(facts, params["panels"]))
    if q == "busiest":
        rows = facts["panels"][params["panel"]]["rows"]
        lit = [sum(s != "NORMAL" for _, s in r["tiles"]) for r in rows]
        best = max(lit)
        return rows[lit.index(best)]["n"] if lit.count(best) == 1 else None
    if q == "row_tag":
        row = next((r for r in facts["panels"][params["panel"]]["rows"] if r["n"] == params["row"]), None)
        hits = [t for t, s in (row["tiles"] if row else []) if s == params["state"]]
        return hits[0] if len(hits) == 1 else None
    for p in facts["panels"]:  # q == "right"
        for r in p["rows"]:
            for i, (t, _) in enumerate(r["tiles"][:-1]):
                if t == params["tag"]:
                    return r["tiles"][i + 1][1]
    return None


def _random_states(rng, n, d):
    p_alarm, p_warn = rng.uniform(0.15, 0.3), rng.uniform(0.15, 0.3)
    return [("ALARM" if r < p_alarm else "WARN" if r < p_alarm + p_warn else "NORMAL") for r in rng.random(n)]


def generate(rng, d):
    npan, nr, nc = LEVELS[d]
    theme = pick(rng, ["dark", "light"])
    th = K.THEMES[theme]
    used: set = set()
    names = ["A", "B"][:npan]
    prefixes = list(DESC)

    def fresh():
        return {"panels": [{"rows": [{"n": r + 1, "tiles": [[K.tag(rng, pick(rng, prefixes), used), s]
                                                          for s in _random_states(rng, nc, d)]}
                                     for r in range(nr)]} for _ in names]}

    facts = fresh()
    # guide: plant a row holding exactly one tile of a state, and a unique busiest row
    plant_p, plant_r = int(rng.integers(npan)), int(rng.integers(nr))
    plant_s = pick(rng, ["ALARM", "WARN"])
    busy_p = int(rng.integers(npan))
    for _ in range(40):
        for p in facts["panels"]:
            for r in p["rows"]:
                for i, s in enumerate(_random_states(rng, nc, d)):
                    r["tiles"][i][1] = s
        row = facts["panels"][plant_p]["rows"][plant_r]["tiles"]
        k = int(rng.integers(nc))
        for i, cell in enumerate(row):
            if i == k:
                cell[1] = plant_s
            elif cell[1] == plant_s:
                cell[1] = "NORMAL" if rng.random() < 0.6 else ("WARN" if plant_s == "ALARM" else "ALARM")
        if answer(facts, {"q": "busiest", "panel": busy_p}) is not None:
            break
    for p in facts["panels"]:
        for r in p["rows"]:
            r["tiles"] = [tuple(c) for c in r["tiles"]]

    # ---- render
    img, dr, (x0, y0, x1, y1) = K.chassis(rng, theme, K.plant_name(rng), "ANNUNCIATOR")
    gap = 8
    pw = (x1 - x0 - gap * (npan - 1)) // npan
    render = {"panels": []}
    for pi, name in enumerate(names):
        bx0 = x0 + pi * (pw + gap)
        box = (bx0, y0, bx0 + pw, y1)
        inner = K.panel(dr, box, th, f"ANNUNCIATOR {name}", cap_size=LBL)
        if pi == npan - 1:  # legend in the last caption strip
            lx = box[2] - 10
            for s in ["NORMAL", "WARN", "ALARM"]:
                lx -= K.mono_w(s, 10)
                K.draw_mono(dr, (lx, y0 + 6), s, 10, th["header_text"])
                dr.rectangle([lx - 14, y0 + 7, lx - 4, y0 + 17], fill=_palette(theme)[s], outline=(10, 10, 10))
                lx -= 22
        gx0, gy0, gx1, gy1 = inner[0] + 26, inner[1] + 8, inner[2] - 6, inner[3] - 6
        tw, tht = (gx1 - gx0) / nc, (gy1 - gy0) / nr
        prend = {"rows": []}
        for ri, row in enumerate(facts["panels"][pi]["rows"]):
            ty0 = int(gy0 + ri * tht)
            ty1 = int(gy0 + (ri + 1) * tht) - 5
            lxy = (inner[0] + 6, (ty0 + ty1) // 2 - K.line_h(LBL) // 2)
            K.draw_mono(dr, lxy, str(row["n"]), LBL, th["text"], bold=True)
            tiles = []
            for ci, (t, s) in enumerate(row["tiles"]):
                tx0 = int(gx0 + ci * tw)
                tx1 = int(gx0 + (ci + 1) * tw) - 5
                fill = FILL.get(s, NORMAL[theme])
                dr.rectangle([tx0 - 1, ty0 - 1, tx1 + 1, ty1 + 1], fill=(14, 16, 18))
                dr.rectangle([tx0, ty0, tx1, ty1], fill=fill)
                dr.line([(tx0, ty0), (tx1, ty0)], fill=tuple(min(255, c + 40) for c in fill))
                col = TEXT.get(s, NORMAL_TEXT[theme])
                desc = DESC[t[:2]][int(rng.integers(2))]
                hh = K.line_h(TAG) + 3 + K.line_h(9)
                cy = (ty0 + ty1) // 2 - hh // 2
                txy = ((tx0 + tx1) // 2 - K.mono_w("XX-999X", TAG) // 2, cy)
                K.draw_mono(dr, txy, t, TAG, col, bold=True)
                K.draw_mono(dr, ((tx0 + tx1) // 2 - K.mono_w(desc, 9) // 2, cy + K.line_h(TAG) + 3), desc, 9, col)
                tiles.append({"box": (tx0, ty0, tx1, ty1), "tag_xy": txy})
            prend["rows"].append({"label_xy": lxy, "tiles": tiles})
        render["panels"].append(prend)
    img, deg = K.degrade(img, rng, d)
    scene = {"theme": theme, "panels": facts["panels"], "names": names, "render": render, "degradation": deg}

    n_all = npan * nr * nc
    allp = list(range(npan))
    where = "on both panels" if npan > 1 else "on the panel"
    qas = []
    s = pick(rng, ["ALARM", "WARN"])
    qas.append(QA("count_state", f"How many annunciator tiles {where} are in {s} ({'red' if s == 'ALARM' else 'amber'})?",
                  "int", answer(facts, {"q": "count", "state": s, "panels": allp}),
                  params={"q": "count", "state": s, "panels": allp,
                          "axes": K.axes("colour", 1, n_all, npan > 1, False, deg)}))
    pn = f" of ANNUNCIATOR {names[plant_p]}" if npan > 1 else ""
    row = facts["panels"][plant_p]["rows"][plant_r]
    rt = answer(facts, {"q": "row_tag", "panel": plant_p, "row": row["n"], "state": plant_s})
    qas.append(QA("row_state_tag", f"In row {row['n']}{pn}, which tile is in {plant_s}?", "choice", rt,
                  choices=options(rng, rt, [t for t, _ in row["tiles"]]),
                  params={"q": "row_tag", "panel": plant_p, "row": row["n"], "state": plant_s,
                          "axes": K.axes("text+colour", 2, n_all, False, False, deg)}))
    pp = int(rng.integers(npan))
    rr = pick(rng, facts["panels"][pp]["rows"])
    ci = int(rng.integers(nc - 1))
    t = rr["tiles"][ci][0]
    qas.append(QA("right_neighbour", f"What state is the tile directly to the right of {t}?", "choice",
                  rr["tiles"][ci + 1][1], choices=STATES,
                  params={"q": "right", "tag": t, "axes": K.axes("text+colour", 2, n_all, False, False, deg)}))
    b = answer(facts, {"q": "busiest", "panel": busy_p})
    if b is not None:
        pn = f" of ANNUNCIATOR {names[busy_p]}" if npan > 1 else ""
        qas.append(QA("busiest_row", f"Which row number{pn} has the most lit tiles (ALARM or WARN)?", "int", b,
                      params={"q": "busiest", "panel": busy_p,
                              "axes": K.axes("colour", nc, n_all, False, False, deg)}))
    if len(qas) < 3:
        raise Reject("too few questions")
    return Instance(image=img, scene=scene, qas=qas)


def measure(arr, scene, mask):
    theme = scene["theme"]
    pal = _palette(theme)
    bright_label = theme == "dark"
    panels, seen = [], set()
    for prend in scene["render"]["panels"]:
        rows = []
        for row in prend["rows"]:
            n = K.read_mono(arr, row["label_xy"], 1, LBL, bright_label, bold=True, pattern="9")
            if not n or not n.isdigit():
                return None
            tiles = []
            for tl in row["tiles"]:
                x0, y0, x1, y1 = tl["box"]
                s = K.classify(K.patch(arr, x0 + 5, y1 - 5, 2), pal, 100)
                if s is None:
                    return None
                bright = s == "ALARM" or (s == "NORMAL" and theme == "dark")
                t = K.read_tag(arr, tl["tag_xy"], TAG, bright, bold=True)
                if t is None or t in seen:
                    return None
                seen.add(t)
                tiles.append((t, s))
            rows.append({"n": int(n), "tiles": tiles})
        panels.append({"rows": rows})
    return {"panels": panels}
