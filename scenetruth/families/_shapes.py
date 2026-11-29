"""Shape scene helpers shared by counting / spatial / binding / spotdiff."""
from __future__ import annotations

import numpy as np
from PIL import Image, ImageDraw

from ..core import PALETTE, SHAPES, colour_mask, components, draw_shape

SIZE_PX = {"small": 26, "medium": 44, "large": 68}


def obj_mask(o: dict, w: int, h: int) -> np.ndarray:
    im = Image.new("L", (w, h), 0)
    draw_shape(ImageDraw.Draw(im), o["shape"], o["x"], o["y"], o["s"], 255)
    return np.asarray(im) > 0


def render(objs: list[dict], img: Image.Image, dx: int = 0) -> None:
    d = ImageDraw.Draw(img)
    for o in objs:
        draw_shape(d, o["shape"], o["x"] + dx, o["y"], o["s"], PALETTE[o["color"]])


def centroid(o: dict) -> tuple[float, float]:
    if o["shape"] == "triangle":  # area centroid sits a third of the half-height below the box centre
        return float(o["x"]), float(o["y"] + o["s"] / 6)
    return float(o["x"]), float(o["y"])


def classify(c: dict) -> tuple[str, str]:
    """(shape, size) of a component from its pixels only: fill ratio + row-width profile + bbox."""
    m = c["mask"]
    hgt, wid = m.shape
    fill = c["area"] / float(hgt * wid)
    if fill >= 0.9:
        shape = "square"
    elif 0.70 <= fill <= 0.86:
        shape = "circle"
    elif 0.40 <= fill <= 0.62:
        rows = m.sum(1)
        shape = "triangle" if rows[int(hgt * 0.85)] > rows[int(hgt * 0.5)] else "diamond"
    else:
        shape = "unknown"
    side = max(hgt, wid)
    size = min(SIZE_PX, key=lambda k: abs(SIZE_PX[k] - side))
    if abs(SIZE_PX[size] - side) > 6:
        size = "unknown"
    return shape, size


def colour_components(arr: np.ndarray, min_area: int = 60, tol: float = 45) -> dict[str, list[dict]]:
    return {name: components(colour_mask(arr, rgb, tol), min_area) for name, rgb in PALETTE.items()}


def describe(o: dict, size: bool = False) -> str:
    return (f"{o['size']} " if size else "") + f"{o['color']} {o['shape']}"


__all__ = ["SHAPES", "SIZE_PX", "obj_mask", "render", "centroid", "classify", "colour_components", "describe"]
