"""Independent ground-truth checker (T5 audit).

Re-derives each task's answer from the PNG pixels plus the task JSON only.  It never imports
scenetruth.families, scenetruth.factory or any generator code; the only shared knowledge is the
published spec (palette RGB values, canvas layout constants, axis/dial ranges per difficulty),
copied here as literals.  Text questions and table cells are glyph-reading tasks: there is no
honest pixel method without OCR, so they return method "none" and rely on the model audit.

Usage: python scripts/audit_pixels.py <run_dir> <out.jsonl>
"""
from __future__ import annotations

import json
import math
import re
import sys
from collections import deque
from pathlib import Path

import numpy as np
from PIL import Image
from scipy import ndimage

PALETTE = {"red": (215, 38, 38), "green": (34, 160, 64), "blue": (38, 84, 222), "yellow": (238, 200, 24),
           "purple": (146, 56, 188), "orange": (246, 128, 16), "cyan": (30, 190, 210), "brown": (130, 80, 30)}
BG = (236, 236, 232)
TOL = 60.0  # noise is clipped at +-18 per channel, so a palette pixel stays within ~31


def load(path: Path) -> np.ndarray:
    return np.asarray(Image.open(path).convert("RGB")).astype(np.int32)


def cmask(a: np.ndarray, rgb, tol: float = TOL) -> np.ndarray:
    return np.sqrt(((a - np.array(rgb)) ** 2).sum(-1)) < tol


def dark(a: np.ndarray, thr: int = 110) -> np.ndarray:
    return a.max(-1) < thr


def comps(mask: np.ndarray, min_area: int):
    lab, n = ndimage.label(mask)
    out = []
    for i, sl in enumerate(ndimage.find_objects(lab), 1):
        m = lab[sl] == i
        area = int(m.sum())
        if area < min_area:
            continue
        ys, xs = np.nonzero(m)
        out.append({"area": area, "cx": float(xs.mean() + sl[1].start), "cy": float(ys.mean() + sl[0].start),
                    "w": sl[1].stop - sl[1].start, "h": sl[0].stop - sl[0].start, "m": m, "sl": sl})
    return out


# ---------------------------------------------------------------- shapes
def shape_of(c) -> str:
    m = c["m"]
    fill = c["area"] / float(c["w"] * c["h"])
    if fill > 0.93:
        return "square"
    if fill > 0.68:
        return "circle"
    widths = m.sum(1)
    k = int(np.argmax(widths))
    return "diamond" if 0.25 < k / max(1, len(widths) - 1) < 0.75 else "triangle"


def size_of(c) -> str:
    s = max(c["w"], c["h"])
    return "small" if s < 35 else ("medium" if s < 56 else "large")


def counting(a, t):
    counts = {k: len(comps(cmask(a, v), 120)) for k, v in PALETTE.items()}
    p = t["meta"]["params"]
    tot = sum(counts.values())
    if p["t"] == "count_colour":
        return counts[p["c"]], counts
    if p["t"] == "count_total":
        return tot, counts
    return tot - counts[p["c"]], counts


def objects(a, min_area=80):
    objs = []
    for k, v in PALETTE.items():
        for c in comps(cmask(a, v), min_area):
            objs.append({"colour": k, "shape": shape_of(c), "size": size_of(c), "cx": c["cx"], "cy": c["cy"]})
    return objs


def binding(a, t):
    p = t["meta"]["params"]
    ob = objects(a)
    if p["t"] == "colour_of":
        hit = [o["colour"] for o in ob if o["shape"] == p["shape"] and o["size"] == p["size"]]
    elif p["t"] == "shape_of":
        hit = [o["shape"] for o in ob if o["colour"] == p["color"] and o["size"] == p["size"]]
    elif p["t"] == "count_cs":
        return sum(o["colour"] == p["color"] and o["shape"] == p["shape"] for o in ob), None
    else:
        return sum(o["colour"] == p["color"] and o["size"] == p["size"] for o in ob), None
    return (hit[0] if len(hit) == 1 else f"AMBIG:{hit}"), None


def spatial(a, t):
    p = t["meta"]["params"]
    ob = {o["colour"]: o for o in objects(a)}
    A = ob.get(p["a"])
    if A is None:
        return "MISSING", None
    if p["t"] == "left_of":
        return ("yes" if A["cx"] < ob[p["b"]]["cx"] else "no"), None
    if p["t"] == "above":
        return ("yes" if A["cy"] < ob[p["b"]]["cy"] else "no"), None
    if p["t"] == "count_left":
        return sum(o["cx"] < A["cx"] for k, o in ob.items() if k != p["a"]), None
    d = {k: math.hypot(o["cx"] - A["cx"], o["cy"] - A["cy"]) for k, o in ob.items() if k != p["a"]}
    k = min(d, key=d.get)
    return p["desc"].get(k, k), None


# ---------------------------------------------------------------- chart
YMAX = {1: 10, 2: 20, 3: 50, 4: 100, 5: 100}
_GLYPH_CACHE: dict = {}


def render_label(s: str) -> np.ndarray:
    """Ink mask of a tick label drawn by matplotlib (DejaVu Sans 8pt, no antialiasing)."""
    if s in _GLYPH_CACHE:
        return _GLYPH_CACHE[s]
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    with plt.rc_context({"font.family": "DejaVu Sans", "text.antialiased": False}):
        fig = plt.figure(figsize=(3, 0.5), dpi=100)
        fig.text(0.05, 0.3, s, fontsize=8)
        fig.canvas.draw()
        im = np.asarray(fig.canvas.buffer_rgba())[..., :3].astype(np.int32)
        plt.close(fig)
    m = dark(im, 128)
    ys, xs = np.nonzero(m)
    g = m[ys.min():ys.max() + 1, xs.min():xs.max() + 1]
    _GLYPH_CACHE[s] = g
    return g


def match_label(a, x, y0, cands):
    """Pick which candidate string is printed under tick x (exact ink overlap, best IoU)."""
    reg = dark(a[int(y0) + 4:int(y0) + 26, max(0, int(x) - 45):int(x) + 45], 128)
    best, bs = None, -1.0
    for s in cands:
        g = render_label(s)
        gh, gw = g.shape
        if gh > reg.shape[0] or gw > reg.shape[1]:
            continue
        top = 0.0
        for dy in range(reg.shape[0] - gh + 1):
            for dx in range(reg.shape[1] - gw + 1):
                w = reg[dy:dy + gh, dx:dx + gw]
                inter = (w & g).sum()
                if inter:
                    top = max(top, inter / float((w | g).sum()))
        if top > bs:
            best, bs = s, top
    return best, round(bs, 3)


def chart_values(a, t):
    d = t["difficulty"]
    blk = dark(a, 90)
    H, W = blk.shape
    rows = blk.sum(1)
    cand = [y for y in range(H // 2, H) if rows[y] > W * 0.5]
    y0 = max(cand)  # bottom spine
    ytop = min(y for y in range(0, H // 2) if rows[y] > W * 0.5)  # top spine
    left = min(x for x in range(W) if blk[:, x].sum() > (y0 - ytop) * 0.8)
    right = max(x for x in range(W) if blk[:, x].sum() > (y0 - ytop) * 0.8)
    below = blk[y0 + 2, left + 2:right - 1]
    xs = []
    for x, v in enumerate(below, left + 2):
        if v and (not xs or x - xs[-1][-1] > 1):
            xs.append([x])
        elif v:
            xs[-1].append(x)
    ticks = [float(np.mean(g)) for g in xs]
    blue, orange = cmask(a, PALETTE["blue"]), cmask(a, PALETTE["orange"])
    line = orange[ytop:y0].sum() > 40
    top_val = YMAX[d] * (1.12 if line else 1.08)
    scale = top_val / float(y0 - ytop)
    vals = []
    for x in ticks:
        xi = int(round(x))
        if line:
            ys = np.nonzero(orange[ytop:y0 + 6, xi - 2:xi + 3].any(1))[0]
            vals.append(round((y0 - (ytop + (ys.min() + ys.max()) / 2.0)) * scale, 2) if len(ys) else None)
        else:
            ys = np.nonzero(blue[ytop:y0, xi - 1:xi + 2].all(1))[0]
            vals.append(round((y0 - (ytop + ys.min())) * scale, 2) if len(ys) else 0.0)
    return vals, ticks, y0, line


def chart(a, t):
    p = t["meta"]["params"]
    vals, ticks, y0, line = chart_values(a, t)
    info = {"values": vals}
    if p["t"] == "value":
        return vals[p["i"]], info
    if p["t"] == "count_above":
        return sum(v is not None and v > p["v"] for v in vals), info
    if p["t"] in ("tallest", "highest_year"):
        k = int(np.argmax([v if v is not None else -1 for v in vals]))
        lab, sc = match_label(a, ticks[k], y0, t["choices"])
        info.update(index=k, match=sc)
        return lab, info
    diffs = [vals[i + 1] - vals[i] for i in range(len(vals) - 1)]
    k = int(np.argmax(diffs))
    firsts = {c.split("-")[0]: c for c in t["choices"]}
    lab, sc = match_label(a, ticks[k], y0, list(firsts))
    info.update(index=k, match=sc)
    return firsts.get(lab), info


# ---------------------------------------------------------------- clock and gauge
GRANGE = {1: (100, 20, 10), 2: (100, 20, 5), 3: (200, 50, 10), 4: (60, 10, 2), 5: (240, 40, 8)}


def ray_runs(mask, cx, cy, angles, r0, r1):
    """Length of the unbroken ink run from r0 outward along each angle (clockwise from 12 o'clock)."""
    out = []
    H, W = mask.shape
    for th in angles:
        s, c = math.sin(math.radians(th)), -math.cos(math.radians(th))
        L = r0
        for r in np.arange(r0, r1, 0.5):
            x, y = int(round(cx + r * s)), int(round(cy + r * c))
            if not (0 <= x < W and 0 <= y < H) or not mask[y, x]:
                break
            L = r
        out.append(L)
    return np.array(out)


def circ_mean(deg):
    r = np.radians(deg)
    return math.degrees(math.atan2(np.sin(r).mean(), np.cos(r).mean())) % 360


def tip_angle(mask, cx, cy, rmin):
    ys, xs = np.nonzero(mask)
    r = np.hypot(xs - cx, ys - cy)
    sel = r > rmin
    if sel.sum() < 3:
        return None
    return circ_mean(np.degrees(np.arctan2(xs[sel] - cx, cy - ys[sel])))


def clock(a, t):
    d, cx, cy, R = t["difficulty"], 160, 160, 140
    if d <= 3:
        mh = tip_angle(cmask(a, PALETTE["red"]) & (np.hypot(*np.mgrid[:a.shape[0], :a.shape[1]][::-1] - np.array([cx, cy])[:, None, None]) < 0.5 * R), cx, cy, 0.25 * R)
        mm = tip_angle(cmask(a, PALETTE["blue"]) & (np.hypot(*np.mgrid[:a.shape[0], :a.shape[1]][::-1] - np.array([cx, cy])[:, None, None]) < 0.75 * R), cx, cy, 0.45 * R)
    else:
        blk = dark(a, 100)
        ang = np.arange(0, 360, 0.5)
        L = ray_runs(blk, cx, cy, ang, 12, 0.78 * R)
        mm = circ_mean(ang[L >= 0.62 * R]) if (L >= 0.62 * R).any() else None
        if mm is None:
            return "NOHAND", None
        dist = np.abs((ang - mm + 180) % 360 - 180)
        sel = (L >= 0.36 * R) & (dist > 5)
        mh = circ_mean(ang[sel]) if sel.any() else mm
    if mh is None or mm is None:
        return "NOHAND", None
    m = int(round(mm / 6.0)) % 60
    h = int(math.floor((mh - m * 0.5 + 15) / 30.0)) % 12
    h = 12 if h == 0 else h
    info = {"hour_deg": round(mh, 1), "min_deg": round(mm, 1)}
    tt = t["meta"]["params"]["t"]
    if tt == "time":
        return f"{h}:{m:02d}", info
    if tt == "to_next_hour":
        return 60 - m, info
    return h, info


def gauge(a, t):
    d, cx, cy, GR = t["difficulty"], 160, 215, 128
    vmax, major, minor = GRANGE[d]
    blk = dark(a, 100)
    ang = np.arange(-95, 95.01, 0.25)
    L = ray_runs(blk, cx, cy, ang, 10, 0.75 * GR)
    sel = L >= 0.5 * GR
    if not sel.any():
        return "NONEEDLE", None
    th = float(np.mean(ang[sel]))
    val = (th + 90) / 180.0 * vmax
    red = cmask(a, PALETTE["red"])
    ys, xs = np.nonzero(red)
    rr = np.hypot(xs - cx, ys - cy)
    k = (rr > 0.7 * GR) & (rr < 1.15 * GR)
    rdeg = np.degrees(np.arctan2(xs[k] - cx, cy - ys[k])) if k.any() else np.array([90.0])
    red_start = (float(np.percentile(rdeg, 1)) + 90) / 180.0 * vmax
    info = {"value": round(val, 2), "red_start": round(red_start, 2)}
    tt = t["meta"]["params"]["t"]
    if tt == "value":
        return round(val, 2), info
    if tt == "in_red":
        return ("yes" if val >= red_start else "no"), info
    return int(round(val / major) * major), info


# ---------------------------------------------------------------- spot the difference
def spotdiff(a, t):
    Lp, Rp = a[:, :300], a[:, 320:620]
    diff = np.abs(Lp - Rp).sum(-1) > 45
    diff = ndimage.binary_opening(diff, iterations=1)
    fgL = np.sqrt(((Lp - np.array(BG)) ** 2).sum(-1)) > 45
    fgR = np.sqrt(((Rp - np.array(BG)) ** 2).sum(-1)) > 45
    # one edit = one object footprint (union of both panels) that contains changed pixels; a shape
    # change (square -> circle) leaves several diff slivers inside a single footprint
    region = ndimage.binary_dilation(fgL | fgR, iterations=1) | diff
    lab, n = ndimage.label(region)
    edits = []
    for i in range(1, n + 1):
        m = lab == i
        if (m & diff).sum() < 25:
            continue
        al, ar = int((m & fgL).sum()), int((m & fgR).sum())
        ys, xs = np.nonzero(m & diff)
        kind = "added" if al < 0.02 * ar else ("removed" if ar < 0.02 * al else "changed")
        edits.append({"kind": kind, "cx": float(xs.mean()), "cy": float(ys.mean())})
    tt = t["meta"]["params"]["t"]
    info = {"edits": [(e["kind"], round(e["cx"]), round(e["cy"])) for e in edits]}
    if tt == "count":
        return len(edits), info
    if tt == "added":
        return ("yes" if any(e["kind"] == "added" for e in edits) else "no"), info
    if tt == "removed":
        return ("yes" if any(e["kind"] == "removed" for e in edits) else "no"), info
    if len(edits) != 1:
        return f"EDITS:{len(edits)}", info
    e = edits[0]
    return ("top" if e["cy"] < 150 else "bottom") + "-" + ("left" if e["cx"] < 150 else "right"), info


# ---------------------------------------------------------------- grid maze
CELL = {"white": (250, 250, 250), "black": (30, 30, 30), **{k: PALETTE[k] for k in ("green", "red", "blue", "yellow", "purple")}}


def read_board(a):
    H, W = a.shape[:2]
    best = None
    for n in range(4, 11):
        cell = 320 // n
        x0 = (W - n * cell) // 2
        g, err = [], 0.0
        for r in range(n):
            row = []
            for c in range(n):
                y, x = x0 + r * cell, x0 + c * cell
                patch = a[y + cell // 4:y + 3 * cell // 4, x + cell // 4:x + 3 * cell // 4].reshape(-1, 3)
                mu = patch.mean(0)
                err += float(np.abs(patch - mu).mean())
                row.append(min(CELL, key=lambda k: np.sum((mu - CELL[k]) ** 2)))
            g.append(row)
        err /= n * n
        if best is None or err < best[0]:
            best = (err, g)
    return best[1]


def grid_maze(a, t):
    g = read_board(a)
    n = len(g)
    p = t["meta"]["params"]
    find = lambda col: next((r, c) for r in range(n) for c in range(n) if g[r][c] == col)
    if p["t"] == "black_in_row":
        r = int(re.search(r"row (\d+)", t["question"]).group(1)) - 1
        return sum(v == "black" for v in g[r]), {"n": n}
    if p["t"] == "follow":
        r, c = find("green")
        for mv, k in p["moves"]:
            dr, dc = {"up": (-1, 0), "down": (1, 0), "left": (0, -1), "right": (0, 1)}[mv]
            r, c = r + dr * k, c + dc * k
        if not (0 <= r < n and 0 <= c < n):
            return "OFFBOARD", {"n": n}
        return g[r][c], {"n": n}
    s, goal = find("green"), find("red")
    dist = {s: 0}
    q = deque([s])
    while q:
        r, c = q.popleft()
        for dr, dc in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            nr, nc = r + dr, c + dc
            if 0 <= nr < n and 0 <= nc < n and g[nr][nc] != "black" and (nr, nc) not in dist:
                dist[(nr, nc)] = dist[(r, c)] + 1
                q.append((nr, nc))
    return dist.get(goal, "UNREACHABLE"), {"n": n}


# ---------------------------------------------------------------- dispatch and compare
CLOCK_T, TABLE_T = {"time", "to_next_hour", "hour"}, {"cell", "argmax", "colsum"}


def check(a, t):
    fam, tt = t["family"], t["meta"]["params"]["t"]
    if fam == "text" or (fam == "grid" and tt in TABLE_T):
        return None, "none", None
    fn = {"counting": counting, "binding": binding, "spatial": spatial, "chart": chart,
          "spotdiff": spotdiff}.get(fam)
    if fam == "gauge":
        fn = clock if tt in CLOCK_T else gauge
    if fam == "grid":
        fn = grid_maze
    ans, info = fn(a, t)
    return ans, "pixel", info


def agrees(ours, mine, t) -> bool:
    if mine is None:
        return True
    tol = t["meta"].get("tolerance") or 0
    if t["answer_type"] == "int":
        if isinstance(mine, (np.integer, np.floating)):
            mine = mine.item()
        if not isinstance(mine, (int, float)) or isinstance(mine, bool):
            return False
        return abs(float(mine) - float(ours)) <= tol + (0.6 if isinstance(mine, float) else 0)
    if t["meta"].get("norm") == "time" or t["meta"].get("params", {}).get("t") == "time":
        try:
            h1, m1 = map(int, str(ours).split(":"))
            h2, m2 = map(int, str(mine).split(":"))
        except ValueError:
            return False
        dm = abs((h1 % 12) * 60 + m1 - (h2 % 12) * 60 - m2)
        return min(dm, 720 - dm) <= tol
    return str(ours).strip().lower() == str(mine).strip().lower()


def main(run_dir: str, out: str) -> None:
    run = Path(run_dir)
    rows = []
    for line in open(run / "tasks.jsonl"):
        t = json.loads(line)
        try:
            mine, method, info = check(load(run / t["image_path"]), t)
        except Exception as e:  # a checker crash is itself a disagreement to adjudicate
            mine, method, info = f"ERROR:{type(e).__name__}:{e}", "pixel", None
        rows.append({"task_id": t["task_id"], "family": t["family"], "template": t["meta"]["params"]["t"],
                     "difficulty": t["difficulty"], "ours": t["answer"], "checker": mine, "method": method,
                     "agree": agrees(t["answer"], mine, t) if method == "pixel" else None, "info": info})
    with open(out, "w") as f:
        for r in rows:
            f.write(json.dumps(r, default=str) + "\n")
    px = [r for r in rows if r["method"] == "pixel"]
    bad = [r for r in px if not r["agree"]]
    print(f"pixel-checked {len(px)}/{len(rows)}, disagreements {len(bad)}")
    from collections import Counter
    print(" by family:", dict(Counter(r["family"] for r in bad)))


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
