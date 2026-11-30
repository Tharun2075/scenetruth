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

LEVELS = {1: (5, 4), 2: (7, 4), 3: (9, 5), 4: (11, 6), 5: (13, 6),  # list rows, readouts
          6: (15, 6), 7: (17, 7), 8: (19, 8), 9: (19, 8), 10: (19, 8),
          11: (26, 8), 12: (32, 10), 13: (38, 10), 14: (44, 16)}  # d11+: alarm flood on a taller screen
PRI_FILL = {"HIGH": K.ALARM, "MED": K.WARN, "LOW": K.CYAN}
DESC = {"PT": ["PRESS HI", "PRESS LO", "PRESS HIHI"], "TT": ["TEMP HI", "TEMP LO", "TEMP HIHI"],
        "FT": ["FLOW LO", "FLOW HI", "FLOW LOLO"], "LT": ["LEVEL HI", "LEVEL LO", "LEVEL LOLO"],
        "AT": ["H2S HI", "O2 LO", "CO HI"]}
TXT, RO = 12, 12
SORT_RANK = {"HIGH": 0, "MED": 1, "LOW": 2}


def _mins(hhmm):
    return int(hhmm[:2]) * 60 + int(hhmm[3:])


def _hhmm(m):
    return f"{m // 60:02d}:{m % 60:02d}"


def _draw_rows(dr, rng, th, theme, shown, cols, xs, hy, iy1, n):
    ix0, ix1 = xs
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
        K.draw_mono(dr, (cols["STATE"], ty), st, TXT, th["dim"] if st == "SHLVD" else th["text"], bold=st == "UNACK")
        if st == "UNACK":
            dr.polygon([(cols["STATE"] - 14, ty + 2), (cols["STATE"] - 6, ty + lh // 2), (cols["STATE"] - 14, ty + lh - 2)],
                       fill=K.ALARM)
        rrec.append({"time_xy": (cols["TIME"], ty), "tag_xy": (cols["TAG"], ty), "pri_box": pb,
                     "state_xy": (cols["STATE"], ty)})
    return rrec


def answer(facts, params):
    rows, ro = facts["rows"], dict(facts.get("readouts", []))
    q = params["q"]
    if q == "latest":
        return max(rows, key=lambda r: r[0])[1]
    if q == "unack_high":
        return sum(r[2] == "HIGH" and r[3] == "UNACK" for r in rows)
    if q == "oldest_unack_value":
        un = [r for r in rows if r[3] == "UNACK"]
        return ro.get(min(un, key=lambda r: r[0])[1]) if un else None
    if q == "latest_high_value":  # newest HIGH row -> its tag -> the LIVE VALUES panel
        hs = [r for r in rows if r[2] == "HIGH"]
        return ro.get(max(hs, key=lambda r: r[0])[1]) if hs else None
    if q == "unack_after":
        return sum(r[0] > params["after"] and r[3] == "UNACK" for r in rows)
    if q == "nth_latest_time":
        sel = sorted((r[0] for r in rows if params["pri"] in (None, r[2])), reverse=True)
        return sel[params["n"] - 1] if len(sel) >= params["n"] else None
    if q == "earliest_readout":  # every LIVE VALUES tag -> its alarm row -> compare times
        when = {r[1]: r[0] for r in rows}
        if any(t not in when for t in ro):
            return None
        return min(ro, key=lambda t: when[t])
    if q == "high_span":
        hs = sorted(int(r[0][:2]) * 60 + int(r[0][3:]) for r in rows if r[2] == "HIGH")
        return hs[-1] - hs[0] if len(hs) >= 2 else None
    if q == "unack_nth_value":
        un = sorted((r for r in rows if r[3] == "UNACK"), key=lambda r: r[0], reverse=True)
        return ro.get(un[params["n"] - 1][1]) if len(un) >= params["n"] else None
    if q == "count_pri_between":
        return sum(params["t1"] < r[0] < params["t2"] and r[2] in params["pris"] for r in rows)
    if q == "max_value_unack":
        st = {r[1]: r[3] for r in rows}
        c = [t for t in ro if st.get(t) == "UNACK"]
        return max(c, key=ro.get) if c else None
    if q == "count_before_high":
        hs = [_mins(r[0]) for r in rows if r[2] == "HIGH"]
        if not hs:
            return None
        th = max(hs)
        return sum(th - params["win"] <= _mins(r[0]) < th and params["st"] in (None, r[3]) for r in rows)
    if q == "value_diff":
        un, ak = [r for r in rows if r[3] == "UNACK"], [r for r in rows if r[3] == "ACK"]
        if not un or not ak:
            return None
        a, b = ro.get(max(un)[1]), ro.get(min(ak)[1])
        return None if a is None or b is None else abs(a - b)
    if q == "nth_high_after":
        hs = sorted(r for r in rows if r[2] == "HIGH" and r[0] > params["after"])
        return hs[params["n"] - 1][1] if len(hs) >= params["n"] else None
    if q == "kth_oldest":
        s = sorted(rows)
        return s[params["k"] - 1][1] if len(s) >= params["k"] else None
    if q == "largest_gap":
        s = sorted(rows)
        g = sorted((_mins(b[0]) - _mins(a[0]), b[1]) for a, b in zip(s, s[1:]))
        return g[-1][1] if len(g) >= 2 and g[-1][0] > g[-2][0] else None
    if q in ("bar_above", "bar_hop"):  # d13+: LIVE VALUES bar fill vs its red HI tick (px from the bar bottom)
        st = {r[1]: r[3] for r in rows}
        if q == "bar_hop" and any(t not in st for t, _, _ in facts["bars"]):
            return None
        return sum(f > hi and (q == "bar_above" or st[t] == "UNACK") for t, f, hi in facts["bars"])
    if q == "count_where":  # every condition at once: priority x state x time cut (x tag prefix)
        return sum(r[2] in params["pris"] and r[3] in params["sts"] and r[1][:2] in (params.get("pref") or r[1][:2])
                   and (r[0] > params["t"] if params["side"] == "after" else r[0] < params["t"]) for r in rows)
    if q == "value_sum":  # LIVE VALUES tag -> its row's priority and state -> add the matching values
        rr = {r[1]: r for r in rows}
        if any(t not in rr for t in ro):
            return None
        return sum(v for t, v in ro.items() if rr[t][2] in params["pris"] and rr[t][3] in params["sts"])
    hit = [r[0] for r in rows if r[1] == params["tag"]]  # q == "time"
    return hit[0] if len(hit) == 1 else None


def generate(rng, d):
    if d >= 11:
        return _generate_hard(rng, d)
    if d >= 6:
        return _generate_deep(rng, d)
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
    rrec = _draw_rows(dr, rng, th, theme, shown, cols, (ix0, ix1), hy, iy1, n)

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


def _generate_deep(rng, d):
    """d6..d8: longer list (15/17/19 rows) not in time order (d6 by priority, d7+ by tag) with the live
    values in a side column; every question needs a full scan of the times plus a second attribute or
    a hop into the other panel. Gaps between alarms shrink with level (near-equal times)."""
    n, nro = LEVELS[d]
    theme = pick(rng, ["dark", "light"])
    th = K.THEMES[theme]
    used: set = set()
    newest = int(rng.integers(240, 1440))
    gap = {6: 9, 7: 6}.get(d, 4)
    # d10 only: one quiet period a little longer than the rest (near-equal gaps, not a glaring one)
    big = int(rng.integers(2, n - 2)) if d == 10 else -1
    t, rows = newest, []
    for k in range(n):
        tg = K.tag(rng, pick(rng, list(DESC)), used)
        pri = pick(rng, ["HIGH", "MED", "MED", "LOW"])
        rows.append([_hhmm(t), tg, pri, "UNACK" if rng.random() < 0.45 else "ACK"])
        t -= int(rng.integers(1, gap + 1)) + (3 if k == big else 0)
    # guide: 3+ HIGH alarms (span / 2nd-newest questions), some UNACK, newest HIGH shown in LIVE VALUES
    for i in rng.permutation(n)[:3]:
        if sum(r[2] == "HIGH" for r in rows) < 3:
            rows[int(i)][2] = "HIGH"
    for i in rng.permutation(n)[:3]:
        if sum(r[3] == "UNACK" for r in rows) < 3:
            rows[int(i)][3] = "UNACK"
    if all(r[3] == "UNACK" for r in rows):
        rows[int(rng.integers(n))][3] = "ACK"
    rows = [tuple(r) for r in rows]
    # LIVE VALUES must hold every tag a hop question lands on: 2 (d9+: 3) newest UNACK, oldest ACK, newest HIGH
    un = sorted((r for r in rows if r[3] == "UNACK"), reverse=True)
    must = list(dict.fromkeys(([un[2][1]] if d >= 9 else []) + [un[0][1], un[1][1],
                               min(r for r in rows if r[3] == "ACK")[1], max(r for r in rows if r[2] == "HIGH")[1]]))
    others = [r[1] for r in rows if r[1] not in must]
    ro_tags = must + [others[int(i)] for i in rng.permutation(len(others))[:nro - len(must)]]
    ro_tags = [ro_tags[int(i)] for i in rng.permutation(len(ro_tags))]
    readouts = [(tg, int(rng.integers(0, 10000))) for tg in ro_tags]
    if d == 6:
        shown = sorted(rows, key=lambda r: (SORT_RANK[r[2]], -int(r[0][:2]) * 60 - int(r[0][3:])))
    else:
        shown = sorted(rows, key=lambda r: r[1])
    facts = {"rows": shown, "readouts": readouts}

    img, dr, (x0, y0, x1, y1) = K.chassis(rng, theme, K.plant_name(rng), "ALARM SUMMARY")
    split = x0 + 522
    sort = "PRIORITY" if d == 6 else "TAG"
    ix0, iy0, ix1, iy1 = K.panel(dr, (x0, y0, split, y1), th, f"ACTIVE ALARMS  SORT: {sort}", cap_size=RO)
    cols = {"TIME": ix0 + 8, "TAG": ix0 + 76, "DESCRIPTION": ix0 + 170, "PRI": ix0 + 360, "STATE": ix0 + 450}
    for name, x in cols.items():
        K.draw_mono(dr, (x, iy0), name, 10, th["dim"], bold=True)
    hy = iy0 + K.line_h(10) + 3
    dr.line([(ix0, hy), (ix1, hy)], fill=th["grid"])
    rrec = _draw_rows(dr, rng, th, theme, shown, cols, (ix0, ix1), hy, iy1, n)

    jx0, jy0, jx1, jy1 = K.panel(dr, (split + 6, y0, x1, y1), th, "LIVE VALUES", cap_size=RO)
    sh = 24
    ww = int(4 * K.digit_w(sh) + 0.3 * sh)
    step = (jy1 - jy0) / nro
    orec = []
    for j, (tg, v) in enumerate(readouts):
        cy = jy0 + (j + 0.5) * step
        wy = int(cy - sh * 1.36 / 2)
        txy = (jx0 + 6, int(cy - K.line_h(RO) / 2))
        K.draw_mono(dr, txy, tg, RO, th["text"], bold=True)
        org, _ = K.seg_window(dr, (jx1 - 6 - ww, wy), th, 4, sh)
        K.draw_7seg(dr, org, str(v).rjust(4), sh, "green", th["well"])
        orec.append({"tag_xy": txy, "org": org, "n": 4, "h": sh})
        if j:
            dr.line([(jx0 + 2, int(jy0 + j * step)), (jx1 - 2, int(jy0 + j * step))], fill=th["grid"])
    img, deg = K.degrade(img, rng, d)
    scene = {"theme": theme, "rows": shown, "readouts": readouts, "render": {"rows": rrec, "readouts": orec},
             "degradation": deg}

    qas = []
    m = {r[1]: _mins(r[0]) for r in rows}
    tags = [r[1] for r in rows]
    bydate = sorted(rows)
    cuts = [(_mins(a[0]) + _mins(b[0])) // 2 for a, b in zip(bydate, bydate[1:]) if _mins(b[0]) - _mins(a[0]) >= 2]
    ax = lambda kind, depth, cross: K.axes(kind, depth, n + nro, cross, True, deg)  # noqa: E731

    def add(tpl, text, atype, params, choices=False, **kw):
        a = answer(facts, params)
        if a is None:
            return
        qas.append(QA(tpl, text, atype, a, choices=options(rng, a, tags) if choices else None,
                      params=params, **kw))

    if d in (6, 9, 10):  # UNACK rows ranked by time -> 2nd (3rd at d9+) newest -> its tag in the other panel
        nth = 2 if d == 6 else 3
        add("unack_nth_value", f"Among the alarms that are still unacknowledged (UNACK), take the "
            f"{'SECOND' if nth == 2 else 'THIRD'} most recent one. What live value is shown for its tag?", "int",
            {"q": "unack_nth_value", "n": nth, "axes": ax("text+digits", 2 + nth, True)})
    if d in (6, 7) and len(cuts) >= 6:  # window bounded by two times x priority filter
        i = int(rng.integers(0, len(cuts) // 2))
        j = int(rng.integers(i + 3, len(cuts)))
        t1, t2 = _hhmm(cuts[i]), _hhmm(cuts[j])
        add("count_pri_between", f"How many MED or LOW priority alarms were raised between {t1} and {t2}?", "int",
            {"q": "count_pri_between", "t1": t1, "t2": t2, "pris": ["MED", "LOW"],
             "axes": ax("colour+text", 3, False)})
    if d in (6, 7, 9, 10):  # LIVE VALUES tag -> its ACK state in the list -> compare values of the UNACK ones
        st = {r[1]: r[3] for r in rows}
        c = sorted((v, t) for t, v in readouts if st[t] == "UNACK")
        if len(c) >= 2 and c[-1][0] - c[-2][0] >= 50:
            best = c[-1][1]
            qas.append(QA("max_value_unack", "Of the tags in the LIVE VALUES panel whose alarm is still "
                          "unacknowledged (UNACK), which one shows the highest live value?", "choice", best,
                          choices=options(rng, best, ro_tags),
                          params={"q": "max_value_unack", "axes": ax("text+digits", 2 * nro, True)}))
    if d in (7, 8, 9, 10):  # newest HIGH -> its time -> a window before it (x UNACK at d8+)
        thigh = max(_mins(r[0]) for r in rows if r[2] == "HIGH")
        win = {7: 10, 8: 15, 9: 15, 10: 20}[d]
        st = None if d == 7 else "UNACK"
        if all(v != thigh - win for v in m.values()):
            what = "alarms" if st is None else "still-unacknowledged (UNACK) alarms"
            add("count_before_high", f"How many {what} were raised in the {win} minutes before the most recent "
                "HIGH priority alarm (not counting that alarm itself)?", "int",
                {"q": "count_before_high", "win": win, "st": st, "axes": ax("colour+text", 4, False)})
    if d in (7, 8, 9, 10):  # two hops into the LIVE VALUES panel, then arithmetic
        add("value_diff", "Take the tag of the most recent UNACK alarm and the tag of the oldest ACK alarm. "
            "What is the difference between their live values (larger minus smaller)?", "int",
            {"q": "value_diff", "axes": ax("text+digits", 6, True)})
    if d in (7, 9) and cuts:
        after = _hhmm(pick(rng, cuts[: max(1, len(cuts) // 2)]))
        add("nth_high_after", f"Which tag raised the SECOND HIGH priority alarm after {after} (counting forward "
            "in time)?", "choice", {"q": "nth_high_after", "after": after, "n": 2,
                                     "axes": ax("colour+text", 4, False)}, choices=True)
    if d >= 8:  # sort all rows by time, then a positional (mid-list, d8) or gap (near-equal, d10) question
        k = int(rng.integers(n // 2 - 2, n // 2 + 3))
        if d == 8:
            add("kth_oldest", f"Counting from the oldest alarm (the oldest is number 1), which tag raised alarm "
                f"number {k}?", "choice", {"q": "kth_oldest", "k": k, "axes": ax("text", k + n, False)}, choices=True)
        g = sorted(_mins(b[0]) - _mins(a[0]) for a, b in zip(bydate, bydate[1:]))
        if d == 10 and len(g) >= 2 and g[-1] - g[-2] >= 2:
            add("largest_gap", "Which alarm came after the longest quiet period, i.e. the largest time gap since "
                "the alarm just before it? Give its tag.", "choice",
                {"q": "largest_gap", "axes": ax("text", 2 * n, False)}, choices=True)
    if len(qas) < 2:
        raise Reject("too few deep alarm questions")
    return Instance(image=img, scene=scene, qas=qas)


def _either(xs):
    return " or ".join(xs)


def _generate_hard(rng, d):
    """d11..d14: an alarm flood (26/32/38/44 rows) on a taller screen, sorted by tag (d11, d12) or priority
    (d13, d14), with a third state SHLVD (shelved: neither acknowledged nor UNACK) from d12. Questions
    combine two or three row conditions (priority x state x time cut, x tag prefix at d13+) over the whole
    list, or sum LIVE VALUES whose alarm row meets two conditions. Degradation stays at the d3 strength:
    the load is the flood and the conditions, never unreadable pixels."""
    n, nro = LEVELS[d]
    theme = pick(rng, ["dark", "light"])
    th = K.THEMES[theme]
    used: set = set()
    newest = int(rng.integers(300, 1440))
    t, rows = newest, []
    p_sh = 0.0 if d == 11 else 0.14
    for k in range(n):
        tg = K.tag(rng, pick(rng, list(DESC)), used)
        u = rng.random()
        st = "SHLVD" if u < p_sh else ("UNACK" if u < p_sh + 0.42 else "ACK")
        rows.append((_hhmm(t), tg, pick(rng, ["HIGH", "HIGH", "MED", "MED", "LOW"]), st))
        t -= int(rng.integers(1, 6))
    rows_t = sorted(rows)
    cuts = [(_mins(a[0]) + _mins(b[0])) // 2 for a, b in zip(rows_t, rows_t[1:]) if _mins(b[0]) - _mins(a[0]) >= 2]
    if len(cuts) < 8 or sum(r[3] == "UNACK" for r in rows) < 5:
        raise Reject("flood too even")
    if d >= 13:
        return _generate_bar(rng, d, rows, cuts, theme)
    # LIVE VALUES: tags of several UNACK and HIGH rows (so the sums have 2+ terms), the rest random
    pool = [r[1] for r in rows if r[3] == "UNACK" or r[2] == "HIGH"]
    pool = [pool[int(i)] for i in rng.permutation(len(pool))][: nro - 2]
    others = [r[1] for r in rows if r[1] not in pool]
    ro_tags = pool + [others[int(i)] for i in rng.permutation(len(others))[: nro - len(pool)]]
    ro_tags = [ro_tags[int(i)] for i in rng.permutation(len(ro_tags))]
    readouts = [(tg, int(rng.integers(0, 10000))) for tg in ro_tags]
    if d <= 12:
        shown, sort = sorted(rows, key=lambda r: r[1]), "TAG"
    else:
        shown, sort = sorted(rows, key=lambda r: (SORT_RANK[r[2]], r[1])), "PRIORITY"
    facts = {"rows": shown, "readouts": readouts}

    rh = 18
    hgt = max(K.H, 36 + 30 + 22 + n * rh + 12)
    img, dr, (x0, y0, x1, y1) = K.chassis(rng, theme, K.plant_name(rng), "ALARM SUMMARY", h=hgt)
    split = x0 + 522
    ix0, iy0, ix1, iy1 = K.panel(dr, (x0, y0, split, y1), th, f"ACTIVE ALARMS  SORT: {sort}", cap_size=RO)
    cols = {"TIME": ix0 + 8, "TAG": ix0 + 76, "DESCRIPTION": ix0 + 170, "PRI": ix0 + 360, "STATE": ix0 + 450}
    for name, x in cols.items():
        K.draw_mono(dr, (x, iy0), name, 10, th["dim"], bold=True)
    hy = iy0 + K.line_h(10) + 3
    dr.line([(ix0, hy), (ix1, hy)], fill=th["grid"])
    rrec = _draw_rows(dr, rng, th, theme, shown, cols, (ix0, ix1), hy, min(iy1, hy + 4 + n * rh), n)

    jx0, jy0, jx1, jy1 = K.panel(dr, (split + 6, y0, x1, y1), th, "LIVE VALUES", cap_size=RO)
    sh = 24
    ww = int(4 * K.digit_w(sh) + 0.3 * sh)
    step = min(60.0, (jy1 - jy0) / nro)
    orec = []
    for j, (tg, v) in enumerate(readouts):
        cy = jy0 + (j + 0.5) * step
        wy = int(cy - sh * 1.36 / 2)
        txy = (jx0 + 6, int(cy - K.line_h(RO) / 2))
        K.draw_mono(dr, txy, tg, RO, th["text"], bold=True)
        org, _ = K.seg_window(dr, (jx1 - 6 - ww, wy), th, 4, sh)
        K.draw_7seg(dr, org, str(v).rjust(4), sh, "green", th["well"])
        orec.append({"tag_xy": txy, "org": org, "n": 4, "h": sh})
        if j:
            dr.line([(jx0 + 2, int(jy0 + j * step)), (jx1 - 2, int(jy0 + j * step))], fill=th["grid"])
    img, deg = K.degrade(img, rng, 3)
    scene = {"theme": theme, "rows": shown, "readouts": readouts, "render": {"rows": rrec, "readouts": orec},
             "degradation": deg}

    qas = []
    tags = [r[1] for r in rows]
    ax = lambda kind, depth, cross: K.axes(kind, depth, n + nro, cross, True, deg)  # noqa: E731

    def add(tpl, text, atype, params, choices=False):
        a = answer(facts, params)
        if a is None:
            return
        qas.append(QA(tpl, text, atype, a, choices=options(rng, a, tags) if choices else None, params=params))

    # two (d11, d12) or three (d13, d14) conditions on every row, plus a tag prefix at d13+
    pris = pick(rng, [["HIGH"], ["HIGH", "MED"], ["MED", "LOW"]])
    sts = ["UNACK"] if d == 11 else pick(rng, [["UNACK"], ["ACK", "SHLVD"], ["UNACK", "SHLVD"]])
    side = pick(rng, ["after", "before"])
    tcut = _hhmm(cuts[int(rng.integers(len(cuts) // 4, 3 * len(cuts) // 4))])
    pref = pick(rng, sorted({r[1][:2] for r in rows})) if d >= 13 else None
    where = (f"How many alarms in the list have priority {_either(pris)}, state {_either(sts)}, and were raised "
             f"{side} {tcut}" + (f", with a tag starting {pref}" if pref else "") + "?")
    add("count_where", where, "int", {"q": "count_where", "pris": pris, "sts": sts, "side": side, "t": tcut,
                                       "pref": pref, "axes": ax("colour+text", 3 + bool(pref), False)})
    vp = pick(rng, [["HIGH"], ["HIGH", "MED"]])
    vs = ["UNACK"] if d <= 12 else pick(rng, [["UNACK"], ["UNACK", "SHLVD"]])
    if 2 <= answer(facts, {"q": "count_where", "pris": vp, "sts": vs, "side": "after", "t": "00:00"}):
        rr = {r[1]: r for r in rows}
        if sum(rr[t][2] in vp and rr[t][3] in vs for t, _ in readouts) >= 2:
            add("value_sum", f"Add up the live values shown in the LIVE VALUES panel for every tag whose alarm has "
                f"priority {_either(vp)} and state {_either(vs)}. What is the total?", "int",
                {"q": "value_sum", "pris": vp, "sts": vs, "axes": ax("colour+text+digits", 2 * nro, True)})
    if d in (12, 14):  # a deep positional question in the time order of a list that is not in time order
        k = int(rng.integers(n // 2 - 3, n // 2 + 4))
        add("kth_oldest", f"Counting from the oldest alarm (the oldest is number 1), which tag raised alarm "
            f"number {k}?", "choice", {"q": "kth_oldest", "k": k, "axes": ax("text", k + n, False)}, choices=True)
    if d >= 13:
        add("unack_nth_value", "Among the alarms that are still unacknowledged (UNACK), take the FOURTH most "
            "recent one. What live value is shown for its tag?", "int",
            {"q": "unack_nth_value", "n": 4, "axes": ax("text+digits", 6, True)})
    if len(qas) < 2:
        raise Reject("too few hard alarm questions")
    return Instance(image=img, scene=scene, qas=qas)


BAR_H = 64


def _generate_bar(rng, d, rows, cuts, theme):
    """d13/d14: the LIVE VALUES panel shows a tick-only vertical bar per tag (green fill, red HI tick, no
    digits). Every fill edge sits 8..13 px (d14: 8..9) from its tick centre, >= MARGIN_PX clear rows.
    d13 asks how many bars are above HI (target count uniform 2..8) and keeps the three-condition list count
    with a tag prefix; d14 asks only the cross-panel hop: bars above HI whose alarm row is still UNACK
    (target count uniform 1..6) over 16 bars in three columns, 10..12 of them UNACK, so nearly every bar
    is a fine read that counts, plus a lookup in a 44-row list sorted by priority."""
    n, nro = LEVELS[d]
    th = K.THEMES[theme]
    un = [r[1] for r in rows if r[3] == "UNACK"]
    other = [r[1] for r in rows if r[3] != "UNACK"]
    nu = int(rng.integers(nro // 2, nro // 2 + 3)) if d == 13 else int(rng.integers(10, 13))
    if len(un) < nu or len(other) < nro - nu:
        raise Reject("too few unack for bars")
    ut = [un[int(i)] for i in rng.permutation(len(un))[:nu]]
    ot = [other[int(i)] for i in rng.permutation(len(other))[:nro - nu]]
    if d == 13:
        tags = [t for t in ut + ot]
        tags = [tags[int(i)] for i in rng.permutation(len(tags))]
        k = int(rng.integers(2, 9))
        above = set(tags[:k])
    else:
        k = int(rng.integers(1, 7))
        above = set(ut[:k]) | {t for t in ot if rng.random() < 0.5}
        tags = ut + ot
    tags = [tags[int(i)] for i in rng.permutation(len(tags))]
    bars, gaps = [], []
    for tg in tags:
        g = int(rng.integers(8, 14 if d == 13 else 10))
        hi = int(rng.integers(18, 49))
        f = hi + g if tg in above else hi - g
        bars.append((tg, f, hi))
        gaps.append(K.edge_gap(f, hi))
    if not all(K.margin_ok(g) for g in gaps):
        raise Reject("bar margin")
    shown = sorted(rows, key=lambda r: (SORT_RANK[r[2]], r[1]))
    facts = {"rows": shown, "bars": bars}

    rh = 18
    hgt = max(K.H, 36 + 30 + 22 + n * rh + 12)
    img, dr, (x0, y0, x1, y1) = K.chassis(rng, theme, K.plant_name(rng), "ALARM SUMMARY", h=hgt)
    split = x0 + 522
    ix0, iy0, ix1, iy1 = K.panel(dr, (x0, y0, split, y1), th, "ACTIVE ALARMS  SORT: PRIORITY", cap_size=RO)
    cols = {"TIME": ix0 + 8, "TAG": ix0 + 76, "DESCRIPTION": ix0 + 170, "PRI": ix0 + 360, "STATE": ix0 + 450}
    for name, x in cols.items():
        K.draw_mono(dr, (x, iy0), name, 10, th["dim"], bold=True)
    hy = iy0 + K.line_h(10) + 3
    dr.line([(ix0, hy), (ix1, hy)], fill=th["grid"])
    rrec = _draw_rows(dr, rng, th, theme, shown, cols, (ix0, ix1), hy, min(iy1, hy + 4 + n * rh), n)

    jx0, jy0, jx1, jy1 = K.panel(dr, (split + 6, y0, x1, y1), th, "LIVE VALUES", cap_size=RO)
    nc = 2 if d == 13 else 3
    nr = (nro + nc - 1) // nc
    cw, step = (jx1 - jx0) // nc, min(130, (jy1 - jy0) // nr)
    brec = []
    for j, (tg, f, hi) in enumerate(bars):
        r, c = divmod(j, nc)
        cx0, cy0 = jx0 + c * cw, jy0 + r * step
        txy = (cx0 + (cw - K.mono_w(tg, RO)) // 2, cy0 + 6)
        K.draw_mono(dr, txy, tg, RO, th["text"], bold=True)
        by = cy0 + 6 + K.line_h(RO) + 10
        box = (cx0 + cw // 2 - 8, by, cx0 + cw // 2 + 8, by + BAR_H)
        K.draw_vbar(dr, box, f / BAR_H, hi / BAR_H, {"well": th["well"], "frame": th["lo"]})
        brec.append({"box": box, "tag_xy": txy})
        if r:
            dr.line([(jx0 + 2, cy0), (jx1 - 2, cy0)], fill=th["grid"])
    img, deg = K.degrade(img, rng, 3)
    scene = {"theme": theme, "rows": shown, "bars": bars, "render": {"rows": rrec, "bars": brec},
             "degradation": deg}
    ax = lambda kind, depth, cross: K.axes(kind, depth, n + nro, cross, True, deg)  # noqa: E731
    near = sum(1 for g in gaps if g <= 12)
    meta = {"margin_px": int(min(gaps)), "near_n": int(near)}
    qas = []
    if d == 13:
        pris = pick(rng, [["HIGH"], ["HIGH", "MED"], ["MED", "LOW"]])
        sts = pick(rng, [["UNACK"], ["ACK", "SHLVD"], ["UNACK", "SHLVD"]])
        side = pick(rng, ["after", "before"])
        tcut = _hhmm(cuts[int(rng.integers(len(cuts) // 4, 3 * len(cuts) // 4))])
        pref = pick(rng, sorted({r[1][:2] for r in rows}))
        params = {"q": "count_where", "pris": pris, "sts": sts, "side": side, "t": tcut, "pref": pref,
                  "axes": ax("colour+text", 4, False)}
        qas.append(QA("count_where", f"How many alarms in the list have priority {_either(pris)}, state "
                      f"{_either(sts)}, and were raised {side} {tcut}, with a tag starting {pref}?", "int",
                      answer(facts, params), params=params))
        params = {"q": "bar_above", **meta, "axes": ax("graphical", nro, False)}
        text = ("Each tag in the LIVE VALUES panel has a vertical bar (green fill rising from the bottom) with a "
                "red HI tick across it; the values are not printed. How many bars have their green fill reaching "
                "above the red HI tick?")
    else:
        params = {"q": "bar_hop", **meta, "axes": ax("graphical+text", 2 * nro, True)}
        text = ("Each tag in the LIVE VALUES panel has a vertical bar (green fill rising from the bottom) with a "
                "red HI tick across it; the values are not printed. How many of those tags have their green fill "
                "reaching above the red HI tick AND an alarm that is still unacknowledged (UNACK) in the list?")
    qas.append(QA(params["q"], text, "int", answer(facts, params), params=params))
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
        st = "UNACK" if marked and word in ("UNACK", None) else (word if not marked and word in ("ACK", "SHLVD") else None)
        if not tm or len(tm) != 5 or tg is None or tg in seen or pri is None or st not in ("ACK", "UNACK", "SHLVD"):
            return None
        seen.add(tg)
        rows.append((tm, tg, pri, st))
    if "bars" in scene["render"]:  # d13+: tag above a tick-only bar
        bars = []
        for rec in scene["render"]["bars"]:
            tg = K.read_tag(arr, rec["tag_xy"], RO, bright, bold=True)
            r = K.read_vbar(arr, rec["box"])
            if tg is None or r is None:
                return None
            y1 = rec["box"][3]
            bars.append((tg, y1 - r["fill_top_y"], y1 - r["tick_y"]))
        return {"rows": rows, "bars": bars}
    ro = []
    for o in scene["render"]["readouts"]:
        tg = K.read_tag(arr, o["tag_xy"], RO, bright, bold=True)
        s = K.read_7seg(arr, o["org"], o["n"], o["h"])
        if tg is None or s is None or not s.strip().isdigit():
            return None
        ro.append((tg, int(s.strip())))
    return {"rows": rows, "readouts": ro}
