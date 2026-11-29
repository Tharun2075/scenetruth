"""HMI alarm summary: the alarm list screen of a control system (time, tag, description, priority,
ACK state per row) above a strip of live 7-segment readouts. At d>=4 the list is sorted by priority
instead of time, as operators often set it, so "newest" means scanning every row.

Templates: which tag raised the newest alarm (compare times), how many HIGH alarms are still
unacknowledged (two-attribute filter and count), the live value of the tag of the oldest unacknowledged
alarm (find in the list, then look it up in a different panel), and the time a named tag alarmed.

Pixels: times, tags and ACK states are OCR'd per row (with the red UNACK marker), priority is classified from the colour of the
priority cell, readout tags are OCR'd and their values decoded segment by segment. ``render`` only gives
positions.
"""
from __future__ import annotations

from ..core import QA, Instance, Reject, options, pick
from . import _hmi as K

LEVELS = {1: (5, 4), 2: (7, 4), 3: (9, 5), 4: (11, 6), 5: (13, 6)}  # list rows, readouts
PRI_FILL = {"HIGH": K.ALARM, "MED": K.WARN, "LOW": K.CYAN}
DESC = {"PT": ["PRESS HI", "PRESS LO", "PRESS HIHI"], "TT": ["TEMP HI", "TEMP LO", "TEMP HIHI"],
        "FT": ["FLOW LO", "FLOW HI", "FLOW LOLO"], "LT": ["LEVEL HI", "LEVEL LO", "LEVEL LOLO"],
        "AT": ["H2S HI", "O2 LO", "CO HI"]}
TXT, RO = 12, 12
SORT_RANK = {"HIGH": 0, "MED": 1, "LOW": 2}


def _hhmm(m):
    return f"{m // 60:02d}:{m % 60:02d}"


def answer(facts, params):
    rows, ro = facts["rows"], dict(facts["readouts"])
    q = params["q"]
    if q == "latest":
        return max(rows, key=lambda r: r[0])[1]
    if q == "unack_high":
        return sum(r[2] == "HIGH" and r[3] == "UNACK" for r in rows)
    if q == "oldest_unack_value":
        un = [r for r in rows if r[3] == "UNACK"]
        return ro.get(min(un, key=lambda r: r[0])[1]) if un else None
    hit = [r[0] for r in rows if r[1] == params["tag"]]  # q == "time"
    return hit[0] if len(hit) == 1 else None


def generate(rng, d):
    n, nro = LEVELS[d]
    theme = pick(rng, ["dark", "light"])
    th = K.THEMES[theme]
    used: set = set()
    newest = int(rng.integers(180, 1440))
    t, rows = newest, []
    for _ in range(n):
        tg = K.tag(rng, pick(rng, list(DESC)), used)
        pri = pick(rng, ["HIGH", "MED", "MED", "LOW"])
        rows.append([_hhmm(t), tg, pri, "UNACK" if rng.random() < 0.45 else "ACK"])
        t -= int(rng.integers(1, 10))
    # guide: at least one unacked alarm, and its oldest one is shown in the readout strip
    if not any(r[3] == "UNACK" for r in rows):
        rows[int(rng.integers(n))][3] = "UNACK"
    rows = [tuple(r) for r in rows]
    oldest = min((r for r in rows if r[3] == "UNACK"), key=lambda r: r[0])[1]
    others = [r[1] for r in rows if r[1] != oldest]
    ro_tags = [oldest] + [others[int(i)] for i in rng.permutation(len(others))[:nro - 1]]
    ro_tags = [ro_tags[int(i)] for i in rng.permutation(len(ro_tags))]
    readouts = [(tg, int(rng.integers(0, 1000 if d < 3 else 10000))) for tg in ro_tags]
    by_pri = d >= 4
    shown = sorted(rows, key=lambda r: (SORT_RANK[r[2]], r[0]), reverse=False) if by_pri else rows
    if by_pri:  # priority groups, newest first inside each group
        shown = sorted(rows, key=lambda r: (SORT_RANK[r[2]], -int(r[0][:2]) * 60 - int(r[0][3:])))
    facts = {"rows": shown, "readouts": readouts}

    img, dr, (x0, y0, x1, y1) = K.chassis(rng, theme, K.plant_name(rng), "ALARM SUMMARY")
    ro_h = 96
    tb = (x0, y0, x1, y1 - ro_h - 6)
    ix0, iy0, ix1, iy1 = K.panel(dr, tb, th, f"ACTIVE ALARMS  SORT: {'PRIORITY' if by_pri else 'TIME'}", cap_size=RO)
    cols = {"TIME": ix0 + 8, "TAG": ix0 + 76, "DESCRIPTION": ix0 + 170, "PRI": ix0 + 360, "STATE": ix0 + 450}
    for name, x in cols.items():
        K.draw_mono(dr, (x, iy0), name, 10, th["dim"], bold=True)
    hy = iy0 + K.line_h(10) + 3
    dr.line([(ix0, hy), (ix1, hy)], fill=th["grid"])
    rh = min(26, (iy1 - hy - 4) / n)
    lh = K.line_h(TXT)
    rrec = []
    for i, (tm, tg, pri, st) in enumerate(shown):
        ry0 = int(hy + 3 + i * rh)
        ry1 = int(hy + 3 + (i + 1) * rh) - 2
        if i % 2:
            stripe = th["hi"] if theme == "light" else tuple((a + b) // 2 for a, b in zip(th["face"], th["hi"]))
            dr.rectangle([ix0, ry0, ix1, ry1], fill=stripe)
        ty = (ry0 + ry1) // 2 - lh // 2
        K.draw_mono(dr, (cols["TIME"], ty), tm, TXT, th["text"])
        K.draw_mono(dr, (cols["TAG"], ty), tg, TXT, th["text"], bold=True)
        K.draw_mono(dr, (cols["DESCRIPTION"], ty + 1), DESC[tg[:2]][int(rng.integers(3))], 11, th["text"])
        pb = (cols["PRI"], ry0 + 1, cols["PRI"] + 62, ry1 - 1)
        dr.rectangle(pb, fill=PRI_FILL[pri])
        K.draw_mono(dr, (pb[0] + (62 - K.mono_w(pri, 10)) // 2, (ry0 + ry1) // 2 - K.line_h(10) // 2), pri, 10,
                    (255, 255, 255) if pri == "HIGH" else (20, 20, 20), bold=True)
        K.draw_mono(dr, (cols["STATE"], ty), st, TXT, th["text"], bold=st == "UNACK")
        if st == "UNACK":
            dr.polygon([(cols["STATE"] - 14, ty + 2), (cols["STATE"] - 6, ty + lh // 2), (cols["STATE"] - 14, ty + lh - 2)],
                       fill=K.ALARM)
        rrec.append({"time_xy": (cols["TIME"], ty), "tag_xy": (cols["TAG"], ty), "pri_box": pb,
                     "state_xy": (cols["STATE"], ty)})

    rb = (x0, y1 - ro_h, x1, y1)
    jx0, jy0, jx1, jy1 = K.panel(dr, rb, th, "LIVE VALUES", cap_size=RO)
    cw = (jx1 - jx0) / nro
    sh = 24
    orec = []
    for j, (tg, v) in enumerate(readouts):
        cx = jx0 + (j + 0.5) * cw
        txy = (int(cx - K.mono_w("XX-999X", RO) / 2), jy0)
        K.draw_mono(dr, txy, tg, RO, th["text"], bold=True)
        ww = int(4 * K.digit_w(sh) + 0.3 * sh)
        org, _ = K.seg_window(dr, (int(cx - ww / 2), jy0 + K.line_h(RO) + 4), th, 4, sh)
        K.draw_7seg(dr, org, str(v).rjust(4), sh, "green", th["well"])
        orec.append({"tag_xy": txy, "org": org, "n": 4, "h": sh})
    img, deg = K.degrade(img, rng, d)
    scene = {"theme": theme, "rows": shown, "readouts": readouts, "render": {"rows": rrec, "readouts": orec},
             "degradation": deg}

    tags = [r[1] for r in rows]
    qas = []
    la = answer(facts, {"q": "latest"})
    qas.append(QA("latest_alarm", "Which tag raised the most recent alarm in the list?", "choice", la,
                  choices=options(rng, la, tags),
                  params={"q": "latest", "axes": K.axes("text", n if by_pri else 1, n, False, True, deg)}))
    qas.append(QA("unacked_high", "How many HIGH priority alarms are still unacknowledged (UNACK)?", "int",
                  answer(facts, {"q": "unack_high"}),
                  params={"q": "unack_high", "axes": K.axes("colour+text", 2, n, False, False, deg)}))
    qas.append(QA("oldest_unack_value", "What live value is shown for the tag of the oldest unacknowledged alarm?",
                  "int", answer(facts, {"q": "oldest_unack_value"}),
                  params={"q": "oldest_unack_value", "axes": K.axes("text+digits", 3, n + nro, True, True, deg)}))
    tg = pick(rng, tags)
    qas.append(QA("alarm_time", f"At what time (HH:MM) did {tg} alarm?", "str", answer(facts, {"q": "time", "tag": tg}),
                  norm="time", params={"q": "time", "tag": tg, "axes": K.axes("text", 1, n, False, True, deg)}))
    if any(qa.answer is None for qa in qas):
        raise Reject("unanswerable question")
    return Instance(image=img, scene=scene, qas=qas)


def measure(arr, scene, mask):
    bright = scene["theme"] == "dark"
    rows, seen = [], set()
    for r in scene["render"]["rows"]:
        tm = K.read_mono(arr, r["time_xy"], 5, TXT, bright, pattern="99:99")
        tg = K.read_tag(arr, r["tag_xy"], TXT, bright, bold=True)
        x0, y0, x1, y1 = r["pri_box"]
        pri = K.classify(K.patch(arr, x0 + 4, y1 - 3, 1), PRI_FILL, 100)
        # the red marker left of the STATE word picks the font weight; the word must agree with it
        # (heavily blurred bold UNACK may not OCR at all, then the marker alone decides)
        sx, sy = r["state_xy"]
        marked = K.classify(K.patch(arr, sx - 11, sy + K.line_h(TXT) // 2, 1), {"m": K.ALARM}, 90) is not None
        word = K.read_mono(arr, r["state_xy"], 5, TXT, bright, bold=marked, pattern="AAAAA")
        st = "UNACK" if marked and word in ("UNACK", None) else ("ACK" if not marked and word == "ACK" else None)
        if not tm or len(tm) != 5 or tg is None or tg in seen or pri is None or st not in ("ACK", "UNACK"):
            return None
        seen.add(tg)
        rows.append((tm, tg, pri, st))
    ro = []
    for o in scene["render"]["readouts"]:
        tg = K.read_tag(arr, o["tag_xy"], RO, bright, bold=True)
        s = K.read_7seg(arr, o["org"], o["n"], o["h"])
        if tg is None or s is None or not s.strip().isdigit():
            return None
        ro.append((tg, int(s.strip())))
    return {"rows": rows, "readouts": ro}
