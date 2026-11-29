"""Gauge and clock reading.

Clock: analogue face, hour + minute hands. Gauge: semicircular dial with a needle and a red zone.
Re-derivation scans annuli around the dial centre for hand/needle pixels and turns their angles back
into a reading; the hour hand is told from the minute hand by radius (only the minute hand reaches
the outer ring). Hands closer than 20 degrees, readings near tick midpoints and red-zone edges are
rejected at generation.
"""
from __future__ import annotations

import math

import numpy as np
from PIL import ImageDraw

from ..core import PALETTE, QA, Instance, Reject, add_noise, blank, colour_mask, font

W = H = 320
CX, CY, R = 160, 160, 140
STEP = {1: 30, 2: 15, 3: 5, 4: 1, 5: 1}
NOISE = {1: 0, 2: 0, 3: 3, 4: 4, 5: 6}
GCX, GCY, GR = 160, 215, 128
RANGES = {1: (100, 20, 10), 2: (100, 20, 5), 3: (200, 50, 10), 4: (60, 10, 2), 5: (240, 40, 8)}  # max, major, minor


def _pt(cx, cy, ang, r):
    a = math.radians(ang)
    return cx + r * math.sin(a), cy - r * math.cos(a)


def _clock(rng, d):
    img = blank(W, H)
    dr = ImageDraw.Draw(img)
    dr.ellipse([CX - R, CY - R, CX + R, CY + R], fill=(250, 250, 248), outline=(30, 30, 30), width=3)
    for k in range(60):
        if d >= 3 or k % 5 == 0:
            r0 = 0.88 * R if k % 5 == 0 else 0.93 * R
            dr.line([_pt(CX, CY, k * 6, r0), _pt(CX, CY, k * 6, 0.98 * R)], fill=(30, 30, 30), width=3 if k % 5 == 0 else 1)
    nums = range(1, 13) if d <= 3 else ((3, 6, 9, 12) if d == 4 else ())
    f = font(18)
    for n in nums:
        dr.text(_pt(CX, CY, n * 30, 0.78 * R), str(n), fill=(20, 20, 20), font=f, anchor="mm")
    m = int(rng.integers(0, 60 // STEP[d])) * STEP[d]
    h = int(rng.integers(1, 13))
    am, ah = m * 6.0, (h % 12) * 30 + m * 0.5
    gap = abs(am - ah) % 360
    if min(gap, 360 - gap) < 20:
        raise Reject("hands overlap")
    hc, mc = (PALETTE["red"], PALETTE["blue"]) if d <= 3 else ((20, 20, 20), (20, 20, 20))
    dr.line([(CX, CY), _pt(CX, CY, ah, 0.45 * R)], fill=hc, width=7)
    dr.line([(CX, CY), _pt(CX, CY, am, 0.70 * R)], fill=mc, width=3)
    dr.ellipse([CX - 6, CY - 6, CX + 6, CY + 6], fill=(20, 20, 20))
    scene = {"kind": "clock", "h": h, "m": m, "render": {"cx": CX, "cy": CY, "r": R}}
    return img, scene


def _gauge(rng, d):
    vmax, major, minor = RANGES[d]
    img = blank(W, H)
    dr = ImageDraw.Draw(img)
    box = [GCX - GR - 8, GCY - GR - 8, GCX + GR + 8, GCY + GR + 8]
    dr.pieslice(box, 180, 360, fill=(250, 250, 248))
    dr.arc(box, 180, 360, fill=(30, 30, 30), width=2)  # no baseline: it would sit on the 0 / max needle angles
    red = int(rng.integers(5, 9)) * vmax // 10 // minor * minor
    # red zone band: outer annulus from red..vmax (angles: value 0 at -90 deg, vmax at +90 deg, clockwise from 12)
    a0, a1 = -90 + 180 * red / vmax, 90
    dr.arc([GCX - GR, GCY - GR, GCX + GR, GCY + GR], a0 - 90, a1 - 90, fill=PALETTE["red"], width=10)
    f = font(13)
    for v in range(0, vmax + 1, minor):
        ang = -90 + 180 * v / vmax
        big = v % major == 0
        dr.line([_pt(GCX, GCY, ang, GR * (0.80 if big else 0.86)), _pt(GCX, GCY, ang, GR * 0.92)], fill=(30, 30, 30), width=3 if big else 1)
        if big:
            dr.text(_pt(GCX, GCY, ang, GR * 0.68), str(v), fill=(20, 20, 20), font=f, anchor="mm")
    unit = major if d == 1 else (minor if d == 2 else 1)
    val = int(rng.integers(0, vmax // unit + 1)) * unit
    ang = -90 + 180 * val / vmax
    dr.line([(GCX, GCY), _pt(GCX, GCY, ang, GR * 0.58)], fill=(20, 20, 20), width=5)
    dr.ellipse([GCX - 7, GCY - 7, GCX + 7, GCY + 7], fill=(20, 20, 20))
    scene = {"kind": "gauge", "value": val, "vmax": vmax, "major": major, "minor": minor, "red": red,
             "render": {"cx": GCX, "cy": GCY, "r": GR}}
    return img, scene


def generate(rng: np.random.Generator, d: int) -> Instance:
    kind = "clock" if rng.random() < 0.5 else "gauge"
    img, scene = (_clock if kind == "clock" else _gauge)(rng, d)
    img = add_noise(img, rng, NOISE[d])
    scene.update({"family": "gauge", "difficulty": d, "size": [W, H]})
    qas = []
    if kind == "clock":
        h, m = scene["h"], scene["m"]
        f = {"h": h, "m": m}
        tol = 1 if d >= 4 else 0
        p = {"t": "time"}
        qas.append(QA("time", "What time does the clock show? Answer as H:MM.", "str", answer(f, p),
                      tolerance=tol, norm="time", params=p))
        if 0 < m <= 55 and (d < 4 or 3 <= m <= 57):
            p = {"t": "to_next_hour"}
            qas.append(QA("to_next_hour", "How many minutes are left until the next full hour?", "int",
                          answer(f, p), tolerance=2 if d >= 4 else 0, params=p))
        if 5 <= m <= 50:
            p = {"t": "hour"}
            qas.append(QA("hour", "Which hour number has the short hand most recently passed?", "int",
                          answer(f, p), params=p))
    else:
        f = {k: scene[k] for k in ("value", "vmax", "major", "minor", "red")}
        p = {"t": "value"}
        qas.append(QA("value", "What value does the needle point to? Answer with a number.", "int",
                      f["value"], tolerance=f["minor"] if d >= 3 else 0, params=p))
        if abs(f["value"] - f["red"]) >= 0.05 * f["vmax"]:
            p = {"t": "in_red"}
            qas.append(QA("in_red", "Is the needle inside the red zone?", "choice", answer(f, p), ["yes", "no"], params=p))
        rem = f["value"] % f["major"]
        if abs(rem - f["major"] / 2) >= 0.15 * f["major"]:
            p = {"t": "nearest_major"}
            qas.append(QA("nearest_major", "Which labelled number on the dial is the needle closest to?", "int",
                          answer(f, p), params=p))
    return Instance(img, scene, qas)


def _ring(sel: np.ndarray, cx, cy, r0, r1):
    """Clusters of selected pixels in an annulus -> list of (mean angle deg clockwise from 12, count)."""
    ys, xs = np.nonzero(sel)
    rr = np.hypot(xs - cx, ys - cy)
    k = (rr >= r0) & (rr <= r1)
    ang = (np.degrees(np.arctan2(xs[k] - cx, cy - ys[k])) + 360) % 360
    hist = np.bincount(np.floor(ang).astype(int) % 360, minlength=360)
    on = np.convolve(np.r_[hist[-3:], hist, hist[:3]] > 0, np.ones(7), "valid") > 0  # bridge 1-bin gaps of thin lines
    if on.all() or not on.any():
        return []
    start = int(np.argmin(on))  # a gap, so clusters don't wrap
    out, cur = [], []
    for i in range(start, start + 361):
        j = i % 360
        if on[j] and i < start + 360:
            cur.append(j)
        elif cur:
            w = hist[cur].astype(float)
            a = np.radians(np.array(cur) + 0.5)
            mean = (math.degrees(math.atan2((np.sin(a) * w).sum(), (np.cos(a) * w).sum())) + 360) % 360
            out.append((mean, int(w.sum())))
            cur = []
    return out


def _ink(arr):
    dark = arr.astype(int).sum(-1) < 200
    return dark | colour_mask(arr, PALETTE["red"], 45) | colour_mask(arr, PALETTE["blue"], 45)


def measure(arr: np.ndarray, scene: dict, mask) -> dict | None:
    r = scene["render"]
    cx, cy, R_ = r["cx"], r["cy"], r["r"]
    if scene["kind"] == "clock":
        ink = _ink(arr)
        mins = [c for c in _ring(ink, cx, cy, 0.55 * R_, 0.66 * R_) if c[1] > 8]
        if len(mins) != 1:
            return None
        am = mins[0][0]
        hrs = [c for c in _ring(ink, cx, cy, 0.22 * R_, 0.38 * R_) if c[1] > 8]
        hrs = [c for c in hrs if min(abs(c[0] - am) % 360, 360 - abs(c[0] - am) % 360) > 6]
        if len(hrs) != 1:
            return None
        m = round(am / 6) % 60
        h = round(((hrs[0][0] - m * 0.5) % 360) / 30) % 12 or 12
        return {"h": h, "m": m}
    dark = arr.astype(int).sum(-1) < 200
    needle = [c for c in _ring(dark, cx, cy, 0.3 * R_, 0.55 * R_) if c[1] > 8]
    if len(needle) != 1:
        return None
    a = (needle[0][0] + 180) % 360 - 180  # -90..90
    vmax = scene["vmax"]
    value = (a + 90) / 180 * vmax
    red = _ring(colour_mask(arr, PALETTE["red"], 45), cx, cy, 0.94 * R_, 0.98 * R_)
    if len(red) != 1:
        return None
    hist_lo = red[0][0]
    # cluster mean is the middle of the band; its start = 2*mean - end(90 deg)
    start = (2 * ((hist_lo + 180) % 360 - 180) - 90 + 90) / 180 * vmax
    return {"value": value, "vmax": vmax, "major": scene["major"], "minor": scene["minor"], "red": start}


def answer(f: dict, p: dict):
    t = p["t"]
    if t == "time":
        return f"{f['h']}:{f['m']:02d}"
    if t == "to_next_hour":
        return 60 - f["m"]
    if t == "hour":
        return f["h"]
    if t == "value":
        return f["value"]
    if t == "in_red":
        return "yes" if f["value"] >= f["red"] else "no"
    if t == "nearest_major":
        return int(round(f["value"] / f["major"]) * f["major"])
    raise KeyError(t)
