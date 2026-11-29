"""HMI P&ID line-up screen: a pump feeds a supply header; horizontal process lines carry tagged
actuated valves (bow-tie symbols, green = OPEN, red = CLOSED, amber = FAULT) to destination vessels;
crossover lines with their own valves join neighbouring lines.

Templates: one valve's state (tag -> symbol colour), valves not open on the line to one vessel
(per-line counting), how many vessels can receive flow (graph reachability through crossovers), and
which single closed valve would restore flow to a starved vessel (counterfactual routing).

Pixels: every valve tag and vessel tag is OCR'd; each valve state is classified from the symbol's fill
colour. ``render`` only gives where valves, labels and vessels sit and which pipe a valve is on.
"""
from __future__ import annotations

import numpy as np

from ..core import QA, Instance, Reject, options, pick
from . import _hmi as K

COLS = [172, 312, 452, 592]           # valve columns on the process lines
GAPS = [242, 382, 522]                # crossover positions (between columns)
HEADER_X, DEST_X0, DEST_X1 = 104, 650, 752
TAG = 12
STATE_RGB = {"OPEN": K.OK, "CLOSED": K.ALARM, "FAULT": K.WARN}
LEVELS = {1: dict(lines=2, nv=(2, 2), cross=(0, 0), fault=False, decor=False),
          2: dict(lines=3, nv=(2, 3), cross=(0, 1), fault=False, decor=False),
          3: dict(lines=4, nv=(2, 4), cross=(1, 2), fault=False, decor=True),
          4: dict(lines=4, nv=(3, 4), cross=(2, 3), fault=True, decor=True),
          5: dict(lines=5, nv=(3, 4), cross=(3, 4), fault=True, decor=True)}
DEST_PREFIX = ["TK", "RX", "VS", "HX", "DR"]
OUTLINE = {"dark": (10, 12, 15), "light": (20, 24, 28)}


# ---------------------------------------------------------------- graph (shared by both fact sets)
def _seg(cols, x):
    return sum(c < x for c in cols)


def _reachable(facts, override=None):
    """Destinations (vessel tags) reachable from the header through OPEN valves."""
    st = dict(facts["state"])
    if override:
        st[override] = "OPEN"
    adj: dict = {}

    def link(a, b):
        adj.setdefault(a, set()).add(b)
        adj.setdefault(b, set()).add(a)

    for i, ln in enumerate(facts["lines"]):
        link("H", (i, 0))
        for j, (tag, _) in enumerate(ln["valves"]):
            if st[tag] == "OPEN":
                link((i, j), (i, j + 1))
    for cr in facts["cross"]:
        if st[cr["tag"]] == "OPEN":
            a, b, x = cr["a"], cr["b"], cr["x"]
            link((a, _seg([c for _, c in facts["lines"][a]["valves"]], x)),
                 (b, _seg([c for _, c in facts["lines"][b]["valves"]], x)))
    seen, todo = {"H"}, ["H"]
    while todo:
        for nb in adj.get(todo.pop(), ()):
            if nb not in seen:
                seen.add(nb)
                todo.append(nb)
    return {ln["dest"] for i, ln in enumerate(facts["lines"]) if (i, len(ln["valves"])) in seen}


def _fixes(facts, dest):
    return [t for t, s in facts["state"].items() if s == "CLOSED" and dest in _reachable(facts, t)]


def answer(facts, params):
    q = params["q"]
    if q == "state":
        return facts["state"].get(params["tag"])
    if q == "reach":
        return len(_reachable(facts))
    line = next((ln for ln in facts["lines"] if ln["dest"] == params["dest"]), None)
    if line is None:
        return None
    if q == "not_open":
        return sum(facts["state"][t] != "OPEN" for t, _ in line["valves"])
    fx = _fixes(facts, params["dest"])  # q == "fix"
    return fx[0] if len(fx) == 1 and params["dest"] not in _reachable(facts) else None


# ---------------------------------------------------------------- drawing
def _valve(d, cx, cy, state, theme, vertical=False):
    col, ol = STATE_RGB[state], OUTLINE[theme]
    a, b = 11, 9
    if vertical:
        tris = [[(cx - b, cy - a), (cx + b, cy - a), (cx, cy)], [(cx - b, cy + a), (cx + b, cy + a), (cx, cy)]]
    else:
        tris = [[(cx - a, cy - b), (cx - a, cy + b), (cx, cy)], [(cx + a, cy - b), (cx + a, cy + b), (cx, cy)]]
    for t in tris:
        d.polygon(t, fill=col, outline=ol)
    if not vertical:  # actuator stem + diaphragm head
        d.line([(cx, cy), (cx, cy - 13)], fill=ol, width=2)
        d.rectangle([cx - 7, cy - 19, cx + 7, cy - 13], fill=(150, 156, 162), outline=ol)


def _legend_bowtie(d, cx, cy, col, ol):
    d.polygon([(cx - 7, cy - 5), (cx - 7, cy + 5), (cx, cy)], fill=col, outline=ol)
    d.polygon([(cx + 7, cy - 5), (cx + 7, cy + 5), (cx, cy)], fill=col, outline=ol)


def generate(rng, d):
    L = LEVELS[d]
    theme = pick(rng, ["dark", "light"])
    th = K.THEMES[theme]
    nl = L["lines"]
    used: set = set()
    lines = []
    for i in range(nl):
        nv = int(rng.integers(L["nv"][0], L["nv"][1] + 1))
        cols = sorted(pick(rng, COLS, nv))
        lines.append({"dest": K.tag(rng, pick(rng, DEST_PREFIX), used),
                      "valves": [(K.tag(rng, "XV", used), c) for c in cols]})
    cross, taken = [], set()
    for _ in range(int(rng.integers(L["cross"][0], L["cross"][1] + 1))):
        for _ in range(20):
            a, g = int(rng.integers(nl - 1)), pick(rng, GAPS)
            if (a, g) not in taken and (a - 1, g) not in taken and (a + 1, g) not in taken:
                taken.add((a, g))
                cross.append({"tag": K.tag(rng, "XV", used), "a": a, "b": a + 1, "x": g})
                break
    all_tags = [t for ln in lines for t, _ in ln["valves"]] + [c["tag"] for c in cross]
    p_open = float(rng.uniform(0.5, 0.75))

    def draw_states():
        st = {}
        for t in all_tags:
            r = rng.random()
            st[t] = "FAULT" if (L["fault"] and r < 0.08) else ("OPEN" if r < p_open else "CLOSED")
        return st

    facts = {"lines": lines, "cross": cross, "state": draw_states()}
    # guide: plant one starved vessel with exactly one single-valve fix (the counterfactual template)
    target = None
    for _ in range(40):
        cand = [ln["dest"] for ln in lines if ln["dest"] not in _reachable(facts) and len(_fixes(facts, ln["dest"])) == 1]
        if cand and len(_reachable(facts)) >= 1:
            target = pick(rng, cand)
            break
        facts["state"] = draw_states()
    state = facts["state"]

    # ---- render
    img, dr, (x0, y0, x1, y1) = K.chassis(rng, theme, K.plant_name(rng), "LINE-UP")
    box = (x0, y0, x1, y1)
    inner = K.panel(dr, box, th, "PROCESS LINE-UP", cap_size=11)
    ol = OUTLINE[theme]
    # legend in the caption strip
    lx = x1 - 12
    for s in (["FAULT"] if L["fault"] else []) + ["CLOSED", "OPEN"]:
        lx -= K.mono_w(s, 10)
        K.draw_mono(dr, (lx, y0 + 6), s, 10, th["header_text"])
        _legend_bowtie(dr, lx - 11, y0 + 12, STATE_RGB[s], ol)
        lx -= 30
    top, bot = inner[1] + 52, inner[3] - 26
    ys = [int(round(top + (bot - top) * i / max(nl - 1, 1))) for i in range(nl)] if nl > 1 else [(top + bot) // 2]
    pw = 5
    pipe = th["pipe"]
    # source vessel, pump, header
    my = (ys[0] + ys[-1]) // 2
    vx0, vx1 = 16, 58
    dr.line([(vx1, my), (HEADER_X, my)], fill=pipe, width=pw)
    dr.line([(HEADER_X, ys[0]), (HEADER_X, ys[-1])], fill=pipe, width=pw)
    dr.rounded_rectangle([vx0, my - 46, vx1, my + 46], radius=14, fill=th["face"], outline=pipe, width=3)
    lvl = float(rng.uniform(0.3, 0.85))
    dr.rectangle([vx0 + 4, int(my + 42 - 84 * lvl), vx1 - 4, my + 40], fill=K.CYAN if theme == "dark" else (60, 140, 200))
    pump_tag = f"P-{int(rng.integers(101, 400))}"
    K.draw_mono(dr, (vx0 - 2, my - 66), pump_tag, 11, th["text"], bold=True)
    dr.ellipse([72, my - 11, 94, my + 11], fill=th["face"], outline=pipe, width=3)
    dr.polygon([(78, my - 6), (78, my + 6), (90, my)], fill=pipe)
    # process lines
    render = {"valves": [], "dests": []}
    for i, ln in enumerate(lines):
        y = ys[i]
        dr.line([(HEADER_X, y), (DEST_X0, y)], fill=pipe, width=pw)
    for cr in cross:
        dr.line([(cr["x"], ys[cr["a"]]), (cr["x"], ys[cr["b"]])], fill=pipe, width=pw)
    for i, ln in enumerate(lines):
        y = ys[i]
        dr.rectangle([DEST_X0, y - 15, DEST_X1, y + 15], fill=th["face"])
        K.bevel(dr, (DEST_X0, y - 15, DEST_X1, y + 15), th)
        dxy = (DEST_X0 + (DEST_X1 - DEST_X0 - K.mono_w("XX-999X", 13)) // 2, y - K.line_h(13) // 2)
        K.draw_mono(dr, dxy, ln["dest"], 13, th["text"], bold=True)
        render["dests"].append({"xy": dxy, "line": i})
        for t, c in ln["valves"]:
            _valve(dr, c, y, state[t], theme)
            txy = (c - K.mono_w("XV-999X", TAG) // 2, y - 21 - K.line_h(TAG))
            K.draw_mono(dr, txy, t, TAG, th["text"])
            render["valves"].append({"line": i, "x": c, "y": y, "tag_xy": txy, "v": False})
    for cr in cross:
        vy = int(ys[cr["a"]] + 0.4 * (ys[cr["b"]] - ys[cr["a"]]))  # upper part: label clears the lower line's tags
        _valve(dr, cr["x"], vy, state[cr["tag"]], theme, vertical=True)
        txy = (cr["x"] + 14, vy - K.line_h(TAG) // 2)
        K.draw_mono(dr, txy, cr["tag"], TAG, th["text"])
        render["valves"].append({"a": cr["a"], "b": cr["b"], "x": cr["x"], "y": vy, "tag_xy": txy, "v": True})
    # decor: local pressure indicators under pipe segments that no crossover uses
    if L["decor"]:
        for i in range(nl):
            for g in GAPS:
                if (i, g) in taken or rng.random() < 0.55:
                    continue
                s = f"{rng.uniform(0.5, 9.5):.1f} BAR"
                bx = g - K.mono_w(s, 10) // 2 - 4
                dr.rectangle([bx, ys[i] + 10, bx + K.mono_w(s, 10) + 8, ys[i] + 10 + K.line_h(10) + 4], fill=th["well"])
                K.draw_mono(dr, (bx + 4, ys[i] + 12), s, 10, K.CYAN)
    img, deg = K.degrade(img, rng, d)
    scene = {"theme": theme, "pump": pump_tag, "lines": lines, "cross": cross, "state": state,
             "render": render, "degradation": deg}

    nv_all = len(all_tags)
    qas = []
    t = pick(rng, all_tags)
    states = ["OPEN", "CLOSED"] + (["FAULT"] if L["fault"] else [])
    qas.append(QA("valve_state", f"What state does valve {t} show (see the legend)?", "choice", state[t],
                  choices=states, params={"q": "state", "tag": t, "axes": K.axes("colour", 1, nv_all, False, False, deg)}))
    ln = pick(rng, lines)
    word = "closed or in fault" if L["fault"] else "closed"
    qas.append(QA("not_open_on_line", f"How many valves on the horizontal line that feeds {ln['dest']} are {word}? "
                  "(do not count crossover valves)", "int", answer(facts, {"q": "not_open", "dest": ln["dest"]}),
                  params={"q": "not_open", "dest": ln["dest"],
                          "axes": K.axes("colour", len(ln["valves"]), nv_all, False, False, deg)}))
    qas.append(QA("reachable_count", f"With the valves as shown, how many destination vessels can receive flow "
                  f"from pump {pump_tag}? Flow passes only OPEN valves; crossover lines count.", "int",
                  answer(facts, {"q": "reach"}),
                  params={"q": "reach", "axes": K.axes("topology", nl + len(cross), nv_all, bool(cross), False, deg)}))
    if target is not None:
        fx = _fixes(facts, target)[0]
        closed = [x for x in all_tags if state[x] == "CLOSED"]
        qas.append(QA("restore_flow", f"{target} receives no flow. Which ONE closed valve, if opened, would let "
                      f"flow from {pump_tag} reach it?", "choice", fx, choices=options(rng, fx, closed),
                      params={"q": "fix", "dest": target, "axes": K.axes("topology", 3, nv_all, bool(cross), False, deg)}))
    if not qas:
        raise Reject("no questions")
    return Instance(image=img, scene=scene, qas=qas)


# ---------------------------------------------------------------- pixels
def measure(arr, scene, mask):
    bright = scene["theme"] == "dark"
    rend = scene["render"]
    dests = []
    for dd in rend["dests"]:
        t = K.read_tag(arr, dd["xy"], 13, bright, bold=True)
        if t is None:
            return None
        dests.append(t)
    lines = [{"dest": t, "valves": []} for t in dests]
    cross, state = [], {}
    for v in rend["valves"]:
        t = K.read_tag(arr, v["tag_xy"], TAG, bright)
        if t is None or t in state:
            return None
        px = K.patch(arr, v["x"], v["y"] - 7, 2) if v["v"] else K.patch(arr, v["x"] - 7, v["y"], 2)
        s = K.classify(px, STATE_RGB, 95)
        if s is None:
            return None
        state[t] = s
        if v["v"]:
            cross.append({"tag": t, "a": v["a"], "b": v["b"], "x": v["x"]})
        else:
            lines[v["line"]]["valves"].append((t, v["x"]))
    return {"lines": lines, "cross": cross, "state": state}
