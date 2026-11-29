"""Independent shift-handover checker: finds every breaker box by its fill colour (red = CLOSED,
green = OPEN), splits them into the SHIFT A (upper) and SHIFT B (lower) panels, OCRs the tag under each
box, matches the panels by tag and answers from that reading alone.  d>=6 screens (amp readings,
pop-ups) abstain.  No scenetruth imports."""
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


def breakers(a: np.ndarray):
    found = []
    for state, rgb in (("CLOSED", core.ALARM), ("OPEN", core.OK)):
        for c in core.components(_close(core.cdist(a, rgb) < 40), min_px=150):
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


def read_tags(g: np.ndarray, row):
    p = core.pitch(12)
    out = {}
    for c in row:
        cx = (c["x0"] + c["x1"]) // 2
        box = (cx - 4 * p, c["y1"] + 9, cx + 4 * p, c["y1"] + 10 + core.line_h(12))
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
    return out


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


def check(rgb: np.ndarray, task: dict):
    if (task.get("difficulty") or 0) >= 6:
        raise core.Abstain("deep-screen")
    a = rgb.astype(np.float64)
    g = core.lum(a)
    if core.theme_of(a) == "light":  # glyph bank is light-on-dark
        g = 255.0 - g
    ra, rb = breakers(a)
    sa, sb = read_tags(g, ra), read_tags(g, rb)
    return solve(sa, sb, task), {"breakers": len(ra), "changed": sum(sa[t] != sb.get(t) for t in sa)}
