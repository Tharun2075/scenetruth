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
          5: dict(lines=5, nv=(3, 4), cross=(3, 4), fault=True, decor=True),
          # d6..d8: reasoning load (denser crossover graph, hop-overs, multi-hop questions), no more noise
          6: dict(lines=5, nv=(3, 4), cross=(4, 5), fault=True, decor=True, skip=0.0, p_fault=0.08,
                  min_open=1, fix_k=4, qs=("not_open", "reach", "fix", "min_open")),
          7: dict(lines=5, nv=(4, 4), cross=(5, 6), fault=True, decor=True, skip=0.35, p_fault=0.10,
                  min_open=2, fix_k=4, qs=("reach", "fix", "min_open", "isolate")),
          8: dict(lines=6, nv=(4, 4), cross=(6, 7), fault=True, decor=True, skip=0.4, p_fault=0.12,
                  min_open=2, fix_k=5, qs=("reach", "fix", "min_open", "isolate")),
          # d9..d10: two-condition counts over the whole graph, two-valve isolation, near-twin tags
          9: dict(lines=6, nv=(4, 4), cross=(6, 7), fault=True, decor=True, skip=0.4, p_fault=0.12,
                  min_open=2, fix_k=5, twin=0.3, qs=("fed_blocked", "isolate2", "dead_open", "reach")),
          10: dict(lines=6, nv=(4, 4), cross=(7, 8), fault=True, decor=True, skip=0.45, p_fault=0.12,
                   min_open=2, fix_k=5, twin=0.5, qs=("fed_blocked", "isolate2", "dead_open", "isolate"))}
# d11..d14 (hard): 7-8 lines on a taller screen (same 66-px line pitch), up to 12 crossovers, most tags twinned
for _d, (_nl, _cr, _tw, _q) in {11: (7, (8, 9), 0.5, "reach"), 12: (7, (9, 10), 0.6, "isolate"),
                                13: (8, (10, 11), 0.6, "reach"), 14: (8, (11, 12), 0.7, "isolate")}.items():
    LEVELS[_d] = dict(lines=_nl, nv=(4, 4), cross=_cr, fault=True, decor=True, skip=0.45, p_fault=0.12,
                      min_open=2, fix_k=5, twin=_tw, qs=("fed_blocked", "isolate2", "dead_open", _q))
# d14: one template per scene, its answer value picked first (the B27 d14 probe had 55% of answers = 1)
LEVELS[14]["spread"] = (1, 6)
# d14 lever (B27: Sonnet 75% with all four): only the two whole-graph counts, the templates Sonnet missed most
LEVELS[14]["qs"] = ("fed_blocked", "dead_open")
# draw weight per answer value 1..6 = 1 / (share that survived the state draw and gate, B27 100-item run),
# so the answers that reach the task file come out about flat instead of piling up on 4
LEVELS[14]["spread_w"] = (1 / 10, 1 / 22, 1 / 17, 1 / 27, 1 / 13, 1 / 11)
HOP = ("A crossover that hops over a line (semicircle bump) does NOT connect to it; a dot marks a real "
       "junction.")
DEST_PREFIX = ["TK", "RX", "VS", "HX", "DR"]
OUTLINE = {"dark": (10, 12, 15), "light": (20, 24, 28)}


# ---------------------------------------------------------------- graph (shared by both fact sets)
def _seg(cols, x):
    return sum(c < x for c in cols)


def _min3(pool, all_tags, correct):
    """Distractor pool with at least 2 entries (>= 3 options): a lone closed valve would make a 1-option
    question, so other valves on the drawing (open ones are wrong answers too) fill the gap."""
    others = [x for x in dict.fromkeys(pool) if x != correct]
    if len(others) >= 2:
        return pool
    return others + [x for x in all_tags if x != correct and x not in others][:2 - len(others)]


def _edges(facts):
    """(node_a, node_b, valve_tag or None): header taps, line valves, crossover valves."""
    out = []
    for i, ln in enumerate(facts["lines"]):
        out.append(("H", (i, 0), None))
        for j, (tag, _) in enumerate(ln["valves"]):
            out.append(((i, j), (i, j + 1), tag))
    for cr in facts["cross"]:
        a, b, x = cr["a"], cr["b"], cr["x"]
        out.append(((a, _seg([c for _, c in facts["lines"][a]["valves"]], x)),
                    (b, _seg([c for _, c in facts["lines"][b]["valves"]], x)), cr["tag"]))
    return out


def _reachable(facts, override=None, state=None):
    """Destinations (vessel tags) reachable from the header through OPEN valves.
    ``override`` opens one valve; ``state`` maps tags to replacement states."""
    seen = _seen(facts, override, state)
    return {ln["dest"] for i, ln in enumerate(facts["lines"]) if (i, len(ln["valves"])) in seen}


def _seen(facts, override=None, state=None):
    """Pipe nodes reachable from the header through OPEN valves."""
    st = dict(facts["state"])
    if override:
        st[override] = "OPEN"
    if state:
        st.update(state)
    adj: dict = {}
    for a, b, tag in _edges(facts):
        if tag is None or st[tag] == "OPEN":
            adj.setdefault(a, set()).add(b)
            adj.setdefault(b, set()).add(a)
    seen, todo = {"H"}, ["H"]
    while todo:
        for nb in adj.get(todo.pop(), ()):
            if nb not in seen:
                seen.add(nb)
                todo.append(nb)
    return seen


def _fixes(facts, dest):
    return [t for t, s in facts["state"].items() if s == "CLOSED" and dest in _reachable(facts, t)]


def _min_open(facts, dest):
    """Fewest CLOSED valves to open so flow reaches ``dest`` (0-1 BFS; FAULT never passes)."""
    st = facts["state"]
    end = next(((i, len(ln["valves"])) for i, ln in enumerate(facts["lines"]) if ln["dest"] == dest), None)
    if end is None:
        return None
    adj: dict = {}
    for a, b, tag in _edges(facts):
        s = "OPEN" if tag is None else st[tag]
        if s == "FAULT":
            continue
        w = int(s == "CLOSED")
        adj.setdefault(a, []).append((b, w))
        adj.setdefault(b, []).append((a, w))
    dist, todo = {"H": 0}, ["H"]
    while todo:  # small graph: relax until stable
        nxt = []
        for u in todo:
            for v, w in adj.get(u, ()):
                if dist[u] + w < dist.get(v, 1 << 30):
                    dist[v] = dist[u] + w
                    nxt.append(v)
        todo = nxt
    return dist.get(end)


def _loss(facts, tag):
    """Vessels that receive flow now and would lose it if ``tag`` were closed."""
    return len(_reachable(facts)) - len(_reachable(facts, state={tag: "CLOSED"}))


def _loss2(facts, a, b):
    """Vessels that receive flow now and would lose it if valves ``a`` and ``b`` were both closed."""
    return len(_reachable(facts)) - len(_reachable(facts, state={a: "CLOSED", b: "CLOSED"}))


def _dead_open(facts):
    """OPEN valves that flow cannot reach at all (neither side is fed)."""
    seen = _seen(facts)
    return sum(1 for a, _, tag in _edges(facts) if tag is not None and facts["state"][tag] == "OPEN" and a not in seen)


def _fed_blocked(facts):
    """Vessels that receive flow although their own horizontal line has a valve that is not OPEN."""
    reach = _reachable(facts)
    return sum(1 for ln in facts["lines"] if ln["dest"] in reach
               and any(facts["state"][t] != "OPEN" for t, _ in ln["valves"]))


def _twin(rng, t, used):
    """A near-identical tag: suffix letter added/dropped/changed, or the last two digits swapped."""
    base, suf = (t[:-1], t[-1]) if t[-1].isalpha() else (t, "")
    opts = [base + c for c in "ABC" if c != suf] + ([base] if suf else [])
    if base[-1] != base[-2]:
        opts.append(base[:-2] + base[-1] + base[-2] + suf)
    opts = [o for o in opts if o not in used]
    if not opts:
        return None
    o = pick(rng, opts)
    used.add(o)
    return o


def answer(facts, params):
    q = params["q"]
    if q == "state":
        return facts["state"].get(params["tag"])
    if q == "reach":
        return len(_reachable(facts))
    if q == "isolate":
        return _loss(facts, params["tag"]) if facts["state"].get(params["tag"]) == "OPEN" else None
    if q == "min_open":
        return _min_open(facts, params["dest"])
    if q == "isolate2":
        a, b = params["tags"]
        ok = facts["state"].get(a) == "OPEN" and facts["state"].get(b) == "OPEN"
        return _loss2(facts, a, b) if ok else None
    if q == "dead_open":
        return _dead_open(facts)
    if q == "fed_blocked":
        return _fed_blocked(facts)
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
    deep = d >= 6
    for _ in range(int(rng.integers(L["cross"][0], L["cross"][1] + 1)) if deep else 0):
        # d>=6: crossovers may stack on a shared line (dot = junction) or hop over one line (span 2)
        for _ in range(30):
            g = pick(rng, GAPS)
            span = 2 if (nl > 2 and rng.random() < L["skip"]) else 1
            a = int(rng.integers(nl - span))
            slots = {(s, g) for s in range(a, a + span)}
            if not slots & taken:
                taken |= slots
                cross.append({"tag": K.tag(rng, "XV", used), "a": a, "b": a + span, "x": g})
                break
    for _ in range(int(rng.integers(L["cross"][0], L["cross"][1] + 1)) if not deep else 0):
        for _ in range(20):
            a, g = int(rng.integers(nl - 1)), pick(rng, GAPS)
            if (a, g) not in taken and (a - 1, g) not in taken and (a + 1, g) not in taken:
                taken.add((a, g))
                cross.append({"tag": K.tag(rng, "XV", used), "a": a, "b": a + 1, "x": g})
                break
    if L.get("twin"):
        pool = [t for ln in lines for t, _ in ln["valves"]] + [c["tag"] for c in cross]
        for ln in lines:
            for j, (t, c) in enumerate(ln["valves"]):
                if rng.random() < L["twin"]:
                    tw = _twin(rng, pick(rng, [x for x in pool if x != t]), used)
                    if tw:
                        ln["valves"][j] = (tw, c)
        for cr in cross:
            if rng.random() < L["twin"]:
                tw = _twin(rng, pick(rng, [x for x in pool if x != cr["tag"]]), used)
                if tw:
                    cr["tag"] = tw
    all_tags = [t for ln in lines for t, _ in ln["valves"]] + [c["tag"] for c in cross]
    p_open = float(rng.uniform(0.5, 0.75))

    def draw_states():
        st = {}
        for t in all_tags:
            r = rng.random()
            st[t] = "FAULT" if (L["fault"] and r < L.get("p_fault", 0.08)) else ("OPEN" if r < p_open else "CLOSED")
        return st

    facts = {"lines": lines, "cross": cross, "state": draw_states()}
    # guide: plant one starved vessel with exactly one single-valve fix (the counterfactual template)
    target = None
    want = None
    if L.get("spread"):  # pick the template and its answer first, then draw states until they match
        lo, hi = L["spread"]
        q1 = pick(rng, list(L["qs"]))
        vals = list(range(lo + (q1 == "isolate2"), hi + 1))
        w = np.array(L["spread_w"][vals[0] - lo:], float)
        want = {"q": q1, "v": int(rng.choice(vals, p=w / w.sum()))}
    for _ in range(60 if deep and want is None else 400 if deep else 0):
        # d>=6: also need a vessel that takes >= min_open valve openings (multi-hop) and an OPEN valve
        # whose closure starves >= 1 vessel (the isolation template)
        reach = _reachable(facts)
        if "isolate2" in L["qs"]:  # d>=9: >=2 fed vessels, a fed vessel on a blocked line, a 2-valve cut
            opn = [t for t in all_tags if facts["state"][t] == "OPEN"]
            if len(reach) >= 2 and _fed_blocked(facts) >= 1 and \
                    any(_loss2(facts, a, b) >= 2 for i, a in enumerate(opn) for b in opn[i + 1:]) and \
                    (want is None or _planted(facts, opn, want)):
                break
            facts["state"] = draw_states()
            continue
        cand = [ln["dest"] for ln in lines if ln["dest"] not in reach and len(_fixes(facts, ln["dest"])) == 1]
        far = [ln["dest"] for ln in lines if (_min_open(facts, ln["dest"]) or 0) >= L["min_open"]]
        cut = [t for t in all_tags if facts["state"][t] == "OPEN" and _loss(facts, t) >= 1]
        if cand and reach and far and cut:
            target = pick(rng, cand)
            break
        facts["state"] = draw_states()
    else:
        if want is not None:
            raise Reject("no state draw matches the planted answers")
    if want is not None:
        facts["want"] = want
    for _ in range(40 if not deep else 0):
        cand = [ln["dest"] for ln in lines if ln["dest"] not in _reachable(facts) and len(_fixes(facts, ln["dest"])) == 1]
        if cand and len(_reachable(facts)) >= 1:
            target = pick(rng, cand)
            break
        facts["state"] = draw_states()
    state = facts["state"]

    # ---- render
    img, dr, (x0, y0, x1, y1) = K.chassis(rng, theme, K.plant_name(rng), "LINE-UP",
                                          h=K.H + 66 * max(0, nl - 6) if d >= 11 else K.H)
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
    for cr in cross if not deep else ():
        dr.line([(cr["x"], ys[cr["a"]]), (cr["x"], ys[cr["b"]])], fill=pipe, width=pw)
    hop_r = 9
    for cr in cross if deep else ():
        x, ya, yb = cr["x"], ys[cr["a"]], ys[cr["b"]]
        mids = [ys[m] for m in range(cr["a"] + 1, cr["b"])]
        y = ya
        for ym in mids:  # hop over the passed line: gap + right-hand semicircle, the line stays whole
            dr.line([(x, y), (x, ym - hop_r)], fill=pipe, width=pw)
            dr.arc([x - hop_r, ym - hop_r, x + hop_r, ym + hop_r], 270, 90, fill=pipe, width=pw - 1)
            y = ym + hop_r
        dr.line([(x, y), (x, yb)], fill=pipe, width=pw)
        for yy in (ya, yb):  # junction dots where the crossover really tees in
            dr.ellipse([x - 6, yy - 6, x + 6, yy + 6], fill=pipe)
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
        if deep:  # valve in the first line gap; tag bottom stays above the next line's valve tags
            sp = ys[cr["a"] + 1] - ys[cr["a"]]
            vy = int(ys[cr["a"]] + min(0.4 * sp, sp - 21 - K.line_h(TAG) - 10))
        _valve(dr, cr["x"], vy, state[cr["tag"]], theme, vertical=True)
        txy = (cr["x"] + 14, vy - K.line_h(TAG) // 2)
        K.draw_mono(dr, txy, cr["tag"], TAG, th["text"])
        render["valves"].append({"a": cr["a"], "b": cr["b"], "x": cr["x"], "y": vy, "tag_xy": txy, "v": True})
    # decor: local pressure indicators under pipe segments that no crossover uses
    if L["decor"]:
        for i in range(nl):
            for g in GAPS:
                if (i, g) in taken or rng.random() < (0.4 if deep else 0.55):
                    continue
                s = f"{rng.uniform(0.5, 9.5):.1f} BAR"
                bx = g - K.mono_w(s, 10) // 2 - 4
                dr.rectangle([bx, ys[i] + 10, bx + K.mono_w(s, 10) + 8, ys[i] + 10 + K.line_h(10) + 4], fill=th["well"])
                K.draw_mono(dr, (bx + 4, ys[i] + 12), s, 10, K.CYAN)
    img, deg = K.degrade(img, rng, d)
    scene = {"theme": theme, "pump": pump_tag, "lines": lines, "cross": cross, "state": state,
             "render": render, "degradation": deg}

    nv_all = len(all_tags)
    if deep:
        return Instance(image=img, scene=scene, qas=_deep_qas(rng, L, facts, target, pump_tag, all_tags, deg))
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
                      f"flow from {pump_tag} reach it?", "choice", fx, choices=options(rng, fx, _min3(closed, all_tags, fx)),
                      params={"q": "fix", "dest": target, "axes": K.axes("topology", 3, nv_all, bool(cross), False, deg)}))
    if not qas:
        raise Reject("no questions")
    return Instance(image=img, scene=scene, qas=qas)


def _planted(facts, opn, want):
    """d14: the scene holds the planted answer for the one template it will be asked."""
    q, v = want["q"], want["v"]
    if q == "fed_blocked":
        return _fed_blocked(facts) == v
    if q == "isolate":
        return any(_loss(facts, t) == v for t in opn)
    if q == "isolate2":
        return any(_loss2(facts, a, b) == v for i, a in enumerate(opn) for b in opn[i + 1:])
    return _dead_open(facts) == v


def _deep_qas(rng, L, facts, target, pump, all_tags, deg):
    """d>=6 questions: every one needs the whole valve graph (multi-hop routing), none is a single lookup."""
    lines, cross, state = facts["lines"], facts["cross"], facts["state"]
    nl, nv_all = len(lines), len(all_tags)
    hop = (" " + HOP) if any(c["b"] - c["a"] > 1 for c in cross) else ""
    rule = f"Flow passes only OPEN valves; crossover lines count.{hop}"
    topo = lambda depth: K.axes("topology", depth, nv_all, bool(cross), False, deg)  # noqa: E731
    qas = []
    for q in ((facts["want"]["q"],) if "want" in facts else L["qs"]):
        if q == "not_open":
            ln = pick(rng, lines)
            qas.append(QA("not_open_on_line", f"How many valves on the horizontal line that feeds {ln['dest']} are "
                          "closed or in fault? (do not count crossover valves)", "int",
                          answer(facts, {"q": "not_open", "dest": ln["dest"]}),
                          params={"q": "not_open", "dest": ln["dest"],
                                  "axes": K.axes("colour", len(ln["valves"]), nv_all, False, False, deg)}))
        elif q == "reach":
            qas.append(QA("reachable_count", f"With the valves as shown, how many destination vessels can receive "
                          f"flow from pump {pump}? {rule}", "int", answer(facts, {"q": "reach"}),
                          params={"q": "reach", "axes": topo(nl + len(cross))}))
        elif q == "fix" and target is not None:
            fx = _fixes(facts, target)[0]
            ti = next(i for i, ln in enumerate(lines) if ln["dest"] == target)
            closed = [x for x in all_tags if state[x] == "CLOSED"]
            # plausible distractors first: closed valves on the starved line or on crossovers touching it
            near = [x for x, _ in lines[ti]["valves"] if state[x] == "CLOSED"] + \
                   [c["tag"] for c in cross if ti in (c["a"], c["b"]) and state[c["tag"]] == "CLOSED"]
            near = [x for x in near if x != fx]
            k = L["fix_k"]
            pool = near if len(near) >= k - 1 else near + [x for x in closed if x not in near]
            qas.append(QA("restore_flow", f"{target} receives no flow. Which ONE closed valve, if opened, would let "
                          f"flow from {pump} reach it? {rule}", "choice", fx, choices=options(rng, fx, _min3(pool, all_tags, fx), k),
                          params={"q": "fix", "dest": target, "axes": topo(3)}))
        elif q == "min_open":
            mo = {ln["dest"]: _min_open(facts, ln["dest"]) for ln in lines}
            far = [t for t, v in mo.items() if v is not None and v >= L["min_open"]] or \
                  [t for t, v in mo.items() if v is not None]
            want = pick(rng, sorted({mo[t] for t in far}))  # spread answers: pick the value first
            dest = pick(rng, [t for t in far if mo[t] == want])
            qas.append(QA("min_valves_to_open", f"What is the smallest number of CLOSED valves that would have to be "
                          f"opened so that flow from pump {pump} reaches {dest}? FAULT valves never pass flow. {rule}",
                          "int", mo[dest], params={"q": "min_open", "dest": dest, "axes": topo(mo[dest] + 2)}))
        elif q == "isolate":
            opn = [t for t in all_tags if state[t] == "OPEN"]
            if not opn:
                continue
            cut = [t for t in opn if _loss(facts, t) >= 1] or opn
            want = facts["want"]["v"] if "want" in facts else \
                pick(rng, sorted({_loss(facts, t) for t in cut}))  # spread answers: pick the value first
            v = pick(rng, [t for t in cut if _loss(facts, t) == want])
            qas.append(QA("vessels_lost_if_closed", f"If valve {v} were closed (every other valve as shown), how many "
                          f"destination vessels that receive flow now would lose it? {rule}", "int", _loss(facts, v),
                          params={"q": "isolate", "tag": v, "axes": topo(nl + len(cross))}))
        elif q == "isolate2":
            opn = [t for t in all_tags if state[t] == "OPEN"]
            pairs = [(a, b, _loss2(facts, a, b)) for i, a in enumerate(opn) for b in opn[i + 1:]]
            # prefer pairs whose joint closure cuts more than the two closures alone (redundant paths)
            red = [p for p in pairs if p[2] > _loss(facts, p[0]) + _loss(facts, p[1])]
            pool = red or [p for p in pairs if p[2] >= 1]
            if "want" in facts:  # d14: a cut of the planted size exists (the state draw made sure)
                pool = [p for p in pairs if p[2] == facts["want"]["v"]]
            if not pool:
                continue
            want = facts["want"]["v"] if "want" in facts else pick(rng, sorted({p[2] for p in pool}))
            a, b, n = pick(rng, [p for p in pool if p[2] == want])
            qas.append(QA("vessels_lost_if_two_closed", f"If valves {a} and {b} were BOTH closed (every other valve "
                          f"as shown), how many destination vessels that receive flow now would lose it? {rule}",
                          "int", n, params={"q": "isolate2", "tags": [a, b], "axes": topo(nl + len(cross) + 1)}))
        elif q == "dead_open":
            qas.append(QA("open_valves_cut_off", f"How many valves shown OPEN (line and crossover valves) are cut off "
                          f"from pump {pump}, i.e. flow cannot reach either side of them? {rule}", "int",
                          _dead_open(facts), params={"q": "dead_open", "axes": topo(nl + len(cross))}))
        elif q == "fed_blocked":
            qas.append(QA("fed_despite_blocked_line", f"How many destination vessels receive flow from pump {pump} "
                          "even though their own horizontal line has at least one CLOSED or FAULT valve? "
                          f"{rule}", "int", _fed_blocked(facts),
                          params={"q": "fed_blocked", "axes": topo(nl + len(cross))}))
    if len(qas) < (1 if "want" in facts else 2):
        raise Reject("too few deep questions")
    return qas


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
