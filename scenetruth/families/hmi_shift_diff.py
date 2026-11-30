"""HMI shift-change comparison: the same switchgear one-line shown twice, as captured at the start of
SHIFT A and at the start of SHIFT B. Each feeder breaker is a box on the busbar (red = CLOSED,
green = OPEN, the power-industry convention, with a legend). At d>=4 the SHIFT B panel lists the
feeders in a different order, so a breaker must be found by its tag, not by its position.

Templates: which breaker changed state (one planted change, a spot-the-difference across panels), how
many breakers changed (compare every pair), which breaker was opened (direction of change matters),
and the state of a named breaker in SHIFT B (tag lookup in one panel).

Pixels: every breaker's state is classified from its fill colour and every tag is OCR'd in both
panels; the two panels are matched by tag. ``render`` only gives box positions.
"""
from __future__ import annotations

from ..core import QA, Instance, Reject, options, pick
from . import _hmi as K

LEVELS = {1: (4, 1), 2: (5, 1), 3: (6, 2), 4: (8, 2), 5: (10, 3),
          6: (10, 3), 7: (12, 4), 8: (14, 5),
          11: (16, 5), 12: (18, 6), 13: (20, 6), 14: (22, 7)}  # breakers per panel, planted state changes
STATE_FILL = {"CLOSED": K.ALARM, "OPEN": K.OK}
TAG = 12
SHIFTS = ["A", "B"]


def _states(rows):
    return {r[0]: r[1] for r in rows}


def _diff(facts):
    a, b = _states(facts["A"]), _states(facts["B"])
    if set(a) != set(b):
        return None
    return {t: (a[t], b[t]) for t in a if a[t] != b[t]}


def answer(facts, params):
    q = params["q"]
    if q in ("bar_up", "bar_cross"):
        return _answer_bar(facts, q)
    if q in DEEP_Q:
        return _answer_deep(facts, params)
    ch = _diff(facts)
    if ch is None:
        return None
    if q == "count":
        return len(ch)
    if q == "changed":
        return next(iter(ch)) if len(ch) == 1 else None
    if q == "opened":
        hits = [t for t, (sa, sb) in ch.items() if sa == "CLOSED" and sb == "OPEN"]
        return hits[0] if len(hits) == 1 else None
    return _states(facts["B"]).get(params["tag"])  # q == "state_b"


def generate(rng, d):
    if d >= 6:
        return _generate_deep(rng, d)
    n, k = LEVELS[d]
    theme = pick(rng, ["dark", "light"])
    th = K.THEMES[theme]
    used: set = set()
    tags = [K.tag(rng, "CB", used) for _ in range(n)]
    sa = ["CLOSED" if r < 0.6 else "OPEN" for r in rng.random(n)]
    # guide: exactly k changes, exactly one of them a CLOSED -> OPEN (so "which was opened" is unique)
    if k > 1 and rng.random() < 0.5:
        k -= 1  # count template must not always equal the level's number
    idx = [int(i) for i in rng.permutation(n)[:k]]
    closed = [i for i in idx if sa[i] == "CLOSED"]
    if not closed:
        sa[idx[0]] = "CLOSED"
        closed = [idx[0]]
    for i in idx:
        if i != closed[0]:
            sa[i] = "OPEN"  # others are OPEN -> CLOSED
    sb = list(sa)
    for i in idx:
        sb[i] = "OPEN" if sa[i] == "CLOSED" else "CLOSED"
    order_b = list(range(n)) if d < 4 else [int(i) for i in rng.permutation(n)]
    facts = {"A": [(tags[i], sa[i]) for i in range(n)], "B": [(tags[i], sb[i]) for i in order_b]}

    img, dr, (x0, y0, x1, y1) = K.chassis(rng, theme, K.plant_name(rng), "SHIFT HANDOVER")
    hh = (y1 - y0 - 8) // 2
    times = {"A": f"{int(rng.integers(5, 8)):02d}:00", "B": f"{int(rng.integers(13, 16)):02d}:00"}
    kv = pick(rng, ["11KV", "6.6KV", "33KV", "415V"])
    render = {}
    for si, s in enumerate(SHIFTS):
        box = (x0, y0 + si * (hh + 8), x1, y0 + si * (hh + 8) + hh)
        ix0, iy0, ix1, iy1 = K.panel(dr, box, th, f"SHIFT {s}  {times[s]}  {kv} BUS", cap_size=TAG)
        if si == 0:  # legend
            lx = box[2] - 12
            for st in ["OPEN", "CLOSED"]:
                lx -= K.mono_w(st, 10)
                K.draw_mono(dr, (lx, box[1] + 6), st, 10, th["header_text"])
                dr.rectangle([lx - 14, box[1] + 7, lx - 4, box[1] + 17], fill=STATE_FILL[st], outline=(10, 10, 10))
                lx -= 24
        slot = (ix1 - ix0 - 20) / n
        bus_y = iy0 + 14
        dr.line([(ix0 + 8, bus_y), (ix1 - 8, bus_y)], fill=th["pipe"], width=5)
        bs = int(min(30, slot * 0.5))
        brec = []
        for j, (t, st) in enumerate(facts[s]):
            cx = int(ix0 + 10 + (j + 0.5) * slot)
            by0 = bus_y + 22
            dr.line([(cx, bus_y), (cx, iy1 - 30)], fill=th["pipe"], width=3)
            dr.polygon([(cx - 6, iy1 - 34), (cx + 6, iy1 - 34), (cx, iy1 - 24)], fill=th["pipe"])
            b = (cx - bs // 2, by0, cx + bs // 2, by0 + bs)
            dr.rectangle([b[0] - 2, b[1] - 2, b[2] + 2, b[3] + 2], fill=(12, 12, 14))
            dr.rectangle(b, fill=STATE_FILL[st])
            if st == "CLOSED":
                dr.line([(cx, b[1] + 3), (cx, b[3] - 3)], fill=(255, 255, 255), width=2)
            else:
                dr.line([(cx - bs // 4, b[3] - 4), (cx + bs // 4, b[1] + 4)], fill=(255, 255, 255), width=2)
            txy = (cx - K.mono_w("XX-999X", TAG) // 2, b[3] + 10)
            dr.rectangle([txy[0] - 2, txy[1] - 1, txy[0] + K.mono_w("XX-999X", TAG) + 2, txy[1] + K.line_h(TAG)],
                         fill=th["face"])
            K.draw_mono(dr, txy, t, TAG, th["text"], bold=True)
            amps = 0 if st == "OPEN" else int(rng.integers(40, 900))
            at = f"{amps}A"
            K.draw_mono(dr, (cx - K.mono_w(at, 10) // 2, iy1 - 18), at, 10, th["dim"])
            brec.append({"box": b, "tag_xy": txy})
        render[s] = brec
    img, deg = K.degrade(img, rng, d)
    scene = {"theme": theme, "A": facts["A"], "B": facts["B"], "times": times, "render": render,
             "degradation": deg}

    qas = []
    sw = d >= 4
    ch = answer(facts, {"q": "changed"})
    if ch is not None:
        qas.append(QA("changed_breaker", "Which breaker changed state between SHIFT A and SHIFT B?", "choice", ch,
                      choices=options(rng, ch, tags),
                      params={"q": "changed", "axes": K.axes("colour+text", 2, 2 * n, True, True, deg)}))
    qas.append(QA("count_changed", "How many breakers are in a different state in SHIFT B than in SHIFT A?", "int",
                  answer(facts, {"q": "count"}),
                  params={"q": "count", "axes": K.axes("colour+text", 2 * n if sw else 2, 2 * n, True, True, deg)}))
    op = answer(facts, {"q": "opened"})
    qas.append(QA("opened_breaker", "Which breaker was CLOSED in SHIFT A but is OPEN in SHIFT B?", "choice", op,
                  choices=options(rng, op, tags),
                  params={"q": "opened", "axes": K.axes("colour+text", 3, 2 * n, True, True, deg)}))
    t = pick(rng, tags)
    qas.append(QA("state_in_b", f"In SHIFT B, is breaker {t} OPEN or CLOSED?", "choice",
                  answer(facts, {"q": "state_b", "tag": t}), choices=["OPEN", "CLOSED"],
                  params={"q": "state_b", "tag": t, "axes": K.axes("colour+text", 1, n, False, False, deg)}))
    if any(qa.answer is None for qa in qas):
        raise Reject("unanswerable question")
    return Instance(image=img, scene=scene, qas=qas)


def measure(arr, scene, mask):
    bright = scene["theme"] == "dark"
    if scene.get("bars"):
        return _measure_bar(arr, scene, bright)
    if scene.get("deep"):
        return _measure_deep(arr, scene, bright)
    out = {}
    for s in SHIFTS:
        rows, seen = [], set()
        for b in scene["render"][s]:
            x0, y0, x1, y1 = b["box"]
            st = K.classify(K.patch(arr, x0 + 4, y1 - 4, 1), STATE_FILL, 100)
            # breaker tags are always CB-nnn[s]: the literal prefix is a format prior, like a tag parser
            t = K.read_mono(arr, b["tag_xy"], 7, TAG, bright, bold=True, pattern="CB-999s")
            if st is None or not t or len(t) < 6 or t in seen:
                return None
            seen.add(t)
            rows.append((t, st))
        out[s] = rows
    return out


# ---------------------------------------------------------------- d>=6: load (amps) diffs, added/removed feeders
# Each breaker also shows its load in amps (OPEN = 0A) in a fixed right-aligned field. SHIFT B is reordered;
# at d>=7 one feeder is racked out (shown in A only) and one is new (shown in B only), and tags come in
# look-alike groups (CB-412 / CB-412A / CB-421). Questions aggregate over every pair with two conditions,
# compare near a threshold, take an argmax over a derived quantity, or use negation. "Switched state" always
# means OPEN <-> CLOSED of a tag shown in both shifts; a tag shown in one shift only is "does not appear".
DEEP = {6: {"r": 0, "look": False, "stagger": False}, 7: {"r": 1, "look": True, "stagger": False},
        8: {"r": 1, "look": True, "stagger": True}}
# hard levels: more breakers on a wider screen, more look-alike tags, loads that sit 1-2 A from the cut
DEEP.update({d: {"r": 1 if d < 13 else 2, "look": True, "stagger": True, "w": w}
             for d, w in [(11, 1024), (12, 1100), (13, 1200), (14, 1280)]})
DEEP_Q = {"rose_over", "fell_closed", "largest_change", "largest_rise", "not_changed", "changed_both",
          "added", "removed", "abs_over", "switched_on", "net_total", "changed_net", "big_net", "story_net"}
# margins per level: near-threshold offset range, gap of the largest rise, gap of the largest |change|
MARGIN = {6: ((1, 6), 12, (18, 70)), 7: ((1, 4), 5, (5, 15)), 8: ((1, 3), 2, (2, 6)),
          **{d: ((1, 3), 2, (2, 5)) for d in (11, 12, 13, 14)}}
AMP = 11  # amps field: 4 mono cells, "999A" right-aligned


def _rows(rows):
    return {r[0]: (r[1], r[2]) for r in rows}


def _closed_both(facts):
    a, b = _rows(facts["A"]), _rows(facts["B"])
    return {t: b[t][1] - a[t][1] for t in a if t in b and a[t][0] == b[t][0] == "CLOSED"}


def _unique_max(vals: dict):
    if not vals:
        return None
    order = sorted(vals, key=lambda t: vals[t], reverse=True)
    if len(order) > 1 and vals[order[0]] == vals[order[1]]:
        return None
    return order[0]


def _answer_deep(facts, params):
    q = params["q"]
    a, b = _rows(facts["A"]), _rows(facts["B"])
    cb = _closed_both(facts)
    if q == "rose_over":
        return sum(1 for v in cb.values() if v > params["x"])
    if q == "fell_closed":
        return sum(1 for v in cb.values() if v < 0)
    if q == "largest_change":
        return _unique_max({t: abs(v) for t, v in cb.items()})
    if q == "largest_rise":
        return _unique_max({t: v for t, v in cb.items() if v > 0})
    if q == "not_changed":
        same = [t for t in params["cands"] if t in a and t in b and a[t][0] == b[t][0]]
        return same[0] if len(same) == 1 else None
    if q == "changed_both":
        return sum(1 for t in a if t in b and a[t][0] != b[t][0])
    if q == "abs_over":
        return sum(1 for v in cb.values() if abs(v) > params["x"])
    if q == "switched_on":
        return sum(b[t][1] for t in a if t in b and a[t][0] == "OPEN" and b[t][0] == "CLOSED")
    if q == "net_total":
        return sum(v[1] for v in b.values()) - sum(v[1] for v in a.values())
    if q == "changed_net":
        return (sum(b[t][1] for t in a if t in b and a[t][0] == "OPEN" and b[t][0] == "CLOSED")
                - sum(a[t][1] for t in a if t in b and a[t][0] == "CLOSED" and b[t][0] == "OPEN"))
    if q == "big_net":
        return sum(v for v in cb.values() if abs(v) > params["x"])
    if q == "story_net":  # d13+: the two hard-level sums chained into one total
        return _answer_deep(facts, {"q": "changed_net"}) + _answer_deep(facts, {"q": "big_net", "x": params["x"]})
    only = [t for t in b if t not in a] if q == "added" else [t for t in a if t not in b]
    return only[0] if len(only) == 1 else None


def _sibling(rng, t, used):
    """A look-alike of CB-412[s]: other suffix, no suffix, or the two last digits swapped."""
    dg = t[3:6]
    cands = [f"CB-{dg}{s}" for s in ["", "A", "B", "C"]] + [f"CB-{dg[0]}{dg[2]}{dg[1]}"]
    cands = [c for c in dict.fromkeys(cands) if c not in used]
    if not cands:
        return K.tag(rng, "CB", used)
    c = pick(rng, cands)
    used.add(c)
    return c


def _tags_deep(rng, m, look):
    used: set = set()
    if not look:
        return [K.tag(rng, "CB", used) for _ in range(m)]
    out = []
    while len(out) < m:
        base = K.tag(rng, "CB", used)
        out.append(base)
        for _ in range(int(rng.integers(1, 3))):
            if len(out) < m:
                out.append(_sibling(rng, base, used))
    return [out[int(i)] for i in rng.permutation(m)]


def _deltas(rng, m, x, d):
    """Load changes for the m breakers CLOSED in both shifts: one just over and one just under x, one clear
    argmax of |change| (more often a drop at d8: the trap for 'largest increase'), and a clear largest rise."""
    (n0, n1), gap, (b0, b1) = MARGIN[d]
    off = lambda: int(rng.integers(n0, n1))  # noqa: E731
    vals = [x + off(), x - off()]
    if d >= 7:  # drops just past -x as well, for the either-direction count
        vals += [-(x + off()), -(x - off())]
    while len(vals) < m - 1:
        v = int(rng.integers(-240, x + 140))
        if abs(abs(v) - x) >= n0 and abs(v) >= 5:
            vals.append(v)
    vals = vals[:m - 1]
    pos = sorted(v for v in vals if v > 0)
    if len(pos) >= 2 and pos[-1] - pos[-2] < gap:
        vals[vals.index(pos[-1])] = pos[-2] + int(rng.integers(gap, gap + 8))
    big = max(abs(v) for v in vals) + int(rng.integers(b0, b1))
    sign = -1 if rng.random() < (0.65 if d >= 8 else 0.45) else 1
    vals.append(sign * big)
    return [vals[int(i)] for i in rng.permutation(len(vals))]


def _generate_deep(rng, d):
    if d >= 13:
        return _generate_bar(rng, d)
    n, k = LEVELS[d]
    cfg = DEEP[d]
    r = cfg["r"]
    theme = pick(rng, ["dark", "light"])
    th = K.THEMES[theme]
    tags = _tags_deep(rng, n + r, cfg["look"])
    common, removed, added = tags[:n - r], tags[n - r:n], tags[n:]
    nc = len(common)
    flip = set(int(i) for i in rng.permutation(nc)[:k])
    sa = {}
    for i, t in enumerate(common):
        sa[t] = ("CLOSED" if rng.random() < 0.5 else "OPEN") if i in flip else \
            ("CLOSED" if rng.random() < 0.75 else "OPEN")
    sb = {t: (("OPEN" if sa[t] == "CLOSED" else "CLOSED") if i in flip else sa[t]) for i, t in enumerate(common)}
    for t in removed:
        sa[t] = pick(rng, ["CLOSED", "OPEN"])
    for t in added:
        sb[t] = pick(rng, ["CLOSED", "OPEN"])
    both = [t for t in common if sa[t] == sb[t] == "CLOSED"]
    if len(both) < 5:
        raise Reject("too few breakers closed in both shifts")
    x = pick(rng, [50, 60, 75, 80, 100, 120, 150])
    amp_a = {t: 0 for t in sa}
    amp_b = {t: 0 for t in sb}
    for t, dv in zip(both, _deltas(rng, len(both), x, d)):
        lo, hi = max(20, 20 - dv), min(999, 999 - dv)
        if lo > hi:
            raise Reject("load change out of range")
        amp_a[t] = int(rng.integers(lo, hi + 1))
        amp_b[t] = amp_a[t] + dv
    for t in sa:
        if sa[t] == "CLOSED" and t not in both:
            amp_a[t] = int(rng.integers(40, 900))
    for t in sb:
        if sb[t] == "CLOSED" and t not in both:
            amp_b[t] = int(rng.integers(40, 900))
    tags_a = common + removed
    tags_a = [tags_a[int(i)] for i in rng.permutation(n)]
    tags_b = common + added
    tags_b = [tags_b[int(i)] for i in rng.permutation(n)]
    facts = {"A": [(t, sa[t], amp_a[t]) for t in tags_a], "B": [(t, sb[t], amp_b[t]) for t in tags_b]}

    img, dr, (x0, y0, x1, y1) = K.chassis(rng, theme, K.plant_name(rng), "SHIFT HANDOVER",
                                         w=cfg.get("w", K.W))
    hh = (y1 - y0 - 8) // 2
    times = {"A": f"{int(rng.integers(5, 8)):02d}:00", "B": f"{int(rng.integers(13, 16)):02d}:00"}
    kv = pick(rng, ["11KV", "6.6KV", "33KV", "415V"])
    render = {}
    tw = K.mono_w("XX-999X", TAG)
    aw = K.mono_w("999A", AMP)
    for si, s in enumerate(SHIFTS):
        box = (x0, y0 + si * (hh + 8), x1, y0 + si * (hh + 8) + hh)
        ix0, iy0, ix1, iy1 = K.panel(dr, box, th, f"SHIFT {s}  {times[s]}  {kv} BUS  LOAD AMPS", cap_size=TAG)
        if si == 0:
            lx = box[2] - 12
            for st in ["OPEN", "CLOSED"]:
                lx -= K.mono_w(st, 10)
                K.draw_mono(dr, (lx, box[1] + 6), st, 10, th["header_text"])
                dr.rectangle([lx - 14, box[1] + 7, lx - 4, box[1] + 17], fill=STATE_FILL[st], outline=(10, 10, 10))
                lx -= 24
        slot = (ix1 - ix0 - 20) / n
        bus_y = iy0 + 12
        dr.line([(ix0 + 8, bus_y), (ix1 - 8, bus_y)], fill=th["pipe"], width=5)
        bs = int(min(28, slot * 0.5))
        brec = []
        for j, (t, st, amps) in enumerate(facts[s]):
            cx = int(ix0 + 10 + (j + 0.5) * slot)
            by0 = bus_y + 16
            dr.line([(cx, bus_y), (cx, iy1 - 30)], fill=th["pipe"], width=3)
            dr.polygon([(cx - 6, iy1 - 34), (cx + 6, iy1 - 34), (cx, iy1 - 24)], fill=th["pipe"])
            b = (cx - bs // 2, by0, cx + bs // 2, by0 + bs)
            dr.rectangle([b[0] - 2, b[1] - 2, b[2] + 2, b[3] + 2], fill=(12, 12, 14))
            dr.rectangle(b, fill=STATE_FILL[st])
            if st == "CLOSED":
                dr.line([(cx, b[1] + 3), (cx, b[3] - 3)], fill=(255, 255, 255), width=2)
            else:
                dr.line([(cx - bs // 4, b[3] - 4), (cx + bs // 4, b[1] + 4)], fill=(255, 255, 255), width=2)
            ty = b[3] + 8 + ((K.line_h(TAG) + 5) if cfg["stagger"] and j % 2 else 0)
            txy = (cx - tw // 2, ty)
            dr.rectangle([txy[0] - 2, ty - 1, txy[0] + tw + 2, ty + K.line_h(TAG)], fill=th["face"])
            K.draw_mono(dr, txy, t, TAG, th["text"], bold=True)
            axy = (cx - aw // 2, iy1 - 19)
            dr.rectangle([axy[0] - 2, axy[1] - 1, axy[0] + aw + 2, axy[1] + K.line_h(AMP)], fill=th["face"])
            K.draw_mono(dr, axy, f"{amps}A".rjust(4), AMP, th["text"], bold=True)
            brec.append({"box": b, "tag_xy": txy, "amp_xy": axy})
        render[s] = brec
    img, deg = K.degrade(img, rng, d)
    scene = {"theme": theme, "A": facts["A"], "B": facts["B"], "times": times, "render": render,
             "degradation": deg, "deep": True, "threshold": x}

    cb = _closed_both(facts)
    ax = lambda hops: K.axes("colour+text", hops, 2 * n, True, True, deg)  # noqa: E731
    by_abs = sorted(cb, key=lambda t: abs(cb[t]), reverse=True)
    pre = "Consider only the breakers that are CLOSED in both SHIFT A and SHIFT B. "
    qas = [QA("load_rose_over", pre + f"How many of them carry MORE THAN {x}A of extra load in SHIFT B compared "
              "with SHIFT A?", "int", _answer_deep(facts, {"q": "rose_over", "x": x}),
              params={"q": "rose_over", "x": x, "axes": ax(4)}),
           QA("load_fell_count", pre + "How many of them carry LESS load (amps) in SHIFT B than in SHIFT A?", "int",
              _answer_deep(facts, {"q": "fell_closed"}), params={"q": "fell_closed", "axes": ax(3)})]
    lc = _answer_deep(facts, {"q": "largest_change"})
    qas.append(QA("largest_load_change", pre + "Which one has the largest change in load between the two shifts "
                  "(an increase or a decrease, whichever is bigger in amps)?", "choice", lc,
                  choices=options(rng, lc, by_abs[:4]), params={"q": "largest_change", "axes": ax(4)}))
    changed = [t for t in common if sa[t] != sb[t]]
    same = [t for t in common if sa[t] == sb[t]]
    cands = pick(rng, changed, 3) + [pick(rng, same)]
    cands = [cands[int(i)] for i in rng.permutation(4)]
    qas.append(QA("not_changed_state", "All but one of these breakers switched between OPEN and CLOSED from SHIFT A "
                  "to SHIFT B. Which one is in the SAME state in both shifts?", "choice",
                  _answer_deep(facts, {"q": "not_changed", "cands": cands}), choices=cands,
                  params={"q": "not_changed", "cands": cands, "axes": ax(3)}))
    if d >= 7:
        lr = _answer_deep(facts, {"q": "largest_rise"})
        rises = sorted([t for t in cb if cb[t] > 0], key=lambda t: cb[t], reverse=True)
        pool = [t for t in dict.fromkeys([by_abs[0]] + rises + by_abs) if t != lr][:3]
        qas.append(QA("largest_load_rise", pre + "Which one shows the largest load INCREASE (in amps) from SHIFT A "
                      "to SHIFT B?", "choice", lr, choices=options(rng, lr, pool),
                      params={"q": "largest_rise", "axes": ax(4)}))
        qas.append(QA("changed_state_both", "Counting only breaker tags that are shown in BOTH shifts, how many are in "
                      "a different OPEN/CLOSED state in SHIFT B than in SHIFT A?", "int",
                      _answer_deep(facts, {"q": "changed_both"}), params={"q": "changed_both", "axes": ax(3)}))
        for key, qn, extra, src in [("added", "added_feeder", added[0], tags_b),
                                    ("removed", "removed_feeder", removed[0], tags_a)]:
            sh, other = ("B", "A") if key == "added" else ("A", "B")
            look = [t for t in src if t != extra and sorted(t[3:6]) == sorted(extra[3:6])] + list(src)
            look = [t for t in dict.fromkeys(look) if t != extra][:3]
            qas.append(QA(qn, f"Exactly one breaker tag is shown in SHIFT {sh} but does not appear anywhere in "
                          f"SHIFT {other}. Which tag is it?", "choice", _answer_deep(facts, {"q": key}),
                          choices=options(rng, extra, look), params={"q": key, "axes": ax(2)}))
    if d >= 7:
        qas.append(QA("load_change_over_abs", pre + f"How many of them changed load by MORE THAN {x}A between the "
                      "two shifts, counting increases and decreases alike?", "int",
                      _answer_deep(facts, {"q": "abs_over", "x": x}),
                      params={"q": "abs_over", "x": x, "axes": ax(5)}))
        on = [t for t in common if sa[t] == "OPEN" and sb[t] == "CLOSED"]
        if len(on) >= 2:
            qas.append(QA("switched_on_load", "Among breaker tags shown in BOTH shifts, find every breaker that is OPEN "
                          "in SHIFT A and CLOSED in SHIFT B. What is the total of their SHIFT B loads in amps?", "int",
                          _answer_deep(facts, {"q": "switched_on"}), params={"q": "switched_on", "axes": ax(5)}))
    if d >= 8:
        qas.append(QA("net_load_total", "Add up the amps shown under every breaker in SHIFT B, then do the same for "
                      "SHIFT A. What is the SHIFT B total minus the SHIFT A total (negative if SHIFT B is lower)?",
                      "int", _answer_deep(facts, {"q": "net_total"}), params={"q": "net_total", "axes": ax(6)}))
        qas = [qa for qa in qas if qa.template in HARD8]
    if d >= 11:  # hard levels: one multi-step load question (filter by state change or size, then signed sum)
        off = [t for t in common if sa[t] == "CLOSED" and sb[t] == "OPEN"]
        if d <= 12:
            if len(on) < 2 or len(off) < 2:
                raise Reject("too few switched breakers")
            qas = [QA("changed_load_net", "Among breaker tags shown in BOTH shifts, some switched state. Add the SHIFT "
                      "B amps of every breaker that went OPEN to CLOSED, then subtract the SHIFT A amps of every "
                      "breaker that went CLOSED to OPEN. What is the result in amps (negative if more load was lost)?",
                      "int", _answer_deep(facts, {"q": "changed_net"}), params={"q": "changed_net", "axes": ax(6)})]
        else:
            big = [v for v in _closed_both(facts).values() if abs(v) > x]
            if len(big) < 3 or not any(v < 0 for v in big) or len(on) < 2 or len(off) < 2:
                raise Reject("too few big changes or switches")
            qas = [QA("load_story_net", "Among breaker tags shown in BOTH shifts, build one total in three steps. "
                      "Step 1: add the SHIFT B amps of every breaker that went OPEN to CLOSED. Step 2: subtract the "
                      "SHIFT A amps of every breaker that went CLOSED to OPEN. Step 3: for breakers CLOSED in both "
                      f"shifts whose load changed by MORE THAN {x}A (up or down), add their change (SHIFT B amps "
                      "minus SHIFT A amps, negative for a drop). What is the final total in amps?", "int",
                      _answer_deep(facts, {"q": "story_net", "x": x}), params={"q": "story_net", "x": x, "axes": ax(6)})]
    if any(qa.answer is None for qa in qas):
        raise Reject("unanswerable question")
    return Instance(image=img, scene=scene, qas=qas)


HARD8 = {"load_rose_over", "largest_load_change", "largest_load_rise", "changed_state_both", "load_change_over_abs",
         "switched_on_load", "net_load_total"}


def _measure_deep(arr, scene, bright):
    out = {}
    for s in SHIFTS:
        rows, seen = [], set()
        for b in scene["render"][s]:
            x0, y0, x1, y1 = b["box"]
            st = K.classify(K.patch(arr, x0 + 4, y1 - 4, 1), STATE_FILL, 100)
            t = K.read_mono(arr, b["tag_xy"], 7, TAG, bright, bold=True, pattern="CB-999s")
            a = K.read_mono(arr, b["amp_xy"], 4, AMP, bright, bold=True, pattern="999A")
            if st is None or not t or len(t) < 6 or t in seen or not a or not a.endswith("A") or not a[:-1].isdigit():
                return None
            seen.add(t)
            rows.append((t, st, int(a[:-1])))
        out[s] = rows
    return out


# d13/d14: the amps digits give way to a 48 px load bar per feeder with that feeder's rating tick (3 px,
# same rating in both shifts, no digits). Every fill edge sits 8..13 px (d14: 8..10) from the tick centre, so each read is a
# close call that stays decidable (>= MARGIN_PX clear rows); the target count is drawn uniformly.
BAR_H, BAR_W = 48, 12


def _answer_bar(facts, q):
    a = {r[0]: r for r in facts["A"]}
    b = {r[0]: r for r in facts["B"]}
    up = lambda r: r[2] > r[3]  # noqa: E731  fill px above the tick px
    both = [t for t in a if t in b]
    if q == "bar_up":
        return sum(1 for t in both if not up(a[t]) and up(b[t]))
    return sum(1 for t in both if up(a[t]) != up(b[t]))


def _bar_pairs(rng, d, nc):
    """(tick, fill A, fill B) for the nc feeders shown in both shifts; uniform target count."""
    k = int(rng.integers(1, 12 if d == 13 else 13))
    hit = set(int(i) for i in rng.permutation(nc)[:k])
    combos_t = [(False, True)] if d == 13 else [(False, True), (True, False)]
    combos_n = [c for c in [(False, False), (True, True), (True, False), (False, True)] if c not in combos_t]
    out = []
    for i in range(nc):
        t = int(rng.integers(14, 35))
        ua, ub = pick(rng, combos_t if i in hit else combos_n)
        f = [t + int(rng.integers(8, 14 if d == 13 else 11)) * (1 if u else -1) for u in (ua, ub)]
        out.append((t, f[0], f[1]))
    return out


def _one_bar(rng, d):
    t = int(rng.integers(14, 35))
    return t, t + int(rng.integers(8, 14 if d == 13 else 11)) * pick(rng, [1, -1])


def _generate_bar(rng, d):
    n, _ = LEVELS[d]
    cfg = DEEP[d]
    r = cfg["r"]
    theme = pick(rng, ["dark", "light"])
    th = K.THEMES[theme]
    tags = _tags_deep(rng, n + r, True)
    common, removed, added = tags[:n - r], tags[n - r:n], tags[n:]
    st = {s: {t: ("CLOSED" if rng.random() < 0.75 else "OPEN") for t in tags} for s in SHIFTS}
    rows = {"A": {}, "B": {}}
    for t, (tk, fa, fb) in zip(common, _bar_pairs(rng, d, len(common))):
        rows["A"][t], rows["B"][t] = (tk, fa), (tk, fb)
    for s, extra in (("A", removed), ("B", added)):
        for t in extra:
            rows[s][t] = _one_bar(rng, d)
    facts = {}
    for s, src in (("A", common + removed), ("B", common + added)):
        order = [src[int(i)] for i in rng.permutation(n)]
        facts[s] = [(t, st[s][t], rows[s][t][1], rows[s][t][0]) for t in order]

    img, dr, (x0, y0, x1, y1) = K.chassis(rng, theme, K.plant_name(rng), "SHIFT HANDOVER", w=cfg["w"], h=560)
    hh = (y1 - y0 - 8) // 2
    times = {"A": f"{int(rng.integers(5, 8)):02d}:00", "B": f"{int(rng.integers(13, 16)):02d}:00"}
    kv = pick(rng, ["11KV", "6.6KV", "33KV", "415V"])
    render = {}
    tw = K.mono_w("XX-999X", TAG)
    cols = {"well": th["face"], "frame": (90, 98, 108)}
    gaps = []
    for si, s in enumerate(SHIFTS):
        box = (x0, y0 + si * (hh + 8), x1, y0 + si * (hh + 8) + hh)
        ix0, iy0, ix1, iy1 = K.panel(dr, box, th, f"SHIFT {s}  {times[s]}  {kv} BUS  FEEDER LOAD vs RATING",
                                     cap_size=TAG)
        if si == 0:
            lx = box[2] - 12
            for sname in ["OPEN", "CLOSED"]:
                lx -= K.mono_w(sname, 10)
                K.draw_mono(dr, (lx, box[1] + 6), sname, 10, th["header_text"])
                dr.rectangle([lx - 14, box[1] + 7, lx - 4, box[1] + 17], fill=STATE_FILL[sname], outline=(10, 10, 10))
                lx -= 24
        slot = (ix1 - ix0 - 20) / n
        bus_y = iy0 + 12
        dr.line([(ix0 + 8, bus_y), (ix1 - 8, bus_y)], fill=th["pipe"], width=5)
        bs = int(min(28, slot * 0.5))
        brec = []
        for j, (t, state, f, tk) in enumerate(facts[s]):
            cx = int(ix0 + 10 + (j + 0.5) * slot)
            by0 = bus_y + 16
            bb = (cx - BAR_W // 2, iy1 - 10 - BAR_H, cx + BAR_W // 2, iy1 - 10)
            dr.line([(cx, bus_y), (cx, bb[1] - 4)], fill=th["pipe"], width=3)
            b = (cx - bs // 2, by0, cx + bs // 2, by0 + bs)
            dr.rectangle([b[0] - 2, b[1] - 2, b[2] + 2, b[3] + 2], fill=(12, 12, 14))
            dr.rectangle(b, fill=STATE_FILL[state])
            if state == "CLOSED":
                dr.line([(cx, b[1] + 3), (cx, b[3] - 3)], fill=(255, 255, 255), width=2)
            else:
                dr.line([(cx - bs // 4, b[3] - 4), (cx + bs // 4, b[1] + 4)], fill=(255, 255, 255), width=2)
            ty = b[3] + 8 + ((K.line_h(TAG) + 5) if j % 2 else 0)
            txy = (cx - tw // 2, ty)
            dr.rectangle([txy[0] - 2, ty - 1, txy[0] + tw + 2, ty + K.line_h(TAG)], fill=th["face"])
            K.draw_mono(dr, txy, t, TAG, th["text"], bold=True)
            K.draw_vbar(dr, bb, f / BAR_H, tk / BAR_H, cols)
            gaps.append(K.edge_gap(f, tk))
            brec.append({"box": b, "tag_xy": txy, "bar": bb})
        render[s] = brec
    if not all(K.margin_ok(g) for g in gaps):
        raise Reject("bar margin")
    img, deg = K.degrade(img, rng, d)
    scene = {"theme": theme, "A": facts["A"], "B": facts["B"], "times": times, "render": render,
             "degradation": deg, "deep": True, "bars": True}
    ax = K.axes("graphical", 6, 2 * n, True, True, deg)
    lead = ("Each feeder has a green load bar with a red rating tick across it; the rating of a feeder is the same "
            "in both shifts. Counting only breaker tags shown in BOTH shifts, ")
    if d == 13:
        qa = QA("bar_rose_past", lead + "how many feeders have their load bar top BELOW the red rating tick in SHIFT A "
                "and ABOVE it in SHIFT B?", "int", _answer_bar(facts, "bar_up"),
                params={"q": "bar_up", "axes": ax, "margin_px": min(gaps), "near_n": sum(g <= 12 for g in gaps)})
    else:
        qa = QA("bar_crossed", lead + "how many feeders have their load bar top ABOVE the red rating tick in exactly "
                "one of the two shifts (above in one shift, below in the other)?", "int",
                _answer_bar(facts, "bar_cross"),
                params={"q": "bar_cross", "axes": ax, "margin_px": min(gaps), "near_n": sum(g <= 12 for g in gaps)})
    return Instance(image=img, scene=scene, qas=[qa])


def _measure_bar(arr, scene, bright):
    out = {}
    for s in SHIFTS:
        rows, seen = [], set()
        for b in scene["render"][s]:
            x0, y0, x1, y1 = b["box"]
            st = K.classify(K.patch(arr, x0 + 4, y1 - 4, 1), STATE_FILL, 100)
            t = K.read_mono(arr, b["tag_xy"], 7, TAG, bright, bold=True, pattern="CB-999s")
            v = K.read_vbar(arr, b["bar"])
            if st is None or not t or len(t) < 6 or t in seen or v is None:
                return None
            seen.add(t)
            yb = b["bar"][3]
            rows.append((t, st, yb - v["fill_top_y"], int(round(yb - v["tick_y"]))))
        out[s] = rows
    return out
