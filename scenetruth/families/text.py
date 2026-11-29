"""Text in scene: words written inside coloured frames; lookalike words (shared first letter) at d>=3.

Re-derivation: each palette-coloured frame is found from pixels, the dark ink inside it is cropped and
matched against bitmap renderings of the WHOLE word list (unique near-exact match required).
"""
from __future__ import annotations

import numpy as np
from PIL import ImageDraw

from ..core import BACKGROUND, PALETTE, QA, Instance, Reject, add_noise, blank, options, pick, words
from ._glyphs import draw_text, ink, match, text_size
from ._shapes import colour_components

W, H = 420, 320
K = {1: 3, 2: 4, 3: 5, 4: 6, 5: 8}
SIZE = {1: 22, 2: 22, 3: 18, 4: 14, 5: 14}
NOISE = {1: 0, 2: 0, 3: 3, 4: 5, 5: 7}
PAD, BORDER, GAP, MARGIN = 10, 4, 12, 10


def _choose_words(rng, d: int) -> list[str]:
    pool = words()
    out: list[str] = [pick(rng, pool)]
    while len(out) < K[d]:
        if d >= 3 and rng.random() < 0.4:  # lookalike: same first letter as a word already shown
            first = pick(rng, out)[0]
            alts = [w for w in pool if w[0] == first and w not in out]
            if alts:
                out.append(pick(rng, alts))
                continue
        w = pick(rng, pool)
        if w not in out:
            out.append(w)
    return out


def _layout(rng, sizes: list[tuple[int, int]]) -> list[tuple[int, int]]:
    rects: list[tuple[int, int, int, int]] = []
    for w, h in sizes:
        for _ in range(400):
            x = int(rng.integers(MARGIN, W - MARGIN - w))
            y = int(rng.integers(MARGIN, H - MARGIN - h))
            if all(x + w + GAP <= a or a + c + GAP <= x or y + h + GAP <= b or b + e + GAP <= y
                   for a, b, c, e in rects):
                rects.append((x, y, w, h))
                break
        else:
            raise Reject("text layout failed")
    return [(r[0], r[1]) for r in rects]


def generate(rng: np.random.Generator, d: int) -> Instance:
    ws = _choose_words(rng, d)
    colors = pick(rng, list(PALETTE), len(ws))
    size = SIZE[d]
    boxes = [(text_size(w, size)[0] + 2 * PAD, text_size(w, size)[1] + 2 * PAD) for w in ws]
    pos = _layout(rng, boxes)
    img = blank(W, H)
    dr = ImageDraw.Draw(img)
    items = []
    for w, c, (x, y), (bw, bh) in zip(ws, colors, pos, boxes):
        dr.rectangle([x, y, x + bw - 1, y + bh - 1], fill=PALETTE[c])
        dr.rectangle([x + BORDER, y + BORDER, x + bw - 1 - BORDER, y + bh - 1 - BORDER], fill=BACKGROUND)
        draw_text(dr, (x + PAD, y + PAD), w, size)
        items.append({"word": w, "color": c, "x": x, "y": y, "w": bw, "h": bh})
    img = add_noise(img, rng, NOISE[d])
    scene = {"family": "text", "difficulty": d, "size": [W, H], "items": items,
             "render": {"font_size": size, "border": BORDER}}
    facts = [(i["color"], i["word"], i["y"]) for i in items]
    qas = []
    it = pick(rng, items)
    p = {"t": "word_in", "color": it["color"]}
    qas.append(QA("word_in", f"What word is written inside the {it['color']} frame?", "str", answer(facts, p), params=p))
    it = pick(rng, items)
    p = {"t": "colour_of_word", "word": it["word"]}
    qas.append(QA("colour_of_word", f"What colour is the frame around the word '{it['word']}'?", "choice",
                  answer(facts, p), options(rng, it["color"], list(PALETTE)), params=p))
    firsts = sorted({w[0] for w in ws})
    letter = pick(rng, firsts) if rng.random() < 0.85 else pick(rng, [ch for ch in "abcdefghiklmnoprstw" if ch not in firsts])
    p = {"t": "count_letter", "letter": letter}
    qas.append(QA("count_letter", f"How many of the words start with the letter '{letter.upper()}'?", "int",
                  answer(facts, p), params=p))
    tops = sorted(i["y"] for i in items)
    if tops[1] - tops[0] >= 20:
        p = {"t": "topmost"}
        qas.append(QA("topmost", "Which word is closest to the top of the image?", "str", answer(facts, p), params=p))
    return Instance(img, scene, qas)


def measure(arr: np.ndarray, scene: dict, mask) -> list | None:
    size, b = scene["render"]["font_size"], scene["render"]["border"]
    out = []
    for color, comps in colour_components(arr, min_area=80).items():
        if len(comps) > 1:
            return None
        for c in comps:
            x0, y0, x1, y1 = c["bbox"]
            w = match(ink(arr, (x0 + b + 1, y0 + b + 1, x1 - b - 1, y1 - b - 1)), words(), size)
            if w is None:
                return None
            out.append((color, w, y0))
    return out


def answer(f: list, p: dict):
    t = p["t"]
    if t == "word_in":
        hits = [w for c, w, _ in f if c == p["color"]]
        return hits[0] if len(hits) == 1 else None
    if t == "colour_of_word":
        hits = [c for c, w, _ in f if w == p["word"]]
        return hits[0] if len(hits) == 1 else None
    if t == "count_letter":
        return sum(w.startswith(p["letter"]) for _, w, _ in f)
    if t == "topmost":
        return min(f, key=lambda r: r[2])[1]
    raise KeyError(t)
