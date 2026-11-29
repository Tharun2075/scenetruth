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

LEVELS = {1: (4, 1), 2: (5, 1), 3: (6, 2), 4: (8, 2), 5: (10, 3)}  # breakers, planted changes
STATE_FILL = {"CLOSED": K.ALARM, "OPEN": K.OK}
TAG = 12
SHIFTS = ["A", "B"]


def _diff(facts):
    a, b = dict(facts["A"]), dict(facts["B"])
    if set(a) != set(b):
        return None
    return {t: (a[t], b[t]) for t in a if a[t] != b[t]}


def answer(facts, params):
    q = params["q"]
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
    return dict(facts["B"]).get(params["tag"])  # q == "state_b"


def generate(rng, d):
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
