"""Counting under occlusion: overlapping flat shapes; count by colour / total / not-colour.

Ambiguity rules (reject, never patch): every object keeps >= VIS[d] of its area visible as ONE
connected region of >= 150 px, and same-colour objects never touch, so each object is exactly one
colour component. Re-derivation: connected components per palette colour in the PNG, cross-checked
against the per-object id mask layer.
"""
from __future__ import annotations

import numpy as np
from PIL import Image
from scipy import ndimage

from ..core import PALETTE, QA, SHAPES, Instance, Reject, add_noise, blank, components, pick, plural, place
from ._shapes import colour_components, obj_mask, render

W = H = 384
N = {1: (3, 5), 2: (5, 7), 3: (6, 9), 4: (8, 11), 5: (10, 13)}
K = {1: 2, 2: 3, 3: 3, 4: 4, 5: 5}
VIS = {1: 1.0, 2: 0.85, 3: 0.7, 4: 0.55, 5: 0.4}
NOISE = {1: 0, 2: 0, 3: 3, 4: 5, 5: 7}


def _visible(masks: list[np.ndarray]) -> list[np.ndarray]:
    out, above = [None] * len(masks), np.zeros((H, W), bool)
    for i in range(len(masks) - 1, -1, -1):
        out[i] = masks[i] & ~above
        above |= masks[i]
    return out


def _ok(objs, masks) -> bool:
    vis = _visible(masks)
    thr = VIS[objs[0]["d"]]
    for o, m, v in zip(objs, masks, vis):
        if v.sum() < 150 or v.sum() < thr * m.sum() - 1:
            return False
        if ndimage.label(v, structure=np.ones((3, 3), bool))[1] != 1:
            return False
    for i, a in enumerate(objs):
        grown = ndimage.binary_dilation(vis[i], iterations=2)
        for j in range(i + 1, len(objs)):
            if objs[j]["color"] == a["color"] and (grown & vis[j]).any():
                return False
    return True


def generate(rng: np.random.Generator, d: int) -> Instance:
    n = int(rng.integers(N[d][0], N[d][1] + 1))
    colors = pick(rng, list(PALETTE), K[d])
    objs, masks = [], []
    if d == 1:
        sizes = [float(rng.integers(40, 64)) for _ in range(n)]
        pts = place(rng, sizes, W, H, gap=10)
        for (x, y), s in zip(pts, sizes):
            objs.append({"shape": pick(rng, SHAPES), "color": pick(rng, colors), "x": x, "y": y, "s": s, "d": d})
        masks = [obj_mask(o, W, H) for o in objs]
        if not _ok(objs, masks):
            raise Reject("d1 overlap")
    else:
        for _ in range(n):
            for _try in range(60):
                s = float(rng.integers(40, 72))
                o = {"shape": pick(rng, SHAPES), "color": pick(rng, colors), "d": d, "s": s,
                     "x": int(rng.integers(s // 2 + 6, W - s // 2 - 6)), "y": int(rng.integers(s // 2 + 6, H - s // 2 - 6))}
                m = obj_mask(o, W, H)
                if _ok(objs + [o], masks + [m]):
                    objs.append(o)
                    masks.append(m)
                    break
            else:
                raise Reject("could not place occluded object")
    for o in objs:
        o.pop("d")
    img = blank(W, H)
    render(objs, img)
    img = add_noise(img, rng, NOISE[d])
    idmask = np.zeros((H, W), np.uint8)
    for i, m in enumerate(masks):
        idmask[m] = i + 1
    scene = {"family": "counting", "difficulty": d, "size": [W, H], "objects": objs}
    facts = facts_from_scene(scene)
    present = sorted(facts["by_colour"])
    absent = [c for c in PALETTE if c not in present]
    qas = []
    for c in present + ([pick(rng, absent)] if rng.random() < 0.15 else []):
        qas.append(QA("count_colour", f"How many {c} shapes are in the image?", "int",
                      answer({**facts}, {"t": "count_colour", "c": c}), params={"t": "count_colour", "c": c}))
    qas.append(QA("count_total", "How many shapes are in the image in total? Count partly hidden shapes too.",
                  "int", facts["total"], params={"t": "count_total"}))
    c = pick(rng, present)
    qas.append(QA("count_not_colour", f"How many shapes in the image are not {c}?", "int",
                  answer(facts, {"t": "count_not_colour", "c": c}), params={"t": "count_not_colour", "c": c}))
    return Instance(img, scene, qas, mask=Image.fromarray(idmask, "L"))


def facts_from_scene(scene: dict) -> dict:
    by: dict[str, int] = {}
    for o in scene["objects"]:
        by[o["color"]] = by.get(o["color"], 0) + 1
    return {"by_colour": by, "total": len(scene["objects"])}


def measure(arr: np.ndarray, scene: dict, mask: np.ndarray | None) -> dict | None:
    comps = colour_components(arr, min_area=60)
    by = {c: len(v) for c, v in comps.items() if v}
    total = sum(by.values())
    if mask is not None:  # second signal: the id layer must show the same number of single-region objects
        ids = [i for i in np.unique(mask) if i]
        if len(ids) != total or any(len(components(mask == i, 1)) != 1 for i in ids):
            return None
    return {"by_colour": by, "total": total}


def answer(facts: dict, p: dict) -> int:
    if p["t"] == "count_colour":
        return facts["by_colour"].get(p["c"], 0)
    if p["t"] == "count_total":
        return facts["total"]
    if p["t"] == "count_not_colour":
        return facts["total"] - facts["by_colour"].get(p["c"], 0)
    raise KeyError(p["t"])
