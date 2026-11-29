"""Attribute binding: colour x shape x size. Distractors share two of three attributes.

Questions referencing "the large triangle" require that combination to be unique. Re-derivation:
per-colour components classified by fill ratio / row-width profile (shape) and bbox (size).
"""
from __future__ import annotations

import numpy as np

from ..core import PALETTE, QA, SHAPES, Instance, Reject, add_noise, blank, options, pick, place, plural
from ._shapes import SIZE_PX, classify, colour_components, render

W = H = 384
N = {1: 4, 2: 6, 3: 8, 4: 10, 5: 12}
K = {1: 3, 2: 3, 3: 4, 4: 5, 5: 6}
NOISE = {1: 0, 2: 0, 3: 3, 4: 5, 5: 7}


def generate(rng: np.random.Generator, d: int) -> Instance:
    colors = pick(rng, list(PALETTE), K[d])
    objs = []
    for _ in range(N[d]):
        if objs and rng.random() < 0.15 * d:  # binding distractor: copy an object, change one attribute
            src = dict(pick(rng, objs))
            key = pick(rng, ["color", "shape", "size"])
            src[key] = pick(rng, {"color": colors, "shape": SHAPES, "size": list(SIZE_PX)}[key])
            objs.append(src)
        else:
            objs.append({"color": pick(rng, colors), "shape": pick(rng, SHAPES), "size": pick(rng, list(SIZE_PX))})
    sizes = [float(SIZE_PX[o["size"]]) for o in objs]
    pts = place(rng, sizes, W, H, gap=10)
    objs = [{**o, "x": x, "y": y, "s": s} for o, (x, y), s in zip(objs, pts, sizes)]
    img = blank(W, H)
    render(objs, img)
    img = add_noise(img, rng, NOISE[d])
    scene = {"family": "binding", "difficulty": d, "size": [W, H], "objects": objs}
    facts = facts_from_scene(scene)
    qas = []
    combos = {}
    for o in facts:
        combos.setdefault((o[2], o[1]), []).append(o)
    for (size, shape), lst in combos.items():
        if len(lst) == 1:
            p = {"t": "colour_of", "size": size, "shape": shape}
            qas.append(QA("colour_of", f"What colour is the {size} {shape}?", "choice", answer(facts, p),
                          options(rng, lst[0][0], list(PALETTE)), params=p))
    sc = {}
    for o in facts:
        sc.setdefault((o[2], o[0]), []).append(o)
    for (size, color), lst in sc.items():
        if len(lst) == 1:
            p = {"t": "shape_of", "size": size, "color": color}
            qas.append(QA("shape_of", f"What shape is the {size} {color} object?", "choice", answer(facts, p),
                          list(SHAPES), params=p))
    c, s = pick(rng, colors), pick(rng, SHAPES)
    p = {"t": "count_cs", "color": c, "shape": s}
    qas.append(QA("count_cs", f"How many {c} {plural(s)} are there?", "int", answer(facts, p), params=p))
    c, z = pick(rng, colors), pick(rng, list(SIZE_PX))
    p = {"t": "count_zc", "color": c, "size": z}
    qas.append(QA("count_zc", f"How many {z} {c} objects are there?", "int", answer(facts, p), params=p))
    return Instance(img, scene, qas)


def facts_from_scene(scene: dict) -> list[tuple[str, str, str]]:
    return sorted((o["color"], o["shape"], o["size"]) for o in scene["objects"])


def measure(arr: np.ndarray, scene: dict, mask) -> list | None:
    out = []
    for color, comps in colour_components(arr, min_area=120).items():
        for c in comps:
            shape, size = classify(c)
            if "unknown" in (shape, size):
                return None
            out.append((color, shape, size))
    return sorted(out)


def answer(f: list, p: dict):
    t = p["t"]
    if t == "colour_of":
        m = [o[0] for o in f if o[2] == p["size"] and o[1] == p["shape"]]
        return m[0] if len(m) == 1 else None
    if t == "shape_of":
        m = [o[1] for o in f if o[2] == p["size"] and o[0] == p["color"]]
        return m[0] if len(m) == 1 else None
    if t == "count_cs":
        return sum(1 for o in f if o[0] == p["color"] and o[1] == p["shape"])
    if t == "count_zc":
        return sum(1 for o in f if o[0] == p["color"] and o[2] == p["size"])
    raise KeyError(t)
