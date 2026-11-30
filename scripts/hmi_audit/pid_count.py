"""Independent P&ID checker: reads the line-up (process lines, line and crossover valves with their state
colours, crossover spans from junction dots and hop-overs, valve and vessel tags) from pixels, builds its own
flow graph and answers the question from that reading alone.  No scenetruth imports."""
from __future__ import annotations

import re
from collections import deque

import numpy as np

from . import core

COLS = [172, 312, 452, 592]           # COPIED render-spec literals: line-valve columns
GAPS = [242, 382, 522]                # COPIED crossover columns (between valve columns)
DEST_X0, DEST_X1 = 650, 752           # COPIED destination vessel box
LINE_Y0, LINE_Y1 = 98, 428             # COPIED line band: inner top+52 .. inner bottom-26 (+/- margin)
TAG = 12                              # COPIED valve tag font (regular); vessel tags are bold 13
STATES = {"OPEN": core.OK, "CLOSED": core.ALARM, "FAULT": core.WARN}
TAG_PATS = ["AA-999", "AA-999s"]
MIN_SCORE = 0.6


def _chroma(px):
    v = np.asarray(px, float)
    return v - v.mean()


_REF = {s: _chroma(c) / np.linalg.norm(_chroma(c)) for s, c in STATES.items()}


def _state(px):
    """Status colour by hue direction (robust to glare / contrast); None when the patch is grey."""
    c = _chroma(px)
    n = np.linalg.norm(c)
    if n < 35:
        return None
    best = max(_REF, key=lambda s: float(c @ _REF[s]) / n)
    return best if float(c @ _REF[best]) / n > 0.9 else "?"


def _lines(A):
    """Process-line rows from the pipe-only band between the last valve column and the vessels."""
    band = A[:, 622:646].mean(1)
    bg = np.median(band, 0)
    far = np.linalg.norm(band - bg, axis=1)
    hit = far > 40
    hit[:LINE_Y0] = False
    hit[LINE_Y1 + len(hit) - 480:] = False  # COPIED d11+ screens grow taller by whole line pitches
    runs, y = [], 0
    while y < len(hit):
        if hit[y]:
            y1 = y
            while y1 < len(hit) and hit[y1]:
                y1 += 1
            if 5 <= y1 - y <= 9:
                runs.append((y + y1 - 1) / 2)
            y = y1
        else:
            y += 1
    ys = [int(round(r)) for r in runs]
    if not 2 <= len(ys) <= 8:  # COPIED up to 6 lines at d1-d10, 7-8 at d11-d14
        raise core.Abstain(f"lines {len(ys)}")
    pipe = np.mean([band[y] for y in ys], 0)
    return ys, pipe, bg


class Reader:
    def __init__(self, a):
        self.a = a
        self.A = np.stack([core.box_blur(a[..., k], 1) for k in range(3)], -1)
        self.g = core.lum(a)
        self.ys, self.pipe, self.bg = _lines(self.A)
        self.lh = core.line_h(TAG)
        self.tw = 7 * core.pitch(TAG)

    def is_pipe(self, x, y):
        p = self.A[y, x]
        return np.linalg.norm(p - self.pipe) < 0.45 * np.linalg.norm(self.pipe - self.bg)

    def patch_state(self, x0, x1, y0, y1):
        return _state(self.A[y0:y1 + 1, x0:x1 + 1].reshape(-1, 3).mean(0))

    @staticmethod
    def _text_band(g, box, size):
        """Shrink box to the longest run of inked rows, so a stray arc or dot mark does not shift the text."""
        x0, y0, x1, y1 = [int(v) for v in box]
        crop = g[y0:y1, x0:x1]
        if crop.size == 0:
            return None
        ink = crop > crop.min() + 0.45 * (crop.max() - crop.min())
        rows = ink.sum(1) > 0
        best, cur, start = (0, 0), 0, 0
        for i, r in enumerate(list(rows) + [False]):
            if r:
                if cur == 0:
                    start = i
                cur += 1
            else:
                if cur > best[1] - best[0]:
                    best = (start, start + cur)
                cur = 0
        if best[1] - best[0] < size * 0.6:
            return None
        return (x0, y0 + best[0] - 1, x1, y0 + best[1] + 1)

    def tag(self, box, size=TAG, bold=False):
        x0, y0, x1, y1 = [int(v) for v in box]
        g = self.g if np.median(self.g[y0:y1, x0:x1]) < 128 else 255.0 - self.g  # OCR wants light ink
        bb = core.ink_bbox(g, box, 0.45)
        if bb is not None and bb[3] - bb[1] > size - 1:  # a stray mark above/below the text
            box = self._text_band(g, box, size)
            bb = core.ink_bbox(g, box, 0.45) if box else None
        if bb is None:
            raise core.Abstain(f"no tag ink at {box}")
        n = round((bb[2] - bb[0] + 2) / core.pitch(size))  # pick the pattern by ink width, not by score
        pats = [p for p in TAG_PATS if len(p) == n]
        if not pats:
            raise core.Abstain(f"tag width {n} chars at {box}")
        txt, sc, _ = core.ocr_box(g, box, [(size, bold)], pats)
        if txt is None or sc < MIN_SCORE:
            raise core.Abstain(f"tag-ocr {txt} {sc:.2f} at {box}")
        return txt

    # ------------------------------------------------------------ line valves and vessels
    def line_valves(self):
        out = []
        for i, y in enumerate(self.ys):
            vs = []
            for c in COLS:
                l, r = self.patch_state(c - 9, c - 5, y - 3, y + 3), self.patch_state(c + 5, c + 9, y - 3, y + 3)
                if l is None and r is None and self.is_pipe(c, y):
                    continue
                if l != r or l in (None, "?"):
                    raise core.Abstain(f"valve colour {l}/{r} at {c},{y}")
                t = self.tag((c - self.tw // 2 - 3, y - 21 - self.lh, c + self.tw // 2 + 3, y - 20))
                vs.append({"tag": t, "state": l, "x": c})
            out.append(vs)
        return out

    def dests(self):
        return [self.tag((DEST_X0 + 4, y - 12, DEST_X1 - 4, y + 12), 13, True) for y in self.ys]

    # ------------------------------------------------------------ crossovers
    def dot(self, x, y):
        # junction dot (r6): pipe on both sides of the column just above or just below the line; a valve
        # can start right under a deep-screen dot, so one side (upper or lower pair) is enough
        up = self.is_pipe(x - 5, y - 3) and self.is_pipe(x + 5, y - 3)
        lo = self.is_pipe(x - 5, y + 3) and self.is_pipe(x + 5, y + 3)
        pts = [(x - 4, y - 3), (x + 4, y - 3), (x - 4, y + 3), (x + 4, y + 3)]
        return up or lo or sum(self.is_pipe(px, py) for px, py in pts) >= 3

    def column(self, x):
        """Per gap (i, i+1): 'pipe' / None, plus any vertical valve found in it."""
        segs = []
        for i in range(len(self.ys) - 1):
            ya, yb = self.ys[i], self.ys[i + 1]
            bgl = np.median(self.A[ya + 12:yb - 11, x - 30], 0)

            def wide(y):  # "N.N BAR" decor box straddles the column (only in gaps no crossover uses)
                return min(np.linalg.norm(self.A[y, x - 14] - bgl), np.linalg.norm(self.A[y, x + 14] - bgl)) > 40

            rows = [y for y in range(ya + 12, yb - 11) if not wide(y)]
            vrows = [y for y in rows if self.patch_state(x - 2, x + 2, y, y) in STATES]
            prow = [y for y in rows if self.is_pipe(x, y)]
            frac = (len(vrows) + len(prow)) / max(1, len(rows))
            if len(rows) < 20:
                raise core.Abstain(f"crossover column hidden x={x} gap={i}")
            if frac > 0.8:
                pres = True
            elif frac < 0.1:
                pres = False
            else:
                raise core.Abstain(f"crossover pipe unclear x={x} gap={i} frac={frac:.2f}")
            valve = None
            vrows = [y for y in range(ya + 5, yb - 4) if self.patch_state(x - 2, x + 2, y, y) in STATES]
            if vrows:
                v0, v1 = min(vrows), max(vrows)
                vy = (v0 + v1) // 2
                st = self.patch_state(x - 3, x + 3, vy - 9, vy - 4)
                st2 = self.patch_state(x - 3, x + 3, vy + 4, vy + 9)
                if not pres or not 14 <= v1 - v0 <= 26 or st != st2 or st in (None, "?"):
                    raise core.Abstain(f"crossover valve unclear x={x} gap={i}")
                t = self.tag((x + 12, vy - self.lh // 2 - 1, x + 14 + self.tw + 3, vy + self.lh // 2 - 1))
                valve = {"tag": t, "state": st, "x": x, "y": vy}
            segs.append((pres, valve))
        return segs

    def crossovers(self):
        n = len(self.ys)
        cols = {x: self.column(x) for x in GAPS}
        dots = {(x, j): self.dot(x, self.ys[j]) for x in GAPS for j in range(n)}
        deep = any(dots.values())
        out = []
        for x, segs in cols.items():
            if not deep:
                for i, (pres, valve) in enumerate(segs):
                    if pres and valve is None:
                        raise core.Abstain(f"crossover without valve x={x} gap={i}")
                    if pres:
                        out.append({**valve, "a": i, "b": i + 1})
                continue
            i = 0
            while i < n - 1:
                if not segs[i][0]:
                    i += 1
                    continue
                k = i
                while k < n - 1 and segs[k][0]:
                    k += 1
                stops = [j for j in range(i, k + 1) if dots[(x, j)]]
                if stops[:1] != [i] or stops[-1:] != [k] or len(stops) < 2:
                    raise core.Abstain(f"crossover chain x={x} {i}-{k} dots {stops}")
                for a, b in zip(stops, stops[1:]):
                    for m in range(a + 1, b):  # passed line must be a hop: gap in the column at that line
                        ym = self.ys[m]
                        gap = not self.is_pipe(x, ym - 4) and not self.is_pipe(x, ym + 4)
                        if not gap or not self.is_pipe(x + 6, ym - 5):  # hop: gap in the column, arc on the right
                            raise core.Abstain(f"hop unclear x={x} line={m}")
                    vs = [segs[g][1] for g in range(a, b) if segs[g][1]]
                    if len(vs) != 1 or segs[a][1] is None:
                        raise core.Abstain(f"crossover {a}-{b} at x={x} valves {len(vs)}")
                    out.append({**vs[0], "a": a, "b": b})
                i = k
        return out, deep


# ---------------------------------------------------------------- my own flow graph
class Graph:
    def __init__(self, lines, cross, dests):
        self.lines, self.cross, self.dests = lines, cross, dests
        self.edges = []  # (u, v, tag)
        self.state = {}
        for i, vs in enumerate(lines):
            self.edges.append(("H", (i, 0), None))
            for j, v in enumerate(vs):
                self.edges.append(((i, j), (i, j + 1), v["tag"]))
                self.state[v["tag"]] = v["state"]
        for c in cross:
            sa = sum(v["x"] < c["x"] for v in lines[c["a"]])
            sb = sum(v["x"] < c["x"] for v in lines[c["b"]])
            self.edges.append(((c["a"], sa), (c["b"], sb), c["tag"]))
            self.state[c["tag"]] = c["state"]
        self.ends = [(i, len(vs)) for i, vs in enumerate(lines)]

    def seen(self, over=None):
        st = {**self.state, **(over or {})}
        adj = {}
        for u, v, t in self.edges:
            if t is None or st[t] == "OPEN":
                adj.setdefault(u, []).append(v)
                adj.setdefault(v, []).append(u)
        seen, q = {"H"}, deque(["H"])
        while q:
            u = q.popleft()
            for v in adj.get(u, ()):
                if v not in seen:
                    seen.add(v)
                    q.append(v)
        return seen

    def reached(self, over=None):
        s = self.seen(over)
        return {i for i, e in enumerate(self.ends) if e in s}

    def min_open(self, i):
        dist = {"H": 0}
        dq = deque(["H"])
        adj = {}
        for u, v, t in self.edges:
            s = "OPEN" if t is None else self.state[t]
            if s == "FAULT":
                continue
            w = 0 if s == "OPEN" else 1
            adj.setdefault(u, []).append((v, w))
            adj.setdefault(v, []).append((u, w))
        while dq:
            u = dq.popleft()
            for v, w in adj.get(u, ()):
                if dist[u] + w < dist.get(v, 1e9):
                    dist[v] = dist[u] + w
                    (dq.appendleft if w == 0 else dq.append)(v)
        if self.ends[i] not in dist:
            raise core.Abstain("dest unreachable even with every closed valve opened")
        return dist[self.ends[i]]


def _dest_line(q, dests):
    names = [t for t in core.tags_in(q) if t in dests]
    if len(names) != 1:
        raise core.Abstain(f"dest tag in question not read ({core.tags_in(q)} vs {dests})")
    return dests.index(names[0])


def _valve_tags(q, G):
    ts = core.tags_in(q)
    miss = [t for t in ts if t not in G.state]
    if miss:
        raise core.Abstain(f"valve tag not read {miss}")
    return ts


def answer(G: Graph, task: dict):
    q = task["question"]
    if q.startswith("What state does valve"):
        (t,) = _valve_tags(q, G)
        return G.state[t]
    if "on the horizontal line that feeds" in q:
        i = _dest_line(q, G.dests)
        return sum(v["state"] != "OPEN" for v in G.lines[i])
    if "even though their own horizontal line" in q:
        return sum(any(v["state"] != "OPEN" for v in G.lines[i]) for i in G.reached())
    if "how many destination vessels can receive flow" in q:
        return len(G.reached())
    if "receives no flow" in q:
        i = _dest_line(q, G.dests)
        if i in G.reached():
            raise core.Abstain("target is fed in my reading")
        fixes = [c for c in task.get("choices") or [] if G.state.get(c) == "CLOSED"
                 and i in G.reached({c: "OPEN"})]
        if len(fixes) != 1:
            raise core.Abstain(f"fixes among choices {fixes}")
        return fixes[0]
    if q.startswith("What is the smallest number of CLOSED valves"):
        return G.min_open(_dest_line(q, G.dests))
    m = re.match(r"If valves? (.+?) were (BOTH )?closed", q)
    if m:
        ts = _valve_tags(m.group(1), G)
        if len(ts) != (2 if m.group(2) else 1):
            raise core.Abstain(f"isolate tags {ts}")
        return len(G.reached() - G.reached({t: "CLOSED" for t in ts}))
    if "are cut off from pump" in q:
        s = G.seen()
        return sum(G.state[t] == "OPEN" and u not in s and v not in s for u, v, t in G.edges if t)
    raise core.Abstain("template")


def read(a):
    R = Reader(a)
    lines = R.line_valves()
    cross, deep = R.crossovers()
    dests = R.dests()
    tags = [v["tag"] for vs in lines for v in vs] + [c["tag"] for c in cross]
    if len(set(tags)) != len(tags) or len(set(dests)) != len(dests):
        raise core.Abstain("duplicate tag reading")
    if any(not vs for vs in lines):
        raise core.Abstain("line without valves")
    return Graph(lines, cross, dests), deep


def check(rgb: np.ndarray, task: dict):
    G, deep = read(rgb)
    mine = answer(G, task)
    info = f"lines={len(G.lines)} valves={len(G.state)} cross={len(G.cross)} deep={int(deep)}"
    return mine, info
