"""Grid navigation and table reading.

maze:  an n x n board of white / black (wall) cells, a green start, a red goal and coloured landmarks.
       Re-derivation classifies every cell centre from pixels, then BFS / move-following runs on that grid.
table: a labelled table of integers. Re-derivation crops each cell's ink and matches it against bitmap
       renderings of every possible value / label (unique near-exact match required).
"""
from __future__ import annotations

from collections import deque

import numpy as np
from PIL import ImageDraw

from ..core import PALETTE, QA, Instance, Reject, add_noise, blank, options, pick, words
from ._glyphs import draw_text, ink, match

# ---- maze ---------------------------------------------------------------------------------
MW = MH = 360
NCELL = {1: 5, 2: 6, 3: 7, 4: 8, 5: 9}
WALL = {1: 0.15, 2: 0.2, 3: 0.22, 4: 0.25, 5: 0.28}
NOISE = {1: 0, 2: 0, 3: 3, 4: 5, 5: 7}
CELL_RGB = {"white": (250, 250, 250), "black": (30, 30, 30), "green": PALETTE["green"], "red": PALETTE["red"],
            "blue": PALETTE["blue"], "yellow": PALETTE["yellow"], "purple": PALETTE["purple"]}
LANDMARKS = ["blue", "yellow", "purple"]
DIRS = {"up": (-1, 0), "down": (1, 0), "left": (0, -1), "right": (0, 1)}

# ---- table --------------------------------------------------------------------------------
ROWS = {1: 3, 2: 4, 3: 5, 4: 5, 5: 6}
COLS = {1: 2, 2: 3, 3: 3, 4: 4, 5: 4}
VMAX = {1: 20, 2: 50, 3: 99, 4: 99, 5: 999}
TSIZE = {1: 16, 2: 16, 3: 16, 4: 14, 5: 14}  # 13 px: "3" vs "8" differ by 5 pixels, too close to verify
HEADERS = ["North", "South", "East", "West", "Spring", "Summer", "Autumn", "Winter", "Alpha", "Beta", "Gamma",
           "Delta"]
LABEL_W, COL_W, ROW_H, X0, Y0 = 120, 76, 30, 14, 14


def generate(rng: np.random.Generator, d: int) -> Instance:
    return _maze(rng, d) if rng.random() < 0.5 else _table(rng, d)


def _bfs(g: list[list[str]], s, t):
    n = len(g)
    dist = {s: 0}
    q = deque([s])
    while q:
        r, c = q.popleft()
        if (r, c) == t:
            return dist[t]
        for dr, dc in DIRS.values():
            nr, nc = r + dr, c + dc
            if 0 <= nr < n and 0 <= nc < n and g[nr][nc] != "black" and (nr, nc) not in dist:
                dist[(nr, nc)] = dist[(r, c)] + 1
                q.append((nr, nc))
    return None


def _find(g, colour):
    hits = [(r, c) for r, row in enumerate(g) for c, v in enumerate(row) if v == colour]
    return hits[0] if len(hits) == 1 else None


def _maze(rng, d):
    n = NCELL[d]
    cell = (MW - 40) // n
    x0 = (MW - n * cell) // 2
    g = [["black" if rng.random() < WALL[d] else "white" for _ in range(n)] for _ in range(n)]
    free = [(r, c) for r in range(n) for c in range(n)]
    spots = [free[int(i)] for i in rng.choice(len(free), size=2 + len(LANDMARKS), replace=False)]
    for (r, c), colour in zip(spots, ["green", "red"] + LANDMARKS):
        g[r][c] = colour
    img = blank(MW, MH)
    dr = ImageDraw.Draw(img)
    for r in range(n):
        for c in range(n):
            x, y = x0 + c * cell, x0 + r * cell
            dr.rectangle([x, y, x + cell, y + cell], fill=CELL_RGB[g[r][c]], outline=(140, 140, 140))
    img = add_noise(img, rng, NOISE[d])
    scene = {"family": "grid", "kind": "maze", "difficulty": d, "size": [MW, MH], "cells": g,
             "render": {"n": n, "cell": cell, "x0": x0}}
    qas = []
    p = {"t": "path_len"}
    if answer(g, p) is not None:
        qas.append(QA("path_len", "Moving one cell at a time up, down, left or right, and never entering a black "
                      "cell, what is the fewest number of moves from the green cell to the red cell?", "int",
                      answer(g, p), params=p))
    pos, moves = _find(g, "green"), []
    for _ in range(int(rng.integers(2, 2 + min(d, 3)))):
        dname = pick(rng, [k for k, (a, b) in DIRS.items() if 0 <= pos[0] + a < n and 0 <= pos[1] + b < n])
        a, b = DIRS[dname]
        room = max(k for k in range(1, n) if 0 <= pos[0] + a * k < n and 0 <= pos[1] + b * k < n)
        steps = int(rng.integers(1, room + 1))
        pos = (pos[0] + a * steps, pos[1] + b * steps)
        moves.append([dname, steps])
    p = {"t": "follow", "moves": moves}
    text = ", then ".join(f"{s} {'cell' if s == 1 else 'cells'} {m}" for m, s in moves)
    ans = answer(g, p)
    qas.append(QA("follow", f"Start on the green cell and move {text} (black cells do not block you). "
                  "What colour is the cell you end on?", "choice", ans, options(rng, ans, list(CELL_RGB)), params=p))
    row = int(rng.integers(n))
    p = {"t": "black_in_row", "row": row}
    qas.append(QA("black_in_row", f"How many black cells are in row {row + 1} of the board (row 1 is the top row)?",
                  "int", answer(g, p), params=p))
    return Instance(img, scene, qas)


def _table(rng, d):
    nr, nc = ROWS[d], COLS[d]
    labels = pick(rng, words(), nr)
    heads = pick(rng, HEADERS, nc)
    vals = [[int(rng.integers(0, VMAX[d] + 1)) for _ in range(nc)] for _ in range(nr)]
    w, h = X0 * 2 + LABEL_W + nc * COL_W, Y0 * 2 + (nr + 1) * ROW_H
    img = blank(w, h, (252, 252, 250))
    dr = ImageDraw.Draw(img)
    size = TSIZE[d]
    for r in range(nr + 1):
        for c in range(nc + 1):
            x = X0 + (0 if c == 0 else LABEL_W + (c - 1) * COL_W)
            y = Y0 + r * ROW_H
            cw = LABEL_W if c == 0 else COL_W
            dr.rectangle([x, y, x + cw, y + ROW_H], outline=(150, 150, 150),
                         fill=(225, 230, 240) if r == 0 or c == 0 else None)
            txt = "" if r == c == 0 else heads[c - 1] if r == 0 else labels[r - 1] if c == 0 else str(vals[r - 1][c - 1])
            if txt:
                draw_text(dr, (x + 8, y + (ROW_H - size) // 2), txt, size)
    img = add_noise(img, rng, NOISE[d])
    scene = {"family": "grid", "kind": "table", "difficulty": d, "size": [w, h], "rows": labels, "cols": heads,
             "values": vals, "render": {"font_size": size, "vmax": VMAX[d]}}
    f = {"rows": labels, "cols": heads, "v": vals}
    qas = []
    r, c = int(rng.integers(nr)), int(rng.integers(nc))
    p = {"t": "cell", "row": labels[r], "col": heads[c]}
    qas.append(QA("cell", f"In the table, what is the value in row '{labels[r]}', column '{heads[c]}'?", "int",
                  answer(f, p), params=p))
    c = int(rng.integers(nc))
    p = {"t": "argmax", "col": heads[c]}
    if answer(f, p) is not None:
        qas.append(QA("argmax", f"Which row of the table has the largest value in column '{heads[c]}'?", "str",
                      answer(f, p), params=p))
    p = {"t": "colsum", "col": heads[int(rng.integers(nc))]}
    qas.append(QA("colsum", f"What is the sum of all values in column '{p['col']}'?", "int", answer(f, p), params=p))
    return Instance(img, scene, qas)


def measure(arr: np.ndarray, scene: dict, mask):
    rd = scene["render"]
    if scene["kind"] == "maze":
        n, cell, x0 = rd["n"], rd["cell"], rd["x0"]
        names, rgb = list(CELL_RGB), np.array(list(CELL_RGB.values()), float)
        g = []
        for r in range(n):
            row = []
            for c in range(n):
                y, x = x0 + r * cell, x0 + c * cell
                q = cell // 4
                m = arr[y + q:y + cell - q, x + q:x + cell - q, :3].reshape(-1, 3).astype(float).mean(0)
                dist = ((rgb - m) ** 2).sum(1)
                if np.sort(dist)[0] > 30 ** 2:
                    return None
                row.append(names[int(dist.argmin())])
            g.append(row)
        return g
    size, nr, nc = rd["font_size"], len(scene["rows"]), len(scene["cols"])
    values = [str(v) for v in range(rd["vmax"] + 1)]

    def read(r, c, cands):
        x = X0 + (0 if c == 0 else LABEL_W + (c - 1) * COL_W)
        y = Y0 + r * ROW_H
        return match(ink(arr, (x + 3, y + 3, x + (LABEL_W if c == 0 else COL_W) - 2, y + ROW_H - 2)), cands, size)

    heads = [read(0, c, HEADERS) for c in range(1, nc + 1)]
    labels = [read(r, 0, words()) for r in range(1, nr + 1)]
    vals = [[read(r, c, values) for c in range(1, nc + 1)] for r in range(1, nr + 1)]
    if None in heads or None in labels or any(v is None for row in vals for v in row):
        return None
    return {"rows": labels, "cols": heads, "v": [[int(v) for v in row] for row in vals]}


def answer(f, p: dict):
    t = p["t"]
    if t == "path_len":
        s, e = _find(f, "green"), _find(f, "red")
        return None if s is None or e is None else _bfs(f, s, e)
    if t == "follow":
        pos = _find(f, "green")
        if pos is None:
            return None
        for m, s in p["moves"]:
            pos = (pos[0] + DIRS[m][0] * s, pos[1] + DIRS[m][1] * s)
        return f[pos[0]][pos[1]]
    if t == "black_in_row":
        return sum(v == "black" for v in f[p["row"]])
    if p["col"] not in f["cols"]:
        return None
    c = f["cols"].index(p["col"])
    col = [row[c] for row in f["v"]]
    if t == "cell":
        return f["v"][f["rows"].index(p["row"])][c] if p["row"] in f["rows"] else None
    if t == "argmax":
        top = max(col)
        return f["rows"][col.index(top)] if col.count(top) == 1 else None
    if t == "colsum":
        return sum(col)
    raise KeyError(t)
