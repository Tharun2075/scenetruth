"""Spatial relations: left/right/above/below, nearest object, count-left-of.

One object per colour, no overlaps. Every relation asked has a clear pixel margin; nearest-object
questions need the runner-up >= 25% and >= 20 px further. Re-derivation: centroid of each colour's
single connected component in the PNG.
"""
from __future__ import annotations

import math

import numpy as np

from ..core import PALETTE, QA, SHAPES, Instance, Reject, add_noise, blank, options, pick, place
from ._shapes import centroid, colour_components, render

W = H = 384
N = {1: 3, 2: 4, 3: 5, 4: 6, 5: 7}
NOISE = {1: 0, 2: 0, 3: 3, 4: 5, 5: 7}
MARGIN = 30


def generate(rng: np.random.Generator, d: int) -> Instance:
    n = N[d]
    colors = pick(rng, list(PALETTE), n)
    lo, hi = (36, 58) if d <= 3 else (28, 50)
    sizes = [float(rng.integers(lo, hi)) for _ in range(n)]
    pts = place(rng, sizes, W, H, gap=14)
    objs = [{"shape": pick(rng, SHAPES), "color": c, "x": x, "y": y, "s": s}
            for c, (x, y), s in zip(colors, pts, sizes)]
    img = blank(W, H)
    render(objs, img)
    img = add_noise(img, rng, NOISE[d])
    scene = {"family": "spatial", "difficulty": d, "size": [W, H], "objects": objs}
    facts = facts_from_scene(scene)
    desc = {o["color"]: f"{o['color']} {o['shape']}" for o in objs}
    qas = []
    for _ in range(6):
        a, b = pick(rng, colors, 2)
        (ax, ay), (bx, by) = facts[a], facts[b]
        if abs(ax - bx) >= MARGIN:
            p = {"t": "left_of", "a": a, "b": b}
            qas.append(QA("left_of", f"Is the {desc[a]} to the left of the {desc[b]}?", "choice",
                          answer(facts, p), ["yes", "no"], params=p))
        if abs(ay - by) >= MARGIN:
            p = {"t": "above", "a": a, "b": b}
            qas.append(QA("above", f"Is the {desc[a]} above the {desc[b]}?", "choice",
                          answer(facts, p), ["yes", "no"], params=p))
    for a in colors:
        ds = sorted((math.dist(facts[a], facts[o]), o) for o in colors if o != a)
        if len(ds) >= 2 and ds[1][0] >= 1.25 * ds[0][0] and ds[1][0] - ds[0][0] >= 20:
            p = {"t": "closest", "a": a, "desc": desc}
            ch = options(rng, desc[ds[0][1]], [desc[o] for o in colors if o != a])
            qas.append(QA("closest", f"Which object is closest to the {desc[a]}?", "choice",
                          answer(facts, p), ch, params=p))
        ax = facts[a][0]
        if all(abs(facts[o][0] - ax) >= 20 for o in colors if o != a):
            p = {"t": "count_left", "a": a}
            qas.append(QA("count_left", f"How many objects are to the left of the {desc[a]}?", "int",
                          answer(facts, p), params=p))
    if not qas:
        raise Reject("no unambiguous relation")
    return Instance(img, scene, qas)


def facts_from_scene(scene: dict) -> dict:
    return {o["color"]: centroid(o) for o in scene["objects"]}


def measure(arr: np.ndarray, scene: dict, mask) -> dict | None:
    out = {}
    for c, comps in colour_components(arr, min_area=200).items():
        if len(comps) > 1:
            return None
        if comps:
            out[c] = (comps[0]["cx"], comps[0]["cy"])
    return out


def answer(f: dict, p: dict):
    t = p["t"]
    if any(k in p and p[k] not in f for k in ("a", "b")):
        return None
    if t == "left_of":
        return "yes" if f[p["a"]][0] < f[p["b"]][0] else "no"
    if t == "above":
        return "yes" if f[p["a"]][1] < f[p["b"]][1] else "no"
    if t == "closest":
        a = p["a"]
        best = min((o for o in f if o != a), key=lambda o: math.dist(f[a], f[o]))
        return p["desc"].get(best)
    if t == "count_left":
        return sum(1 for o in f if o != p["a"] and f[o][0] < f[p["a"]][0])
    raise KeyError(t)
