"""Independent annunciator checker: finds every tile by its fill colour (red ALARM, amber WARN, unlit
NORMAL), groups tiles into panels and numbered rows, locates asked tags by glyph matching, and answers
from that reading alone.  d>=6 screens (three panels with pop-ups) abstain.  No scenetruth imports."""
from __future__ import annotations

import re

import numpy as np

from . import core

NORMAL = {"dark": (58, 64, 72), "light": (206, 210, 215)}  # COPIED unlit tile fill per theme
TAG_FONT = [(12, True)]


def tiles(a: np.ndarray):
    theme = core.theme_of(a)
    pal = {"ALARM": (core.ALARM, 40), "WARN": (core.WARN, 40), "NORMAL": (NORMAL[theme], 22)}
    found = []
    for state, (rgb, tol) in pal.items():
        for c in core.components(core.cdist(a, rgb) < tol, min_px=400):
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
    # panels: split the tile columns on wide horizontal gaps; rows: cluster on centre y
    xs = sorted({round(t["x0"]) for t in found})
    cols = []
    for x in xs:
        if cols and x - cols[-1][-1] <= 4:
            cols[-1].append(x)
        else:
            cols.append([x])
    col_x = [c[0] for c in cols]
    tw = min(t["x1"] - t["x0"] for t in found)
    panels, cur = [], [col_x[0]]
    for x in col_x[1:]:
        if x - cur[-1] > tw + 20:
            panels.append(cur)
            cur = [x]
        else:
            cur.append(x)
    panels.append(cur)
    ncol = {len(p) for p in panels}
    if len(ncol) != 1:
        raise core.Abstain(f"uneven-panels {[len(p) for p in panels]}")
    # the grid is the union of tile columns and rows seen anywhere; each cell's state is then read from a
    # patch of its fill (a tile missed by the colour mask, e.g. under noise, is still read here)
    cluster = lambda vals, gap: [c for c in _clusters(sorted(vals), gap)]
    out = []
    for p in panels:
        mine = [t for t in found if p[0] - 4 <= t["x0"] <= p[-1] + 4]
        cxs = [(int(np.median([t["x0"] for t in mine if c[0] - 4 <= t["x0"] <= c[-1] + 4])),
                int(np.median([t["x1"] for t in mine if c[0] - 4 <= t["x0"] <= c[-1] + 4]))) for c in cluster([t["x0"] for t in mine], 4)]
        rys = [(int(np.median([t["y0"] for t in mine if r[0] - 4 <= t["y0"] <= r[-1] + 4])),
                int(np.median([t["y1"] for t in mine if r[0] - 4 <= t["y0"] <= r[-1] + 4]))) for r in cluster([t["y0"] for t in mine], 4)]
        if len(cxs) != len(p):
            raise core.Abstain("column-mismatch")
        if any(abs(d - (W + 6)) > 4 and abs(d - (H + 6)) > 4 for d in np.diff([x for x, _ in cxs])) or \
                any(abs(d - (H + 6)) > 4 for d in np.diff([y for y, _ in rys])):
            raise core.Abstain("gap-in-grid")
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
    if len({len(grid) for grid in out}) > 1:
        raise core.Abstain("uneven-rows")
    for grid in out:  # nothing tile-coloured one row pitch below the last row
        t, pitch = grid[-1][0], grid[1][0]["y0"] - grid[0][0]["y0"] if len(grid) > 1 else 0
        if pitch and t["y0"] + pitch + 10 < a.shape[0]:
            patch = a[t["y0"] + pitch + 4:t["y0"] + pitch + 10, t["x0"] + 4:t["x1"] - 4].reshape(-1, 3)
            m = patch.mean(0) if len(patch) else None
            if m is not None and (min(float(core.cdist(m, c)) for c in (core.ALARM, core.WARN)) < 40
                                  or float(core.cdist(m, NORMAL[theme])) < 8):
                raise core.Abstain("row-below-grid")
    if out[-1][0][-1]["x1"] < a.shape[1] - 30:
        raise core.Abstain("right-column-missing")
    g = core.lum(a)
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
    for i, row in enumerate(grid, 1):
        t = row[0]
        txt, _, _ = core.ocr_box(g, (t["x0"] - 24, t["y0"], t["x0"] - 2, t["y1"]), [(11, True)], ["9", "99"])
        if txt != str(i):
            raise core.Abstain(f"row-label {txt}!={i}")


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
    if ("both panels" in q) != (len(panels) == 2):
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
