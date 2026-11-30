"""Independent shift-handover checker: finds every breaker box by its fill colour (red = CLOSED,
green = OPEN), splits them into the SHIFT A (upper) and SHIFT B (lower) panels, OCRs the tag under each
box, matches the panels by tag and answers from that reading alone.  d>=6 screens ("LOAD AMPS") also
read the amps line at the foot of each feeder (stagger-aware tags, 11 px bold amps).  No scenetruth imports."""
from __future__ import annotations

import re

import numpy as np

from . import core

TAG_FONT = [(12, True)]
TAG_PATTERNS = ["AA-999", "AA-999s"]


def _close(m: np.ndarray, r: int = 3) -> np.ndarray:
    """Fill the 2-px white state glyph drawn inside each box."""
    h = np.roll(m, r, 1) & np.roll(m, -r, 1)
    v = np.roll(m, r, 0) & np.roll(m, -r, 0)
    return m | h | v


def _fill(a: np.ndarray, state: str) -> np.ndarray:
    """Red / green fill by hue dominance, so glare and contrast loss do not drop boxes."""
    r, g, b = a[..., 0], a[..., 1], a[..., 2]
    if state == "CLOSED":
        return (r - g > 70) & (r - b > 70)
    return (g - r > 50) & (g - b > 30)


def breakers(a: np.ndarray):
    found = []
    for state in ("CLOSED", "OPEN"):
        for c in core.components(_close(_fill(a, state)), min_px=150):
            if 16 <= c["w"] <= 36 and abs(c["w"] - c["h"]) <= 3 and c["n"] > 0.8 * c["w"] * c["h"]:
                found.append({**c, "state": state})
    if len(found) < 4:
        raise core.Abstain("no-breakers")
    if max(c["w"] for c in found) - min(c["w"] for c in found) > 3:
        raise core.Abstain("uneven-boxes")
    ys = sorted({c["y0"] for c in found})
    rows = [[c for c in found if abs(c["y0"] - ys[0]) <= 4], [c for c in found if abs(c["y0"] - ys[-1]) <= 4]]
    if ys[-1] - ys[0] < 60 or len(rows[0]) + len(rows[1]) != len(found) or len(rows[0]) != len(rows[1]):
        raise core.Abstain("panel-split")
    return [sorted(r, key=lambda c: c["x0"]) for r in rows]


def read_tags(g: np.ndarray, row, stagger: bool = False):
    p = core.pitch(12)
    out = {}
    for j, c in enumerate(row):
        cx = (c["x0"] + c["x1"]) // 2
        box = (cx - 4 * p, c["y1"] + 9, cx + 4 * p, c["y1"] + 10 + core.line_h(12))
        if stagger:  # COPIED d8 layout: every second feeder's tag sits one line lower; neighbours crowd the box
            box = (cx - 3.5 * p - 1, box[1], cx + 3.5 * p + 1, box[3])
        bb = core.ink_bbox(g, box, 0.45)
        if stagger and j % 2:
            dy = core.line_h(12) + 5
            box = (box[0], box[1] + dy, box[2], box[3] + dy)
            bb = core.ink_bbox(g, box, 0.45)
        if bb is None:
            raise core.Abstain("tag-no-ink")
        n = round((bb[2] - bb[0] + 2) / p)  # pick the pattern by ink width: "CB-735C" scores near "CB-735"
        pats = [q for q in TAG_PATTERNS if len(q) == n]
        if not pats:
            raise core.Abstain(f"tag-width {n}")
        txt, sc, _ = core.ocr_box(g, box, TAG_FONT, pats)
        if txt is None or sc < 0.6 or not txt.startswith("CB-"):
            raise core.Abstain(f"tag-unread {txt}")
        if txt in out:
            raise core.Abstain(f"tag-twice {txt}")
        out[txt] = c["state"]
        c["tag"] = txt
    return out


AMP_FONT = [(11, True)]
AMP_PATTERNS = ["9A", "99A", "999A"]


def amp_row(g: np.ndarray, row, y_lo: int, y_hi: int):
    """y-range of the amps line: the lowest text band seen beside (not on) the feeder pipes."""
    m = core.ink_mask(g[y_lo:y_hi])
    prof = np.zeros(y_hi - y_lo)
    for c in row:
        cx = (c["x0"] + c["x1"]) // 2
        prof += m[:, cx + 6:cx + 13].sum(1)
    on = prof >= max(3, 0.25 * len(row))
    runs, y = [], 0
    while y < len(on):
        if on[y]:
            y2 = y
            while y2 + 1 < len(on) and on[y2 + 1]:
                y2 += 1
            runs.append((y_lo + y, y_lo + y2))
            y = y2 + 1
        else:
            y += 1
    runs = [r for r in runs if 5 <= r[1] - r[0] + 1 <= 14]
    if not runs:
        raise core.Abstain("amp-row")
    return runs[-1]


def read_amps(g: np.ndarray, row, band):
    p = core.pitch(11)
    out = {}
    for c in row:
        cx = (c["x0"] + c["x1"]) // 2
        box = (cx - 2 * p - 3, band[0] - 2, cx + 2 * p + 3, band[1] + 3)
        txt, sc, _ = core.ocr_box(g, box, AMP_FONT, AMP_PATTERNS, search=2)
        if txt is None or sc < 0.6 or not txt.endswith("A") or not txt[:-1].isdigit():
            raise core.Abstain(f"amp-unread {txt}")
        v = int(txt[:-1])
        if (v == 0) != (c["state"] == "OPEN") or (v and v < 20):
            raise core.Abstain(f"amp-state {c.get('tag')} {v}")
        out[c["tag"]] = v
    return out


def _unique_max(d: dict):
    if not d:
        raise core.Abstain("empty")
    best = max(d.values())
    hits = [t for t, v in d.items() if v == best]
    if len(hits) != 1:
        raise core.Abstain("tie")
    return hits[0]


def _pick(t: str, task: dict):
    ch = task.get("choices") or []
    return core.closest_tag(t, ch) or t


def solve_deep(sa: dict, sb: dict, aa: dict, ab: dict, task: dict):
    q = task["question"]
    common = [t for t in sa if t in sb]
    cb = {t: ab[t] - aa[t] for t in common if sa[t] == sb[t] == "CLOSED"}
    m = re.search(r"MORE THAN (\d+)A", q)
    x = int(m.group(1)) if m else None
    if "of extra load" in q and x is not None:
        return sum(v > x for v in cb.values())
    if "carry LESS load" in q:
        return sum(v < 0 for v in cb.values())
    if "largest change in load" in q:
        return _pick(_unique_max({t: abs(v) for t, v in cb.items()}), task)
    if "largest load INCREASE" in q:
        return _pick(_unique_max({t: v for t, v in cb.items() if v > 0}), task)
    if "SAME state in both shifts" in q:
        same = []
        for cnd in task.get("choices") or []:
            ta, tb = core.closest_tag(cnd, sa), core.closest_tag(cnd, sb)
            if ta is None or tb is None:
                raise core.Abstain("cand-missing")
            if sa[ta] == sb[tb]:
                same.append(cnd)
        if len(same) != 1:
            raise core.Abstain(f"same-{len(same)}")
        return same[0]
    if q.startswith("Counting only breaker tags that are shown in BOTH"):
        return sum(sa[t] != sb[t] for t in common)
    m2 = re.search(r"shown in SHIFT ([AB]) but does not appear", q)
    if m2:
        src, other = (sa, sb) if m2.group(1) == "A" else (sb, sa)
        extra = [t for t in src if t not in other]
        if len(extra) != 1:
            raise core.Abstain(f"extra-{len(extra)}")
        return _pick(extra[0], task)
    if "changed load by MORE THAN" in q and x is not None:
        return sum(abs(v) > x for v in cb.values())
    if "OPEN in SHIFT A and CLOSED in SHIFT B" in q:
        return sum(ab[t] for t in common if sa[t] == "OPEN" and sb[t] == "CLOSED")
    if "build one total in three steps" in q and x is not None:
        return (sum(ab[t] for t in common if sa[t] == "OPEN" and sb[t] == "CLOSED")
                - sum(aa[t] for t in common if sa[t] == "CLOSED" and sb[t] == "OPEN")
                + sum(v for v in cb.values() if abs(v) > x))
    if "went OPEN to CLOSED, then subtract" in q:
        return (sum(ab[t] for t in common if sa[t] == "OPEN" and sb[t] == "CLOSED")
                - sum(aa[t] for t in common if sa[t] == "CLOSED" and sb[t] == "OPEN"))
    if "Add up their changes" in q and x is not None:
        return sum(v for v in cb.values() if abs(v) > x)
    if q.startswith("Add up the amps shown under every breaker"):
        return sum(ab.values()) - sum(aa.values())
    raise core.Abstain("template-deep")


def solve(sa: dict, sb: dict, task: dict):
    q = task["question"]
    if set(sa) != set(sb):
        raise core.Abstain("tag-sets-differ")
    ch = {t: (sa[t], sb[t]) for t in sa if sa[t] != sb[t]}
    if q.startswith("How many breakers"):
        return len(ch)
    if q.startswith("Which breaker changed state"):
        if len(ch) != 1:
            raise core.Abstain(f"changed-{len(ch)}")
        return next(iter(ch))
    if q.startswith("Which breaker was CLOSED"):
        hits = [t for t, (x, y) in ch.items() if x == "CLOSED" and y == "OPEN"]
        if len(hits) != 1:
            raise core.Abstain(f"opened-{len(hits)}")
        return hits[0]
    m = re.search(r"In SHIFT B, is breaker (\S+) OPEN or CLOSED", q)
    if m:
        t = core.closest_tag(m.group(1), sb)
        if t is None:
            raise core.Abstain("tag-not-in-b")
        return sb[t]
    raise core.Abstain("template")


def bar_reads(a: np.ndarray, row, ticks):
    """d13+: for each breaker, the red rating tick straight below it and the green fill top in that bar;
    True = fill top above the tick."""
    out = {}
    for c in row:
        cx = (c["x0"] + c["x1"]) / 2
        m = [t for t in ticks if abs((t["x0"] + t["x1"]) / 2 - cx) < 5 and 40 < t["cy"] - c["y1"] < 260]
        if len(m) != 1:
            raise core.Abstain("rating-tick-pair")
        cy = m[0]["cy"]
        top, _ = core.vbar_top(a, int(cx - 2), int(cx + 2), int(cy) - 30, int(cy) + 40)
        if abs(top - cy) < 4:
            raise core.Abstain("margin<2px")
        out[c["tag"]] = top < cy
    return out


def check(rgb: np.ndarray, task: dict):
    if "rating tick" in task["question"]:
        return check_bars(rgb, task)
    deep = (task.get("difficulty") or 0) >= 6
    a = rgb.astype(np.float64)
    g = core.lum(a)
    if core.theme_of(a) == "light":  # glyph bank is light-on-dark
        g = 255.0 - g
    ra, rb = breakers(a)
    if deep:
        if len(ra) not in (10, 12, 14, 16, 18, 20, 22):  # COPIED feeder counts per panel at d6/d7/d8, d11-d14
            raise core.Abstain(f"deep-count {len(ra)}")
        stag = (task.get("difficulty") or 0) >= 8
        sa, sb = read_tags(g, ra, stag), read_tags(g, rb, stag)
        ya, yb = ra[0]["y0"], rb[0]["y0"]
        band_a = amp_row(g, ra, ya + 60, yb - 55)  # stop above the SHIFT B caption bar
        band_b = amp_row(g, rb, yb + 60, min(g.shape[0], yb + (band_a[1] - ya) + 12))
        if abs((band_a[0] - ya) - (band_b[0] - yb)) > 3:
            raise core.Abstain("amp-rows-differ")
        aa, ab = read_amps(g, ra, band_a), read_amps(g, rb, band_b)
        return solve_deep(sa, sb, aa, ab, task), {"breakers": len(ra), "amps_a": aa, "amps_b": ab}
    sa, sb = read_tags(g, ra), read_tags(g, rb)
    return solve(sa, sb, task), {"breakers": len(ra), "changed": sum(sa[t] != sb.get(t) for t in sa)}


def check_bars(rgb: np.ndarray, task: dict):
    a = rgb.astype(np.float64)
    g = core.lum(a)
    if core.theme_of(a) == "light":
        g = 255.0 - g
    ra, rb = breakers(a)
    if len(ra) not in (20, 22):  # COPIED feeder counts per panel at d13/d14
        raise core.Abstain(f"bar-count {len(ra)}")
    read_tags(g, ra, True), read_tags(g, rb, True)
    ticks = core.tick_marks(rgb, 0)
    ua, ub = bar_reads(rgb, ra, ticks), bar_reads(rgb, rb, ticks)
    both = [t for t in ua if t in ub]
    if "exactly one" in task["question"]:
        ans = sum(ua[t] != ub[t] for t in both)
    else:
        ans = sum(not ua[t] and ub[t] for t in both)
    return ans, {"breakers": len(ra), "common": len(both)}
