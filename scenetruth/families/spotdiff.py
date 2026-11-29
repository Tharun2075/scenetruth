"""Spot the difference: two panels share objects and the SAME noise field; 1-3 edits on the right
(colour / shape / size change, object added, object removed). Edited objects keep >=30 px clear of
each other so each edit is one connected difference region.

Re-derivation: per-pixel |left - right| from the PNG, dilated, connected components; each region is
classed added / removed / changed by which panel holds non-background pixels inside it.
"""
from __future__ import annotations

import numpy as np
from PIL import Image
from scipy import ndimage

from ..core import BACKGROUND, PALETTE, QA, SHAPES, Instance, Reject, blank, colour_mask, components, pick, place
from ._shapes import SIZE_PX, render

P, GAPX = 300, 20
W, H = 2 * P + GAPX, P
N = {1: 4, 2: 5, 3: 6, 4: 8, 5: 10}
KMAX = {1: 1, 2: 2, 3: 3, 4: 3, 5: 3}
NOISE = {1: 0, 2: 0, 3: 3, 4: 5, 5: 7}
EDITS = ["color", "shape", "size", "add", "remove"]
QUAD_MARGIN, EDIT_GAP, DILATE = 40, 30, 10


def _gap(a: dict, b: dict) -> float:
    return max(abs(a["x"] - b["x"]), abs(a["y"] - b["y"])) - (a["fp"] + b["fp"]) / 2


def generate(rng: np.random.Generator, d: int) -> Instance:
    colors = list(PALETTE)
    k = int(rng.integers(1, KMAX[d] + 1))
    kinds = [pick(rng, EDITS) for _ in range(k)]
    n_add = kinds.count("add")
    objs = [{"color": pick(rng, colors), "shape": pick(rng, SHAPES), "size": pick(rng, list(SIZE_PX))}
            for _ in range(N[d] + n_add)]
    edits = []
    targets = list(range(N[d]))
    order = [int(i) for i in rng.permutation(len(targets))]
    adds = iter(range(N[d], N[d] + n_add))
    for kind in kinds:
        idx = next(adds) if kind == "add" else targets[order.pop()]
        new = {}
        if kind == "color":
            new["color"] = pick(rng, [c for c in colors if c != objs[idx]["color"]])
        elif kind == "shape":
            new["shape"] = pick(rng, [s for s in SHAPES if s != objs[idx]["shape"]])
        elif kind == "size":
            new["size"] = pick(rng, [s for s in SIZE_PX if s != objs[idx]["size"]])
        edits.append({"kind": kind, "obj": idx, "new": new})
    fp = [float(max(SIZE_PX[o["size"]], SIZE_PX.get(next((e["new"].get("size") for e in edits if e["obj"] == i
                                                            and "size" in e["new"]), o["size"]), 0)))
          for i, o in enumerate(objs)]
    pts = place(rng, fp, P, P, gap=14)
    for o, (x, y), f in zip(objs, pts, fp):
        o.update(x=x, y=y, s=float(SIZE_PX[o["size"]]), fp=f)
    ed = [objs[e["obj"]] for e in edits]
    if any(_gap(a, b) < EDIT_GAP for i, a in enumerate(ed) for b in ed[i + 1:]):
        raise Reject("edits too close")
    left = [o for i, o in enumerate(objs) if i < N[d]]
    right = []
    for i, o in enumerate(objs):
        e = next((e for e in edits if e["obj"] == i), None)
        if e is None:
            if i < N[d]:
                right.append(o)
        elif e["kind"] != "remove":
            r = {**o, **e["new"]}
            r["s"] = float(SIZE_PX[r["size"]])
            right.append(r)
    li, ri = blank(P, P), blank(P, P)
    render(left, li)
    render(right, ri)
    noise = np.clip(np.rint(rng.normal(0, NOISE[d], (P, P, 3))), -18, 18).astype(np.int16) if NOISE[d] else 0
    canvas = np.zeros((H, W, 3), np.int16)
    canvas[:] = (150, 150, 146)
    canvas[:, :P] = np.asarray(li, np.int16) + noise
    canvas[:, P + GAPX:] = np.asarray(ri, np.int16) + noise
    img = Image.fromarray(np.clip(canvas, 0, 255).astype(np.uint8), "RGB")
    scene = {"family": "spotdiff", "difficulty": d, "size": [W, H], "objects": objs, "edits": edits,
             "render": {"panel": P, "gap": GAPX}}
    facts = [({"add": "added", "remove": "removed"}.get(e["kind"], "changed"), objs[e["obj"]]["x"],
              objs[e["obj"]]["y"]) for e in edits]
    qas = []
    p = {"t": "count"}
    qas.append(QA("count", "The right picture was made from the left one with a few edits. How many differences "
                  "are there?", "int", answer(facts, p), params=p))
    p = {"t": "added"}
    qas.append(QA("added", "Does the right picture contain an object that is not in the left picture at all (ignore objects that "
                  "only changed colour, size or shape)? Answer yes or no.", "choice", answer(facts, p), ["yes", "no"], params=p))
    p = {"t": "removed"}
    qas.append(QA("removed", "Is there an object in the left picture that is not in the right picture at all (ignore objects that "
                  "only changed colour, size or shape)? Answer yes or no.", "choice", answer(facts, p), ["yes", "no"], params=p))
    if k == 1 and min(abs(ed[0]["x"] - P / 2), abs(ed[0]["y"] - P / 2)) >= QUAD_MARGIN:
        p = {"t": "quadrant"}
        qas.append(QA("quadrant", "There is exactly one difference between the pictures. In which quadrant of the "
                      "picture is it?", "choice", answer(facts, p),
                      ["top-left", "top-right", "bottom-left", "bottom-right"], params=p))
    return Instance(img, scene, qas)


def measure(arr: np.ndarray, scene: dict, mask) -> list | None:
    p, g = scene["render"]["panel"], scene["render"]["gap"]
    L = arr[:, :p, :3].astype(np.int32)
    R = arr[:, p + g:2 * p + g, :3].astype(np.int32)
    raw = np.abs(L - R).max(-1) > 40
    grown = ndimage.binary_dilation(raw, structure=np.ones((3, 3), bool), iterations=DILATE)
    lobj = ~colour_mask(L, BACKGROUND, 45)
    robj = ~colour_mask(R, BACKGROUND, 45)
    out = []
    for c in components(grown, min_area=1):
        y0, x0 = c["slice"][0].start, c["slice"][1].start
        m = c["mask"]
        r = raw[c["slice"]] & m
        if r.sum() < 10:
            continue
        nl, nr = int((lobj[c["slice"]] & m).sum()), int((robj[c["slice"]] & m).sum())
        kind = "added" if nl < 10 <= nr else "removed" if nr < 10 <= nl else "changed"
        ys, xs = np.nonzero(r)
        out.append((kind, float(xs.mean() + x0), float(ys.mean() + y0)))
    return out


def answer(f: list, p: dict):
    t = p["t"]
    if t == "count":
        return len(f)
    if t == "added":
        return "yes" if any(k == "added" for k, _, _ in f) else "no"
    if t == "removed":
        return "yes" if any(k == "removed" for k, _, _ in f) else "no"
    if t == "quadrant":
        if len(f) != 1:
            return None
        _, x, y = f[0]
        return ("top" if y < P / 2 else "bottom") + "-" + ("left" if x < P / 2 else "right")
    raise KeyError(t)
