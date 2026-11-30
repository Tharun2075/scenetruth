"""hmi_annunciator deep levels d6+: pixel re-derivation, scorer, mutations, determinism, and d1..d5 golden bytes.

d6+ add reasoning load (three panels, cross-panel position/row binding, pop-ups that hide tags but not states);
d1..d5 must stay byte-identical to the images and questions recorded before the change.
"""
import dataclasses
import hashlib

import numpy as np
import pytest

from scenetruth import families as F
from scenetruth.core import Reject, png_bytes, rng_for
from scenetruth.eval.types import Task
from scenetruth.factory import build
from scenetruth.scoring import score

FAM = "hmi_annunciator"

def _pix(png: bytes) -> str:
    """Hash of decoded pixels (stable across zlib builds, e.g. Mac vs Docker)."""
    import io
    from PIL import Image
    from scenetruth.core import pixel_sha256
    return pixel_sha256(Image.open(io.BytesIO(png)))

DEEP = sorted(d for d in F.get(FAM).LEVELS if d >= 6)


def _verified(fam, seed, d):
    """First generated instance whose every QA is re-derived from the pixels (as the factory does)."""
    mod = F.get(fam)
    for attempt in range(30):
        try:
            inst = mod.generate(rng_for(seed, fam, d, attempt), d)
        except Reject:
            continue
        arr = np.asarray(inst.image.convert("RGB"))
        facts = mod.measure(arr, inst.scene, None)
        if facts is None:
            continue
        got = [mod.answer(facts, qa.params) for qa in inst.qas]
        if all(F.agrees(qa, g) for qa, g in zip(inst.qas, got)):
            return mod, inst, got
    pytest.fail(f"{fam} d={d}: no verified instance in 30 attempts")


def _mutants(qa, inst):
    if qa.answer_type == "int":
        step = qa.tolerance + 1
        return [qa.answer + step, qa.answer - step]
    pool = list(qa.choices or []) + [c for q in inst.qas for c in (q.choices or [])] + ["ZZ-999"]
    wrong = [str(c) for c in pool if str(c).lower() != str(qa.answer).lower()]
    return sorted(set(wrong[:max(1, len(qa.choices or []) - 1)]))


def test_levels_contiguous():
    lv = F.levels(FAM)  # the v1 dial; the hard 11..14 are tested in test_hard_levels
    assert lv == list(range(1, len(lv) + 1)) and 8 <= len(lv) <= 10


@pytest.mark.parametrize("d", DEEP)
def test_rederive_score_and_mutations(d):
    mod, inst, got = _verified(FAM, 101, d)
    assert len(inst.qas) >= (1 if d >= 11 else 2) and len({qa.template for qa in inst.qas}) == len(inst.qas)
    for qa, measured in zip(inst.qas, got):
        assert "axes" in qa.params
        bare = {k: v for k, v in qa.params.items() if k != "axes"}
        assert F.agrees(qa, mod.answer(mod.measure(np.asarray(inst.image.convert("RGB")), inst.scene, None), bare))
        t = Task("t", FAM, d, "x.png", qa.question, qa.answer_type, qa.choices, qa.answer,
                 {"tolerance": qa.tolerance, "norm": qa.norm})
        assert score(t, str(qa.answer)), (qa.template, qa.answer)
        muts = _mutants(qa, inst)
        assert muts, qa.template
        for m in muts:
            assert not F.agrees(qa, m), (qa.template, qa.answer, m)
            wrong = dataclasses.replace(qa, answer=m)
            assert not F.agrees(wrong, measured), (qa.template, m, measured)
            assert not score(t, str(m)), (qa.template, m)


def test_deep_templates_appear():
    seen = set()
    for d in DEEP:
        for s in range(4):
            _, inst, _ = _verified(FAM, 300 + s, d)
            seen |= {qa.template for qa in inst.qas}
    assert {"aligned_count", "tag_row_cross", "busiest_panel_state", "exactly_one_lit"} <= seen, seen


@pytest.mark.parametrize("d", [6, DEEP[-1]])
def test_build_is_deterministic(d):
    a, b = build(FAM, 7, 2, d), build(FAM, 7, 2, d)
    assert a.png == b.png and a.task == b.task
    i1 = F.get(FAM).generate(rng_for(5, FAM, 1), d)
    i2 = F.get(FAM).generate(rng_for(5, FAM, 1), d)
    assert png_bytes(i1.image) == png_bytes(i2.image) and i1.qas == i2.qas


# recorded before any deep change: (seed, index, d) -> (png sha256, question sha256[:16], answer)
GOLDEN = {
    (42, 1, 1): ("b6d2cfedd15503b064b7bbd10385855bd0da312e5807408b9e3353b62ce2edb0", "734aab8f22ffcb27", "NORMAL"),
    (42, 33, 3): ("fb5769407521ef5db4d2521be346eff3f3636c7298b8a750741622b79ef46052", "6a326112d93af3a2", "ST-162A"),
    (42, 75, 5): ("659fc57fa8ded9fe7d3736f6fedb1939966443ea5cfd89599adb6d39976a6b83", "d6c1b3b3e8b89189", "WARN"),
}


@pytest.mark.parametrize("key", sorted(GOLDEN))
def test_d1_to_d5_golden(key):
    seed, i, d = key
    b = build(FAM, seed, i, d)
    png, q, ans = GOLDEN[key]
    assert _pix(b.png) == png
    assert hashlib.sha256(b.task.question.encode()).hexdigest()[:16] == q
    assert str(b.task.answer) == ans
