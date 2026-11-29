"""Chart reading: bar charts (d1-5) and line charts (d3-5) rendered with matplotlib (Agg).

Answers come from the data table. Re-derivation reads bar tops / marker centroids from the PNG and
converts pixels to values with the axis calibration stored at render time (scene["render"]), which
is layout, not answers. Ambiguous questions (near-ties, values close to a threshold) are rejected.
"""
from __future__ import annotations

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
from matplotlib import font_manager  # noqa: E402
from PIL import Image  # noqa: E402

from ..core import FONT_PATH, PALETTE, QA, Instance, Reject, add_noise, colour_mask, components, options, pick, words  # noqa: E402

W, H, DPI = 400, 300, 100
YMAX = {1: 10, 2: 20, 3: 50, 4: 100, 5: 100}
TOL = {1: 0, 2: 1, 3: 2, 4: 4, 5: 4}
NOISE = {1: 0, 2: 0, 3: 2, 4: 3, 5: 4}
BLUE, ORANGE = PALETTE["blue"], PALETTE["orange"]
font_manager.fontManager.addfont(str(FONT_PATH))
RC = {"font.family": "DejaVu Sans", "text.antialiased": False, "lines.antialiased": False,
      "patch.antialiased": False, "svg.hashsalt": "scenetruth", "axes.unicode_minus": False}


def _render(kind: str, labels, values, d, title):
    with plt.rc_context(RC):
        fig = plt.figure(figsize=(W / DPI, H / DPI), dpi=DPI)
        ax = fig.add_axes([0.13, 0.14, 0.82, 0.74])
        ymax = YMAX[d]
        xs = np.arange(len(values))
        if kind == "bar":
            bars = ax.bar(xs, values, width=0.6, color=np.array(BLUE) / 255, antialiased=False, zorder=2)
            if d == 1:
                for b, v in zip(bars, values):
                    ax.text(b.get_x() + b.get_width() / 2, v + ymax * 0.02, str(v), ha="center", va="bottom", fontsize=8)
        else:
            ax.plot(xs, values, color=np.array(BLUE) / 255, lw=1.5, zorder=2, antialiased=False)
            ax.plot(xs, values, "o", ms=7, color=np.array(ORANGE) / 255, zorder=3, antialiased=False)
        ax.set_xticks(xs, labels, fontsize=8)
        ax.set_ylim(0, ymax * 1.08 if kind == "bar" else ymax * 1.12)
        ax.set_xlim(-0.6, len(values) - 0.4)
        ax.yaxis.set_major_locator(matplotlib.ticker.MaxNLocator(5, integer=True))
        ax.tick_params(labelsize=8)
        if d >= 4:
            ax.grid(axis="y", color="0.85", lw=0.8, zorder=0)
        ax.set_title(title, fontsize=10)
        fig.canvas.draw()
        to_px = ax.transData.transform
        y0, ytop = H - to_px((0, 0))[1], H - to_px((0, ymax))[1]
        xpx = [float(to_px((x, 0))[0]) for x in xs]
        img = Image.fromarray(np.asarray(fig.canvas.buffer_rgba())[..., :3].copy())
        plt.close(fig)
    return img, {"y0": float(y0), "ytop": float(ytop), "ymax": ymax, "xpx": xpx, "kind": kind}


def generate(rng: np.random.Generator, d: int) -> Instance:
    kind = "line" if d >= 3 and rng.random() < 0.5 else "bar"
    ymax = YMAX[d]
    if kind == "bar":
        n = int(rng.integers(3, 4 + d))
        labels = [w.capitalize() for w in pick(rng, words(), n)]
        if max(len(w) for w in labels) > 7 and n > 5:
            raise Reject("labels too long")
        values = [int(v) for v in rng.integers(max(1, ymax // 10), ymax + 1, n)]
        title = f"{pick(rng, ['Sales', 'Visits', 'Votes', 'Orders', 'Points'])} by item"
    else:
        n = int(rng.integers(5, 8))
        start = int(rng.integers(2010, 2018))
        labels = [str(start + i) for i in range(n)]
        values = [int(v) for v in rng.integers(max(1, ymax // 10), ymax + 1, n)]
        title = f"{pick(rng, ['Members', 'Rainfall', 'Downloads', 'Trips'])} per year"
    img, render = _render(kind, labels, values, d, title)
    img = add_noise(img, rng, NOISE[d])
    scene = {"family": "chart", "difficulty": d, "size": [W, H], "kind": kind, "labels": labels,
             "values": values, "title": title, "render": render}
    f = {"values": [float(v) for v in values], "labels": labels}
    tol, qas = TOL[d], []
    srt = sorted(values)
    margin = max(1, 0.04 * ymax)
    i = int(rng.integers(n))
    if kind == "bar":
        if srt[-1] - srt[-2] >= margin:
            p = {"t": "tallest"}
            qas.append(QA("tallest", "Which bar in the chart is the tallest?", "choice", answer(f, p),
                          options(rng, labels[values.index(srt[-1])], labels), params=p))
        p = {"t": "value", "i": i}
        qas.append(QA("value", f"What is the value of the '{labels[i]}' bar? Answer with a number.", "int",
                      values[i], tolerance=tol, params=p))
        v = int(rng.integers(1, 10)) * ymax // 10
        if all(abs(x - v) >= 0.05 * ymax for x in values):
            p = {"t": "count_above", "v": v}
            qas.append(QA("count_above", f"How many bars have a value greater than {v}?", "int",
                          answer(f, p), params=p))
    else:
        if srt[-1] - srt[-2] >= margin:
            p = {"t": "highest_year"}
            qas.append(QA("highest_year", "In which year is the value highest?", "choice", answer(f, p),
                          options(rng, labels[values.index(srt[-1])], labels), params=p))
        inc = sorted(values[k + 1] - values[k] for k in range(n - 1))
        if inc[-1] > 0 and inc[-1] - inc[-2] >= margin:
            p = {"t": "largest_increase"}
            pool = [f"{labels[k]}-{labels[k + 1]}" for k in range(n - 1)]
            qas.append(QA("largest_increase", "Between which two consecutive years did the value increase the most?",
                          "choice", answer(f, p), options(rng, answer(f, p), pool), params=p))
        p = {"t": "value", "i": i}
        qas.append(QA("value", f"What is the value in {labels[i]}? Answer with a number.", "int",
                      values[i], tolerance=tol, params=p))
    return Instance(img, scene, qas)


def measure(arr: np.ndarray, scene: dict, mask) -> dict | None:
    r = scene["render"]
    scale = r["ymax"] / (r["y0"] - r["ytop"])
    if r["kind"] == "bar":
        comps = components(colour_mask(arr, BLUE, 45), min_area=20)
        comps.sort(key=lambda c: c["cx"])
        if len(comps) != len(r["xpx"]):
            return None
        vals = [(r["y0"] - c["bbox"][1]) * scale for c in comps]
    else:
        comps = components(colour_mask(arr, ORANGE, 45), min_area=12)
        comps.sort(key=lambda c: c["cx"])
        if len(comps) != len(r["xpx"]) or any(abs(c["cx"] - x) > 3 for c, x in zip(comps, r["xpx"])):
            return None
        vals = [(r["y0"] - 0.5 - c["cy"]) * scale for c in comps]
    return {"values": vals, "labels": scene["labels"]}


def answer(f: dict, p: dict):
    v, lab, t = f["values"], f["labels"], p["t"]
    if t in ("tallest", "highest_year"):
        return lab[int(np.argmax(v))]
    if t == "value":
        return v[p["i"]]
    if t == "count_above":
        return sum(1 for x in v if x > p["v"])
    if t == "largest_increase":
        k = int(np.argmax(np.diff(v)))
        return f"{lab[k]}-{lab[k + 1]}"
    raise KeyError(t)
