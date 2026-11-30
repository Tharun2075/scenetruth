"""hmi_shift_diff deep levels d6..d8: pixel re-derivation, scorer, mutations, determinism, and d1..d5 golden bytes.

d6..d8 add reasoning load (measured load in amps, reordered SHIFT B, near-threshold load rises, argmax and
negation questions, a feeder shown in one shift only with look-alike tags); d1..d5 must stay byte-identical.
"""
import dataclasses
import hashlib

import numpy as np
import pytest

from scenetruth import families as F
from scenetruth.core import Reject, png_bytes, rng_for
from scenetruth.eval.types import Task
from scenetruth.factory import build
from scenetruth.scoring import parse_time, score

FAM = "hmi_shift_diff"

def _pix(png: bytes) -> str:
    """Hash of decoded pixels (stable across zlib builds, e.g. Mac vs Docker)."""
    import io
    from PIL import Image
    from scenetruth.core import pixel_sha256
    return pixel_sha256(Image.open(io.BytesIO(png)))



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
        step = qa.tolerance + 1  # one tick past the scorer's own band (it accepts +-tolerance)
        return [qa.answer + step, qa.answer - step]
    if qa.norm == "time":
        m = (parse_time(str(qa.answer)) + 90) % 1440
        return [f"{m // 60:02d}:{m % 60:02d}"]
    # choices first; a one-option question falls back to other tags on the screen, then a made-up tag
    pool = list(qa.choices or []) + [c for q in inst.qas for c in (q.choices or [])] + ["XV-999"]
    wrong = [str(c) for c in pool if str(c).lower() != str(qa.answer).lower()]
    return sorted(set(wrong[:max(1, len(qa.choices or []) - 1)]))


def test_levels_cover_1_to_8():
    assert F.levels(FAM) == list(range(1, 9))


@pytest.mark.parametrize("d", [6, 7, 8])
def test_rederive_score_and_mutations(d):
    mod, inst, got = _verified(FAM, 101, d)
    assert len(inst.qas) >= (1 if d >= 11 else 2) and len({qa.template for qa in inst.qas}) == len(inst.qas)
    assert "state_in_b" not in {qa.template for qa in inst.qas}  # no single-lookup question at d>=6
    for qa, measured in zip(inst.qas, got):
        assert "axes" in qa.params
        bare = {k: v for k, v in qa.params.items() if k != "axes"}
        assert F.agrees(qa, mod.answer(mod.measure(np.asarray(inst.image.convert("RGB")), inst.scene, None), bare))
        assert F.agrees(qa, qa.answer)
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
    for d in (6, 7, 8):
        for s in range(10):
            _, inst, _ = _verified(FAM, 300 + s, d)
            seen |= {qa.template for qa in inst.qas}
    assert {"load_rose_over", "load_fell_count", "largest_load_change", "not_changed_state",
            "largest_load_rise", "changed_state_both", "added_feeder", "removed_feeder"} <= seen, seen


@pytest.mark.parametrize("d", [6, 8])
def test_build_is_deterministic(d):
    a, b = build(FAM, 7, 2, d), build(FAM, 7, 2, d)
    assert a.png == b.png and a.task == b.task
    i1 = F.get(FAM).generate(rng_for(5, FAM, 1), d)
    i2 = F.get(FAM).generate(rng_for(5, FAM, 1), d)
    assert png_bytes(i1.image) == png_bytes(i2.image) and i1.qas == i2.qas


# recorded before the d6..d8 change: (seed, index, d) -> (png sha256, question sha256[:16], answer)
GOLDEN = {
    (42, 1, 1): ("9f4cc76def2c4f76bafb2585a0c4fe3e4ae3dd58e57be2db2a7eac9e74c664a3", "d3b8a076ea228205", "CB-563"),
    (42, 33, 3): ("27ce3d90993d304ab4f1d528a5ccf8e1179a72c7aa238bc986b07c48d31b4d43", "155a45e2d331cd54", "CB-113"),
    (42, 75, 5): ("d8b1a9188c71cfa01c0311984f7030d6bd4a88d9a89534d93e86c80c7f396c68", "7129074d28979c1f", "CLOSED"),
}



@pytest.mark.parametrize("key", sorted(GOLDEN))
def test_d1_to_d5_golden(key):
    seed, i, d = key
    b = build(FAM, seed, i, d)
    png, q, ans = GOLDEN[key]
    assert _pix(b.png) == png
    assert hashlib.sha256(b.task.question.encode()).hexdigest()[:16] == q
    assert str(b.task.answer) == ans


@pytest.mark.parametrize("d", [6, 7, 8])
def test_remake_rate(d):
    att = [build(FAM, 42, i, d).attempt for i in range(40)]
    assert np.mean(att) <= 3, att


def test_one_shift_only_tag_is_not_a_state_change():
    mod, inst, _ = _verified(FAM, 101, 8)
    a = {r[0] for r in inst.scene["A"]}
    b = {r[0] for r in inst.scene["B"]}
    assert len(a - b) == 1 and len(b - a) == 1
    assert mod.answer(inst.scene, {"q": "changed_both"}) == sum(
        1 for r in inst.scene["A"] for s in inst.scene["B"] if r[0] == s[0] and r[1] != s[1])
