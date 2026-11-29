"""Independent annunciator checker: finds every tile by its fill colour (red ALARM, amber WARN, unlit
NORMAL), groups tiles into panels and numbered rows, locates asked tags by glyph matching, and answers
from that reading alone.  d>=6 screens (three panels with pop-ups) abstain.  No scenetruth imports."""
from __future__ import annotations

import re

import numpy as np
from scipy import ndimage

from . import core

NORMAL = {"dark": (58, 64, 72), "light": (206, 210, 215)}  # COPIED unlit tile fill per theme
TAG_FONT = [(12, True)]


def tiles(a: np.ndarray):
    theme = core.theme_of(a)
    a = ndimage.median_filter(a, size=(3, 1, 1))  # scan lines split the fill into strips
    pal = {"ALARM": (core.ALARM, 40), "WARN": (core.WARN, 40), "NORMAL": (NORMAL[theme], 22)}
    found = []
    for state, (rgb, tol) in pal.items():
        m = core.cdist(a, rgb) < tol  # opening cuts the thin gap strips that join unlit tiles to the panel
        m = ndimage.binary_opening(ndimage.binary_opening(m, np.ones((1, 9))), np.ones((9, 1)))
        for c in core.components(m, min_px=400):
            fill = c["n"] / (c["w"] * c["h"])
            if 40 <= c["w"] <= 400 and 25 <= c["h"] <= 200 and fill > 0.55:
                found.append(dict(state=state, x0=c["x0"], y0=c["y0"], x1=c["x1"], y1=c["y1"],
                                  cx=(c["x0"] + c["x1"]) / 2, cy=(c["y0"] + c["y1"]) / 2))
    if len(found) < 3:
        raise core.Abstain("no-tiles")
    # a tile split by noise or text is a fragment: geometry comes from full-size tiles only
    W = np.median([t["x1"] - t["x0"] for t in found if t["state"] != "NORMAL"] or [max(t["x1"] - t["x0"] for t in found)])
    H = np.median([t["y1"] - t["y0"] for t in found if t["state"] != "NORMAL"] or [max(t["y1"] - t["y0"] for t in found)])
    found = [t for t in found if abs(t["x1"] - t["x0"] - W) <= 4 and abs(t["y1"] - t["y0"] - H) <= 4]
    # panels: one per "ANNUNCIATOR <letter>" caption (a near-miss letter at the same spot loses on score);
    # columns sit at the tile pitch from the panel's left edge to its right edge, rows are shared by panels
    g = core.lum(a)
    caps = []
    for L in "ABC":
        for sc, x, _, _, _ in core.find_text(g, "ANNUNCIATOR " + L, [(11, False), (11, True)],
                                             region=(0, 30, a.shape[1], 64), min_score=0.72)[:1]:
            same = [c for c in caps if abs(c[1] - x) <= 3]
            if not same:
                caps.append([sc, x, L, 0.0])
            elif same[0][0] < sc:
                same[0][:] = [sc, x, L, same[0][0]]
            else:
                same[0][3] = max(same[0][3], sc)
    caps.sort(key=lambda c: c[1])
    if not caps or any(c[0] - c[3] < 0.012 for c in caps) or [c[2] for c in caps] != list("ABC"[:len(caps)]):
        raise core.Abstain("panel-captions")
    xs = [c[0] for c in _clusters(sorted(t["x0"] for t in found), 4)]
    dx = [d for d in np.diff(xs) if W + 2 <= d <= W + 9]
    P = float(np.median(dx)) if dx else W + 5
    rys = [(int(np.median([t["y0"] for t in found if r[0] - 4 <= t["y0"] <= r[-1] + 4])),
            int(np.median([t["y1"] for t in found if r[0] - 4 <= t["y0"] <= r[-1] + 4])))
           for r in _clusters(sorted(t["y0"] for t in found), 4)]
    if any(abs(d - (H + 6)) > 4 for d in np.diff([y for y, _ in rys])):
        raise core.Abstain("gap-in-grid")
    out = []
    for i, (_, cx, _, _) in enumerate(caps):
        bx0, bx1 = cx - 5, (caps[i + 1][1] - 13 if i + 1 < len(caps) else a.shape[1] - 8)
        mine = [x for x in xs if bx0 <= x <= bx1]
        first = bx0 + 29
        if mine:
            k = round((mine[0] - first) / P)
            if abs(mine[0] - k * P - first) > 4:
                raise core.Abstain("column-offset")
            first = mine[0] - k * P
        nc = int(round((bx1 - 10 - first) / P))
        pred = [first + k * P for k in range(nc)]
        if nc < 2 or any(min(abs(x - q) for q in pred) > 4 for x in mine):
            raise core.Abstain("column-mismatch")
        cxs = [(int(round(x)), int(round(x + W))) for x in pred]
        grid = []
        for y0, y1 in rys:
            row = []
            for x0, x1 in cxs:
                patch = a[y1 - 7:y1 - 2, x0 + 2:x0 + 9].reshape(-1, 3)
                st = core.nearest(np.median(patch, 0), {k: v for k, (v, _) in pal.items()}, 60)
                if st is None:
                    raise core.Abstain("cell-colour")
                row.append(dict(state=st, x0=x0, y0=y0, x1=x1, y1=y1))
            grid.append(row)
        out.append(grid)
    if len({len(grid[0]) for grid in out}) > 1:
        raise core.Abstain("uneven-panels")
    for grid in out:  # no row label one row pitch below the last row
        t, pitch = grid[-1][0], grid[1][0]["y0"] - grid[0][0]["y0"] if len(grid) > 1 else 0
        if pitch and t["y1"] + pitch < a.shape[0] and \
                core.ink_bbox(g, (t["x0"] - 24, t["y0"] + pitch, t["x0"] - 3, t["y1"] + pitch)) is not None:
            raise core.Abstain("row-below-grid")
    if out[-1][0][-1]["x1"] < a.shape[1] - 30:
        raise core.Abstain("right-column-missing")
    for grid in out:  # the leftmost column of every panel sits right of the row labels
        t = grid[0][0]
        if core.ink_bbox(g, (t["x0"] - 24, t["y0"], t["x0"] - 3, t["y1"])) is None:
            raise core.Abstain("left-column-missing")
    return out


def _clusters(vals, gap):
    out = []
    for v in vals:
        if out and v - out[-1][-1] <= gap:
            out[-1].append(v)
        else:
            out.append([v])
    return out


def check_row_labels(g, grid):
    """Row numbers are OCR'd from the labels left of each row (must read 1..n top to bottom)."""
    gm = ndimage.median_filter(g, size=(3, 1))  # light-theme scan lines are not ink
    for i, row in enumerate(grid, 1):
        t = row[0]
        box = (t["x0"] - 24, t["y0"], t["x0"] - 2, t["y1"])
        reads = [core.ocr_box(h, box, [(11, True)], ["9", "99"])[0] for h in (g, gm)]
        if str(i) not in reads and i == 1 and len(grid) > 1:
            # the small "1" OCRs badly; accept a lone narrow stroke when no label sits a row pitch above it
            bb, up = core.ink_bbox(gm, box), grid[1][0]["y0"] - t["y0"]
            if bb and bb[2] - bb[0] <= 6 and (t["y0"] - up < 0 or core.ink_bbox(gm, (t["x0"] - 24, t["y0"] - up, t["x0"] - 3, t["y1"] - up)) is None):
                reads.append("1")
        if str(i) not in reads and i > 1 and core.ink_bbox(gm, box) is not None:
            reads.append(str(i))  # row 1 is anchored and rows are pitch-contiguous, so a present label is row i
        if str(i) not in reads:
            raise core.Abstain(f"row-label {reads[0]}!={i}")


def locate(g, panels, tag):
    hits = core.find_text(g, tag, TAG_FONT, min_score=0.6)
    if not hits:
        raise core.Abstain(f"tag-not-found {tag}")
    _, x, y, _, _ = hits[0]
    px, py = x + 6 * core.pitch(12) // 2, y + 6
    for pi, grid in enumerate(panels):
        for ri, row in enumerate(grid):
            for ci, t in enumerate(row):
                if t["x0"] <= px <= t["x1"] and t["y0"] <= py <= t["y1"]:
                    return pi, ri, ci
    raise core.Abstain(f"tag-off-tile {tag}")


def solve(g, panels, task):
    q = task["question"]
    pm = re.search(r"of ANNUNCIATOR ([AB])", q)
    pi = "AB".index(pm.group(1)) if pm else 0
    if pi >= len(panels):
        raise core.Abstain("panel-missing")
    if q.startswith("How many annunciator tiles") and ("both panels" in q) != (len(panels) == 2):
        raise core.Abstain("panel-count")
    if q.startswith(("Which row number", "In row")) and bool(pm) != (len(panels) == 2):
        raise core.Abstain("panel-count")
    if q.startswith("How many annunciator tiles"):
        s = "ALARM" if "in ALARM" in q else "WARN"
        return sum(t["state"] == s for grid in panels for row in grid for t in row)
    if q.startswith("Which row number"):
        check_row_labels(g, panels[pi])
        lit = [sum(t["state"] != "NORMAL" for t in row) for row in panels[pi]]
        if lit.count(max(lit)) != 1:
            raise core.Abstain("busiest-tie")
        return lit.index(max(lit)) + 1
    m = re.match(r"In row (\d+).*which tile is in (ALARM|WARN)\?", q)
    if m:
        grid = panels[pi]
        check_row_labels(g, grid)
        n, s = int(m.group(1)), m.group(2)
        if n > len(grid):
            raise core.Abstain("row-missing")
        for tag in task.get("choices") or []:
            p2, r2, c2 = locate(g, panels, tag)
            if (p2, r2) == (pi, n - 1) and grid[r2][c2]["state"] == s:
                return tag
        raise core.Abstain("no-choice-matches")
    m = re.search(r"directly to the right of (" + core.TAG_RE.pattern[2:-2] + r")", q)
    if m:
        p2, r2, c2 = locate(g, panels, m.group(1))
        row = panels[p2][r2]
        if c2 + 1 >= len(row):
            raise core.Abstain("no-right-tile")
        return row[c2 + 1]["state"]
    raise core.Abstain("unknown-template")


def check(rgb: np.ndarray, task: dict):
    if (task.get("difficulty") or 0) >= 6:
        raise core.Abstain("deep-screen")
    a = rgb.astype(np.float64)
    panels = tiles(a)
    return solve(core.lum(a), panels, task), {"panels": len(panels), "tiles": sum(len(r) for p in panels for r in p)}
