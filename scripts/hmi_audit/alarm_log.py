"""Independent alarm-summary checker: finds the list header (TIME / PRI / STATE glyphs), reads one row per
priority cell (priority from the cell colour, time and tag by glyph OCR, UNACK from the red marker), reads
the LIVE VALUES tags and 7-segment values, and answers the question from that reading alone.
No scenetruth imports; layout offsets are COPIED render-spec literals."""
from __future__ import annotations

import re

import numpy as np

from . import core, lcd

TXT, RO = 12, 12
COL = {"TIME": 8, "TAG": 76, "PRI": 360, "STATE": 450}  # COPIED column offsets from the list's left edge
PRI_COLOURS = {"HIGH": core.ALARM, "MED": core.WARN, "LOW": core.CYAN}
TAG_PATS = ["AA-999", "AA-999s"]


def _tag(g, x, y, size=TXT):
    best = (None, -1.0)
    p = core.pitch(size)
    bb = core.ink_bbox(g, (x - 1, y + 2, x + 7 * p + 1, y + core.line_h(size) - 2))
    pats = TAG_PATS
    if bb is not None:  # pick the pattern by ink width: "LT-252B" scores near "LT-252" (the 6 px tail is a weak signal)
        pats = [q for q in TAG_PATS if len(q) == round((bb[2] - x + 1) / p)] or TAG_PATS
    for pat in pats:
        txt, sc, _, _ = core.read_at(g, x, y, size, True, pat, search=2)
        if txt is not None and sc > best[1] + (0.04 if len(pat) > 6 else 0):
            best = (txt, sc)
    if best[0] is None or best[1] < 0.5:
        raise core.Abstain(f"tag-unread at {x},{y}")
    # a trailing A/B/C must have ink; a 6-char tag must have none after it. Judged on the whole-tag ink box:
    # a tail-only box rescales its ink threshold to the local contrast and takes scan-line stripes for ink.
    tail = bb is not None and bb[2] > x + 6 * p
    if tail != (len(best[0]) == 7):
        raise core.Abstain(f"tag-length {best[0]}")
    return best[0]


def header(g):
    hits = core.find_all(g, "STATE", 10, True, min_score=0.6)
    pris = core.find_all(g, "PRI", 10, True, min_score=0.6)
    times = core.find_all(g, "TIME", 10, True, min_score=0.6)
    for _, sx, sy in hits:
        ix0 = sx - COL["STATE"]
        if any(abs(px - (ix0 + COL["PRI"])) <= 3 and abs(py - sy) <= 3 for _, px, py in pris) and \
                any(abs(tx - (ix0 + COL["TIME"])) <= 3 and abs(ty - sy) <= 3 for _, tx, ty in times):
            return ix0, sy
    raise core.Abstain("no-header")


def _hue_cells(a, hy, px0):
    """PRI cells by saturation row profile + hue class: the cell's white caption splits the colour mask and
    glare / the light theme shift the shades, but each cell row stays a solid band of one hue."""
    sub = a[hy:, px0 - 3:px0 + 66]
    sat = (sub.max(-1) - sub.min(-1)) > 60
    on = sat.sum(1) > 30
    cells, y = [], 0
    while y < len(on):
        if not on[y]:
            y += 1
            continue
        y2 = y
        while y2 + 1 < len(on) and on[y2 + 1]:
            y2 += 1
        if 10 <= y2 - y + 1 <= 28:
            px = sub[y:y2 + 1][sat[y:y2 + 1]]
            r, g, b = px.mean(0)
            pri = "LOW" if b > r else "MED" if g > 0.65 * r and g - b > 60 else "HIGH" if r - g > 60 else None
            if pri is None:
                raise core.Abstain("pri-hue")
            cells.append((hy + y, hy + y2, pri))
        y = y2 + 1
    return cells


def rows(a, g, ix0, iy0):
    hy = iy0 + core.line_h(10) + 3
    px0 = ix0 + COL["PRI"]
    try:
        return _rows(a, g, ix0, hy, _colour_cells(a, g, hy, px0))
    except core.Abstain as e:
        if not str(e).startswith(("no-pri-cells", "gap-in-list", "first-row-missed", "uneven-cells")):
            raise
    return _rows(a, g, ix0, hy, _hue_cells(a, hy, px0))


def _colour_cells(a, g, hy, px0):
    cells = []
    for pri, rgb in PRI_COLOURS.items():
        m = np.zeros(g.shape, bool)
        sub = core.cdist(a[hy:, px0 - 3:px0 + 66], rgb) < 55
        m[hy:, px0 - 3:px0 + 66] = sub
        for c in core.components(m, 120):
            if 52 <= c["w"] <= 66 and 10 <= c["h"] <= 28 and c["n"] > 0.5 * c["w"] * c["h"]:
                cells.append((c["y0"], c["y1"], pri))
    return cells


def _rows(a, g, ix0, hy, cells):
    if len(cells) < 3:
        raise core.Abstain("no-pri-cells")
    cells.sort()
    hs = [y1 - y0 for y0, y1, _ in cells]
    if max(hs) - min(hs) > 4:
        raise core.Abstain("uneven-cells")
    steps = np.diff([y0 for y0, _, _ in cells])
    if len(steps) and (steps.max() - steps.min() > 3):
        raise core.Abstain("gap-in-list")
    if cells[0][0] - hy > (steps.min() if len(steps) else 26) * 0.8:  # a missed top row (e.g. glare on red)
        raise core.Abstain("first-row-missed")
    lh = core.line_h(TXT)
    out = []
    for y0, y1, pri in cells:
        ry0, ry1 = y0 - 1, y1 + 1
        tm, sc, pos = core.ocr_box(g, (ix0 + 3, ry0, ix0 + COL["TAG"] - 4, ry1 + 1), [(TXT, False)], ["99:99"])
        if tm is None or sc < 0.5 or int(tm[:2]) > 23 or int(tm[3:]) > 59:
            raise core.Abstain(f"time-unread {tm}")
        ty = pos[1]
        tg, tsc, _ = core.ocr_box(g, (ix0 + COL["TAG"] - 3, ry0, ix0 + 166, ry1 + 1), [(TXT, True)], TAG_PATS)
        if tg is None or tsc < 0.5:
            raise core.Abstain(f"tag-unread {tg}")
        sx = ix0 + COL["STATE"]
        tri = a[ty + 3:ty + lh - 3, sx - 13:sx - 9].reshape(-1, 3)
        red = float((core.cdist(tri, core.ALARM) < 70).mean())
        if 0.15 < red < 0.5:
            raise core.Abstain("marker-unsure")
        st = "UNACK" if red >= 0.5 else "ACK"
        if st == "ACK":  # no marker: ACK, or SHLVD (shelved, dim word, hard levels) told apart by the word
            w, wsc, _ = core.ocr_box(g, (sx - 3, ty + 1, sx + 48, ty + lh - 1), [(TXT, False)], ["AAA", "AAAAA"])
            if w is not None and wsc >= 0.5 and w.startswith("SH"):
                st = "SHLVD"
        out.append((tm, tg, pri, st))
    # the next row slot below the last must be empty (no clipped row)
    if len({r[0] for r in out}) != len(out) or len({r[1] for r in out}) != len(out):
        raise core.Abstain("duplicate-row")
    return out


def readouts(a, g, go, ix0):
    hit = core.find_text(g, "LIVE VALUES", [(RO, True), (RO, False)], min_score=0.6)
    if not hit:
        raise core.Abstain("no-live-values")
    _, lx, ly, _, _ = hit[0]
    region = (lx - 8, ly + core.line_h(RO) + 4, a.shape[1], a.shape[0] - 30)
    wells = [w for w in core.find_wells(a, region, min_h=14, union=True) if 3 <= w["n"] <= 5]
    if not wells:
        raise core.Abstain("no-wells")
    wid = float(np.median([w["x1"] - w["x0"] for w in wells]))
    part = [w for w in wells if abs(w["x1"] - w["x0"] - wid) > 4]  # every well is 4 cells wide: a narrow one is a split
    wells = [w for w in wells if w not in part]
    if not wells:
        raise core.Abstain("no-wells")
    ro = {}
    side = len({w["y0"] // 10 for w in wells}) > 1  # stacked rows: tag left of the well
    # every readout tag needs its well: count the tag text bands (stacked) or tag groups (one row)
    m = core.ink_mask(go)
    if side:
        prof = m[int(region[1]):int(region[3]), int(lx) - 4:min(w["x0"] for w in wells) - 4].any(1)
    else:
        top = min(w["y0"] for w in wells)
        prof = m[top - core.line_h(RO) - 8:top - 2, int(lx) - 4:].any(0)
        prof = np.convolve(prof, np.ones(15), "same") > 0  # glyph gaps -> one run per tag
    runs = int((np.diff(prof.astype(int)) == 1).sum() + prof[0])
    ro["_missed"] = f"{len(wells)}/{runs}" if part or runs != len(wells) else None  # only whole-panel questions need all
    for w in wells:
        txt, info = core.read_well(a, w)
        v = core.seg_value(txt)
        if v is None:  # ghost fit failed (glare / low contrast): ink-anchored segment fit from the lcd checker
            v = lcd.read_digits(a, w)
        if side:
            cy = (w["y0"] + w["y1"]) / 2
            box = (lx - 4, cy - 14, w["x0"] - 4, cy + 14)
        else:
            cx = (w["x0"] + w["x1"]) / 2
            box = (cx - 60, w["y0"] - core.line_h(RO) - 8, cx + 60, w["y0"] - 2)
        bb = core.ink_bbox(go, box)
        if bb is None:
            raise core.Abstain("readout-tag-missing")
        _, top_bot, _ = core.bank(RO, True)
        tg = _tag(go, bb[0] - 1, bb[1] - top_bot[0], RO)
        if tg in ro and tg != "_missed":
            raise core.Abstain("duplicate-readout")
        ro[tg] = v
    return ro


def _m(t):
    return core.tmin(t)


def solve(q, R, ro_fn, choices):
    un = [r for r in R if r[3] == "UNACK"]
    ak = [r for r in R if r[3] == "ACK"]

    def ro_of(tag):
        ro = ro_fn()
        if tag not in ro:  # a suffix letter is the weakest glyph: match on the AA-999 stem when it is unique
            stem = [k for k in ro if k[:6] == tag[:6]]
            if len(stem) != 1 or sum(r[1][:6] == tag[:6] for r in R) != 1:
                raise core.Abstain(f"tag-not-in-live {tag}")
            tag = stem[0]
        return ro[tag]

    if q.startswith("Which tag raised the most recent alarm"):
        return max(R)[1]
    if q.startswith("How many HIGH priority alarms are still unacknowledged"):
        return sum(r[2] == "HIGH" for r in un)
    m = re.match(r"At what time \(HH:MM\) did (\S+) alarm\?", q)
    if m:
        hit = [r[0] for r in R if r[1] == m.group(1)]
        if len(hit) != 1:
            raise core.Abstain("tag-not-in-list")
        return hit[0]
    if q.startswith("What live value is shown for the tag of the oldest unacknowledged"):
        if not un:
            raise core.Abstain("no-unack")
        return ro_of(min(un)[1])
    m = re.search(r"take the (\w+) most recent one", q)
    if m:
        n = ["FIRST", "SECOND", "THIRD", "FOURTH"].index(m.group(1)) + 1
        s = sorted(un, reverse=True)
        if len(s) < n:
            raise core.Abstain("few-unack")
        return ro_of(s[n - 1][1])
    if q.startswith("Take the tag of the most recent UNACK alarm and the tag of the oldest ACK"):
        if not un or not ak:
            raise core.Abstain("no-unack-or-ack")
        return abs(ro_of(max(un)[1]) - ro_of(min(ak)[1]))
    m = re.search(r"How many ([A-Za-z ]+?) priority alarms were raised between (\d\d:\d\d) and (\d\d:\d\d)", q)
    if m:
        pris = set(re.split(r" (?:OR|or) ", m.group(1)))
        return sum(m.group(2) < r[0] < m.group(3) and r[2] in pris for r in R)
    if q.startswith("Of the tags in the LIVE VALUES panel whose alarm is still unacknowledged"):
        ro = dict(ro_fn())
        if ro.pop("_missed"):
            raise core.Abstain("wells-missed")
        st = {r[1]: r[3] for r in R}

        def st_of(t):  # glare can drop a log row's suffix letter: fall back to the AA-999 stem when unique
            if t in st:
                return st[t]
            hit = [k for k in st if k[:6] == t[:6]]
            if len(hit) == 1 and sum(k[:6] == t[:6] for k in ro) == 1:
                return st[hit[0]]
            return None

        c = [t for t in ro if st_of(t) == "UNACK"]
        if not c:
            raise core.Abstain("no-candidates")
        best = max(ro[t] for t in c)
        if [ro[t] for t in c].count(best) != 1:
            raise core.Abstain("max-tie")
        return max(c, key=ro.get)
    m = re.search(r"raised in the (\d+) minutes before the most recent HIGH", q)
    if m:
        hs = [_m(r[0]) for r in R if r[2] == "HIGH"]
        if not hs:
            raise core.Abstain("no-high")
        th, win = max(hs), int(m.group(1))
        need = "UNACK" if "unacknowledged" in q else None
        return sum(th - win <= _m(r[0]) < th and need in (None, r[3]) for r in R)
    m = re.search(r"raised the (\w+) HIGH priority alarm after (\d\d:\d\d)", q)
    if m:
        n = ["FIRST", "SECOND", "THIRD", "FOURTH"].index(m.group(1)) + 1
        hs = sorted(r for r in R if r[2] == "HIGH" and r[0] > m.group(2))
        if len(hs) < n:
            raise core.Abstain("few-high")
        return hs[n - 1][1]
    m = re.search(r"which tag raised alarm number (\d+)\?", q)
    if m:
        k, s = int(m.group(1)), sorted(R)
        if len(s) < k:
            raise core.Abstain("few-rows")
        return s[k - 1][1]
    if q.startswith("Which alarm came after the longest quiet period"):
        s = sorted(R)
        gaps = sorted((_m(b[0]) - _m(a[0]), b[1]) for a, b in zip(s, s[1:]))
        if len(gaps) < 2 or gaps[-1][0] == gaps[-2][0]:
            raise core.Abstain("gap-tie")
        return gaps[-1][1]
    m = re.match(r"How many alarms in the list have priority (.+?), state (.+?), and were raised (after|before) "
                 r"(\d\d:\d\d)(?:, with a tag starting (\w\w))?\?", q)
    if m:
        pris, sts = set(m.group(1).split(" or ")), set(m.group(2).split(" or "))
        side, t, pref = m.group(3), m.group(4), m.group(5)
        return sum(r[2] in pris and r[3] in sts and (pref is None or r[1][:2] == pref)
                   and (r[0] > t if side == "after" else r[0] < t) for r in R)
    m = re.match(r"Add up the live values shown in the LIVE VALUES panel for every tag whose alarm has priority "
                 r"(.+?) and state (.+?)\. What is the total\?", q)
    if m:
        pris, sts = set(m.group(1).split(" or ")), set(m.group(2).split(" or "))
        ro = dict(ro_fn())
        if ro.pop("_missed"):
            raise core.Abstain("wells-missed")
        rr = {r[1]: r for r in R}
        if any(t not in rr for t in ro):
            raise core.Abstain("live-tag-not-in-list")
        return sum(v for t, v in ro.items() if rr[t][2] in pris and rr[t][3] in sts)
    raise core.Abstain("unknown-template")


BAR_H, BAR_GAP = 64, 10  # COPIED: d13+ LIVE VALUES bar height and tag-to-bar spacing


def bars(rgb, go):
    """d13+: one (tag, above) per red HI tick in LIVE VALUES; the fill bottom places the bar, the tag is the
    text line BAR_GAP px above the bar top. A fill edge within 2 px of the tick centre abstains."""
    out = []
    lh = core.line_h(RO)
    _, top_bot, _ = core.bank(RO, True)
    for t in core.tick_marks(rgb, 0):
        cx, cy = (t["x0"] + t["x1"]) / 2, t["cy"]
        hw = max(2, int(t["w"] * 0.18))
        top, bot = core.vbar_top(rgb, int(cx - hw), int(cx + hw), int(cy) - 70, int(cy) + 70)
        if abs(top - cy) < 4:
            raise core.Abstain("margin<2px")
        ty = bot + 1 - BAR_H - BAR_GAP - lh
        bb = core.ink_bbox(go, (cx - 34, ty - 3, cx + 34, ty + lh + 2))  # 3-column cells are ~70 px
        if bb is None:
            raise core.Abstain("bar-tag-missing")
        out.append((_tag(go, bb[0] - 1, bb[1] - top_bot[0], RO), top < cy))
    if len(out) not in (10, 16) or len({b[0] for b in out}) != len(out):
        raise core.Abstain(f"bar-count {len(out)}")
    return out


def check(rgb: np.ndarray, task: dict):
    a = rgb.astype(np.float64)
    g = core.lum(a)
    ix0, iy0 = header(g)
    go = g if core.theme_of(a) == "dark" else 255.0 - g  # glyph bank is light-on-dark
    q = task["question"]
    if "red HI tick" in q:
        B = bars(rgb, go)
        if "UNACK" not in q:
            return sum(ab for _, ab in B), {"bars": len(B)}
        R = rows(a, go, ix0, iy0)
        st = {r[1]: r[3] for r in R}
        n = 0
        for tg, ab in B:
            if tg not in st:  # a suffix letter is the weakest glyph: match on the AA-999 stem when unique
                stem = [k for k in st if k[:6] == tg[:6]]
                if len(stem) != 1 or sum(b[0][:6] == tg[:6] for b in B) != 1:
                    raise core.Abstain(f"bar-tag-not-in-list {tg}")
                tg = stem[0]
            n += ab and st[tg] == "UNACK"
        return n, {"bars": len(B), "rows": len(R)}
    R = rows(a, go, ix0, iy0)
    cache = {}

    def ro_fn():
        if "ro" not in cache:
            cache["ro"] = readouts(a, g, go, ix0)
        return cache["ro"]

    ans = solve(task["question"], R, ro_fn, task.get("choices"))
    if task.get("choices") and isinstance(ans, str) and ans not in task["choices"]:
        raise core.Abstain(f"not-a-choice {ans}")
    return ans, {"rows": len(R), "unack": sum(r[3] == "UNACK" for r in R)}
