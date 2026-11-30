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

LEVELS = {1: (1, 3, 4), 2: (1, 4, 5), 3: (2, 4, 3), 4: (2, 4, 4), 5: (2, 5, 4),  # panels, rows, cols
          6: (3, 4, 3), 7: (3, 5, 3), 8: (3, 6, 3),
          11: (3, 7, 4), 12: (3, 8, 4), 13: (3, 8, 5), 14: (3, 10, 5)}  # d11+: bigger screen, same tile size  # d>=6: three panels, cross-panel reasoning, pop-ups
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
    if q in DEEP_Q:
        return _deep_answer(facts, params)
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
    if d >= 6:
        return _generate_deep(rng, d)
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
    panels, seen, unack = [], set(), []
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
                if _covered(tl["box"], scene["render"].get("popups", [])):
                    tiles.append((None, s))  # tag hidden under a pop-up; its state strip is still read
                    continue
                bright = s == "ALARM" or (s == "NORMAL" and theme == "dark")
                t = K.read_tag(arr, tl["tag_xy"], TAG, bright, bold=True)
                if t is None or t in seen:
                    return None
                seen.add(t)
                tiles.append((t, s))
                if "pip" in tl and s != "NORMAL":  # d>=13: corner pip = white square, read as local contrast
                    px, py = tl["pip"]
                    c = min(K.patch(arr, px, py, 1)) - min(K.patch(arr, px - 10, py, 1))
                    if 30 <= c <= 90:
                        return None
                    if c > 90:
                        unack.append([len(panels), len(rows), len(tiles) - 1])
            rows.append({"n": int(n), "tiles": tiles})
        panels.append({"rows": rows})
    pips = any("pip" in tl for prend in scene["render"]["panels"] for row in prend["rows"] for tl in row["tiles"])
    return {"panels": panels, "unack": unack} if pips else {"panels": panels}


# ---------------------------------------------------------------- d>=6: three panels, cross-panel reasoning
DEEP_Q = {"aligned", "tag_row", "busiest_panel", "exactly_one", "prefix_lit", "prefix_lone", "unack_prefix", "unack_lone"}
PIP = 6  # d>=13: white corner pip (6x6 px) marks an UNACKNOWLEDGED lit tile
PANEL_NAMES = ["A", "B", "C"]
POPUP_TEXT = [("ACK PENDING", "F9 = SILENCE HORN"), ("SHIFT NOTE", "CHECK LOOP TUNING"),
              ("COMMS WARN", "RTU-4 POLL SLOW"), ("ACK PENDING", "SUPV CALLED")]


def _lit(s):
    return s != "NORMAL"


def _grid(facts, p):
    return [[s for _, s in r["tiles"]] for r in facts["panels"][p]["rows"]]


def _covered(box, popups):
    return any(box[0] <= q[2] and q[0] <= box[2] and box[1] <= q[3] and q[1] <= box[3] for q in popups)


def _deep_answer(facts, params):
    q = params["q"]
    if q == "aligned":  # tiles on panel Q in state S whose same-position tile on panel P is lit
        gp, gq = _grid(facts, params["p"]), _grid(facts, params["qp"])
        return sum(_lit(a) and b == params["state"] for ra, rb in zip(gp, gq) for a, b in zip(ra, rb))
    if q == "exactly_one":  # positions lit on exactly one of the three panels
        grids = [_grid(facts, p) for p in range(len(facts["panels"]))]
        return sum(sum(_lit(g[r][c]) for g in grids) == 1
                   for r in range(len(grids[0])) for c in range(len(grids[0][0])))
    if q == "prefix_lit":  # d>=11: lit tiles on all panels whose tag starts with one of two prefixes
        cells = [c for p in facts["panels"] for r in p["rows"] for c in r["tiles"]]
        if any(t is None and _lit(s) for t, s in cells):
            return None  # a lit tile whose tag is hidden: the count cannot be read off the screen
        return sum(_lit(s) and t[:2] in params["prefixes"] for t, s in cells)
    if q == "prefix_lone":  # d>=13: as prefix_lit, but the same row+column must be NORMAL on both other panels
        ps = facts["panels"]
        if any(t is None and _lit(s) for p in ps for r in p["rows"] for t, s in r["tiles"]):
            return None
        return sum(_lit(s) and t[:2] in params["prefixes"]
                   and not any(_lit(ps[o]["rows"][ri]["tiles"][ci][1]) for o in range(len(ps)) if o != pi)
                   for pi, p in enumerate(ps) for ri, r in enumerate(p["rows"]) for ci, (t, s) in enumerate(r["tiles"]))
    if q in ("unack_prefix", "unack_lone"):  # d>=13: UNACK tiles (corner pip) with a tag prefix [and lone position]
        ps, un = facts["panels"], {tuple(u) for u in facts.get("unack", [])}
        if any(t is None and _lit(s) for p in ps for r in p["rows"] for t, s in r["tiles"]):
            return None
        return sum((pi, ri, ci) in un and _lit(s) and t[:2] in params["prefixes"]
                   and (q == "unack_prefix" or not any(_lit(ps[o]["rows"][ri]["tiles"][ci][1]) for o in range(len(ps)) if o != pi))
                   for pi, p in enumerate(ps) for ri, r in enumerate(p["rows"]) for ci, (t, s) in enumerate(r["tiles"]))
    if q == "tag_row":  # find a tag, then count lit tiles in the same row number on the other panels
        for pi, p in enumerate(facts["panels"]):
            for r in p["rows"]:
                if any(t == params["tag"] for t, _ in r["tiles"]):
                    return sum(_lit(s) for pj, p2 in enumerate(facts["panels"]) if pj != pi
                               for r2 in p2["rows"] if r2["n"] == r["n"] for _, s in r2["tiles"])
        return None
    # q == "busiest_panel": on the panel with the most lit tiles, how many are in state S
    lit = [sum(_lit(s) for row in _grid(facts, p) for s in row) for p in range(len(facts["panels"]))]
    best = max(lit)
    if lit.count(best) != 1:
        return None
    return sum(s == params["state"] for row in _grid(facts, lit.index(best)) for s in row)


def _generate_deep(rng, d):
    npan, nr, nc = LEVELS[d]
    theme = pick(rng, ["dark", "light"])
    th = K.THEMES[theme]
    used: set = set()
    names = PANEL_NAMES[:npan]
    prefixes = list(DESC)
    p_alarm, p_warn = rng.uniform(0.2, 0.32), rng.uniform(0.2, 0.32)

    def states(n):
        return [("ALARM" if r < p_alarm else "WARN" if r < p_alarm + p_warn else "NORMAL") for r in rng.random(n)]

    facts = {"panels": [{"rows": [{"n": r + 1, "tiles": [[K.tag(rng, pick(rng, prefixes), used), "NORMAL"]
                                                         for _ in range(nc)]} for r in range(nr)]} for _ in names]}
    if d >= 13:  # uniform answer: the UNACK count is drawn first, states and pips rejection-sampled to it
        uq = "unack_prefix" if d == 13 else "unack_lone"
        upre = sorted(pick(rng, prefixes, 2 if d == 13 else 3))
        target = int(rng.integers(5, 14)) if d == 13 else int(rng.integers(2, 9))
        p_un = rng.uniform(0.35, 0.65)
        for _ in range(400):
            for p in facts["panels"]:
                for r in p["rows"]:
                    for cell, s in zip(r["tiles"], states(nc)):
                        cell[1] = s
            facts["unack"] = [[pi, ri, ci] for pi, p in enumerate(facts["panels"]) for ri, r in enumerate(p["rows"])
                              for ci, (_, s), u in zip(range(nc), r["tiles"], rng.random(nc)) if _lit(s) and u < p_un]
            if _deep_answer(facts, {"q": uq, "prefixes": upre}) == target:
                break
        else:
            raise Reject("unack count target")
    else:
        for _ in range(40):  # guide: a unique busiest panel, so that template is always asked
            for p in facts["panels"]:
                for r in p["rows"]:
                    for cell, s in zip(r["tiles"], states(nc)):
                        cell[1] = s
            if _deep_answer(facts, {"q": "busiest_panel", "state": "ALARM"}) is not None:
                break
    for p in facts["panels"]:
        for r in p["rows"]:
            r["tiles"] = [tuple(c) for c in r["tiles"]]

    # ---- render
    sw, sh = (K.W + 256 * (nc - 3), K.H + 64 * (nr - 6)) if d >= 11 else (K.W, K.H)
    img, dr, (x0, y0, x1, y1) = K.chassis(rng, theme, K.plant_name(rng), "ANNUNCIATOR", w=sw, h=sh)
    gap = 8
    pw = (x1 - x0 - gap * (npan - 1)) // npan
    lx = sw - 10  # legend in the footer (the caption strips are too narrow for three panels)
    fy = sh - K.FOOTER_H
    for s in ["NORMAL", "WARN", "ALARM"]:
        lx -= K.mono_w(s, 10)
        K.draw_mono(dr, (lx, fy + 7), s, 10, th["header_text"])
        dr.rectangle([lx - 14, fy + 7, lx - 4, fy + 17], fill=_palette(theme)[s], outline=(10, 10, 10))
        lx -= 22
    if d >= 13:  # legend: a lit swatch with the corner pip = UNACK
        lx -= K.mono_w("UNACK", 10)
        K.draw_mono(dr, (lx, fy + 7), "UNACK", 10, th["header_text"])
        dr.rectangle([lx - 20, fy + 4, lx - 4, fy + 20], fill=_palette(theme)["ALARM"], outline=(10, 10, 10))
        dr.rectangle([lx - 12, fy + 6, lx - 7, fy + 11], fill=(255, 255, 255))
        lx -= 28
    unack = {tuple(u) for u in facts.get("unack", [])}
    render = {"panels": [], "popups": []}
    for pi, name in enumerate(names):
        bx0 = x0 + pi * (pw + gap)
        inner = K.panel(dr, (bx0, y0, bx0 + pw, y1), th, f"ANNUNCIATOR {name}", cap_size=LBL)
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
                tile = {"box": (tx0, ty0, tx1, ty1), "tag_xy": txy}
                if d >= 13:
                    if (pi, ri, ci) in unack:
                        dr.rectangle([tx1 - 2 - PIP, ty0 + 2, tx1 - 3, ty0 + 1 + PIP], fill=(255, 255, 255))
                    tile["pip"] = (tx1 - 3 - PIP // 2, ty0 + 1 + PIP // 2)
                tiles.append(tile)
            prend["rows"].append({"label_xy": lxy, "tiles": tiles})
        render["panels"].append(prend)
    # pop-up notes over the TOP of two tiles in one row: tags hidden, the state colour strip stays visible
    spots = [(int(p), int(r)) for p, r in zip(rng.permutation(npan), rng.integers(0, nr, npan))][:d - 6]
    for p, r in spots:
        c = int(rng.integers(nc - 1))
        if d >= 11:  # hard levels count tags across every panel: pop-ups only hide tags of unlit tiles
            ok = [k for k in range(nc - 1) if not any(_lit(facts["panels"][p]["rows"][r]["tiles"][j][1])
                                                     for j in (k, k + 1))]
            if not ok:
                continue
            c = ok[c % len(ok)]
        row = render["panels"][p]["rows"][r]["tiles"]
        a, b = row[c]["box"], row[c + 1]["box"]
        box = (a[0] + 12, a[1] - 3, b[2] - 8, a[1] + int(0.58 * (a[3] - a[1])))
        dr.rectangle([box[0] + 3, box[1] + 3, box[2] + 3, box[3] + 3], fill=(8, 8, 10))
        dr.rectangle(box, fill=th["face"], outline=th["accent"], width=2)
        dr.rectangle([box[0] + 2, box[1] + 2, box[2] - 2, box[1] + 2 + K.line_h(9)], fill=th["header"])
        t1, t2 = POPUP_TEXT[int(rng.integers(len(POPUP_TEXT)))]
        room = max(4, (box[2] - box[0] - 8) // K.pitch(9))
        K.draw_mono(dr, (box[0] + 5, box[1] + 2), t1[:room], 9, th["header_text"], bold=True)
        K.draw_mono(dr, (box[0] + 5, box[1] + 5 + K.line_h(9)), t2[:room], 9, th["text"])
        render["popups"].append(box)
    img, deg = K.degrade(img, rng, d)
    scene = {"theme": theme, "panels": facts["panels"], "names": names, "render": render, "degradation": deg}

    n_all = npan * nr * nc
    if d >= 13:  # one UNACK-pip question: corner marker AND tag prefix [AND lone position across panels]
        scene["unack"] = facts["unack"]
        cells = [(t, s) for p in facts["panels"] for r in p["rows"] for t, s in r["tiles"]]
        lone = "" if d == 13 else " AND whose tile at the same row and column is NORMAL (not lit) on both other panels"
        return Instance(image=img, scene=scene, qas=[QA(
            uq + "_count", "A lit tile (ALARM or WARN) with a small white square in its top-right corner is "
            "UNACKNOWLEDGED (see the UNACK legend). Look at all three annunciator panels together. How many "
            f"UNACKNOWLEDGED tiles have a tag starting with {' or '.join(upre)}{lone}?", "int", target,
            params={"q": uq, "prefixes": upre, "axes": K.axes("text+colour", n_all, n_all, True, False, deg),
                    "margin_px": PIP, "near_n": sum(_lit(s) and t[:2] in upre for t, s in cells)})])
    qas = []
    pp, qp = [int(i) for i in rng.permutation(npan)[:2]]
    s = pick(rng, ["ALARM", "WARN"])
    prm = {"q": "aligned", "p": pp, "qp": qp, "state": s}
    qas.append(QA("aligned_count", f"How many tiles on ANNUNCIATOR {names[qp]} are in {s} and sit at the same row "
                  f"and column position as a lit tile (ALARM or WARN) on ANNUNCIATOR {names[pp]}?", "int",
                  _deep_answer(facts, prm),
                  params={**prm, "axes": K.axes("colour", 2 * nr * nc, n_all, True, False, deg)}))
    visible = [(p, r, c) for p in range(npan) for r in range(nr) for c in range(nc)
               if not _covered(render["panels"][p]["rows"][r]["tiles"][c]["box"], render["popups"])]
    p, r, c = visible[int(rng.integers(len(visible)))]
    t = facts["panels"][p]["rows"][r]["tiles"][c][0]
    prm = {"q": "tag_row", "tag": t}
    qas.append(QA("tag_row_cross", f"Find tile {t}. On the OTHER two annunciator panels, how many tiles in the "
                  f"same row number as {t} are lit (ALARM or WARN)?", "int", _deep_answer(facts, prm),
                  params={**prm, "axes": K.axes("text+colour", 1 + 2 * nc, n_all, True, False, deg)}))
    s = pick(rng, ["ALARM", "WARN"])
    prm = {"q": "busiest_panel", "state": s}
    bp = _deep_answer(facts, prm)
    if bp is not None:
        qas.append(QA("busiest_panel_state", "On the annunciator panel with the most lit tiles (ALARM or WARN), "
                      f"how many tiles are in {s}?", "int", bp,
                      params={**prm, "axes": K.axes("colour", n_all, n_all, True, False, deg)}))
    if d >= 8:
        prm = {"q": "exactly_one"}
        qas.append(QA("exactly_one_lit", "Line the three annunciator panels up by row and column position. At how "
                      "many positions is the tile lit (ALARM or WARN) on exactly one of the three panels?", "int",
                      _deep_answer(facts, prm),
                      params={**prm, "axes": K.axes("colour", n_all, n_all, True, False, deg)}))
    if d >= 11:  # hard levels: one cross-panel join (state AND tag prefix over every tile on all panels)
        pre = sorted(pick(rng, prefixes, 2))
        prm = {"q": "prefix_lit", "prefixes": pre}
        n = _deep_answer(facts, prm)
        if n is None or n < 6:
            raise Reject("prefix count unreadable or too small")
        if d >= 13:  # add a cross-panel position join on top of the tag/state filter
            prm = {"q": "prefix_lone", "prefixes": pre}
            m = _deep_answer(facts, prm)
            if m is None or m < 3 or n - m < 2:
                raise Reject("lone count too thin")
            return Instance(image=img, scene=scene, qas=[QA(
                "prefix_lone_count", "Look at all three annunciator panels together. Count the lit tiles (ALARM or "
                f"WARN) whose tag starts with {pre[0]} or {pre[1]} AND whose tile at the same row and column is "
                "NORMAL (not lit) on both other panels. How many such tiles are there?", "int", m,
                params={**prm, "axes": K.axes("text+colour", n_all, n_all, True, False, deg)})])
        return Instance(image=img, scene=scene, qas=[QA(
            "prefix_lit_count", "Look at all three annunciator panels together. How many lit tiles (ALARM or WARN) "
            f"have a tag starting with {pre[0]} or {pre[1]}?", "int", n,
            params={**prm, "axes": K.axes("text+colour", n_all, n_all, True, False, deg)})])
    if len(qas) < 3:
        raise Reject("too few questions")
    return Instance(image=img, scene=scene, qas=qas)
