"""hmi_pid_count deep levels d6..d8: pixel re-derivation, scorer, mutations, determinism, and d1..d5 golden bytes.

d6..d8 add reasoning load (more crossovers, hop-over crossovers, stacked junctions, min-valves-to-open and
isolation questions); d1..d5 must stay byte-identical to the images and questions recorded before the change.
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

FAM = "hmi_pid_count"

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


def test_levels_cover_1_to_10():
    assert sorted(F.get(FAM).LEVELS) == list(range(1, 11))


@pytest.mark.parametrize("d", [6, 7, 8, 9, 10])
def test_rederive_score_and_mutations(d):
    mod, inst, got = _verified(FAM, 101, d)
    assert len(inst.qas) >= 2 and len({qa.template for qa in inst.qas}) == len(inst.qas)
    assert "valve_state" not in {qa.template for qa in inst.qas}  # no single-lookup question at d>=6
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
        for s in range(4):
            _, inst, _ = _verified(FAM, 300 + s, d)
            seen |= {qa.template for qa in inst.qas}
    assert {"min_valves_to_open", "vessels_lost_if_closed", "reachable_count", "restore_flow"} <= seen, seen


def test_d9_d10_templates_appear():
    seen = set()
    for d in (9, 10):
        for s in range(4):
            _, inst, _ = _verified(FAM, 300 + s, d)
            seen |= {qa.template for qa in inst.qas}
    assert {"vessels_lost_if_two_closed", "open_valves_cut_off", "fed_despite_blocked_line"} <= seen, seen


@pytest.mark.parametrize("d", [6, 8, 10])
def test_build_is_deterministic(d):
    a, b = build(FAM, 7, 2, d), build(FAM, 7, 2, d)
    assert a.png == b.png and a.task == b.task
    i1 = F.get(FAM).generate(rng_for(5, FAM, 1), d)
    i2 = F.get(FAM).generate(rng_for(5, FAM, 1), d)
    assert png_bytes(i1.image) == png_bytes(i2.image) and i1.qas == i2.qas


# recorded before the d6..d8 change: (seed, index, d) -> (png sha256, question sha256[:16], answer)
GOLDEN = {
    (42, 1, 1): ("bd9ccc262a0488cce37a7550759c50b8591977cfa7ef994d900e00a9bc67d7bb", "1aa4835152b3911d", "1"),
    (42, 33, 3): ("3d1d063e70b6f5bb8b3cec7ed38bd59c950e53e3c6ef46d0c75dd5ec6f4f770b", "543afac0cabd2755", "OPEN"),
    (42, 75, 5): ("4291b8fd9ba82b082e9e2f4bee05a9a7bbea49fec9dddad77f47ab5ffe5b22e4", "4366499c3e7875da", "XV-199A"),
}


@pytest.mark.parametrize("key", sorted(GOLDEN))
def test_d1_to_d5_golden(key):
    seed, i, d = key
    b = build(FAM, seed, i, d)
    png, q, ans = GOLDEN[key]
    assert _pix(b.png) == png
    assert hashlib.sha256(b.task.question.encode()).hexdigest()[:16] == q
    assert str(b.task.answer) == ans
