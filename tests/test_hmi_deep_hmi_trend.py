"""hmi_trend deep levels d6..d8: pixel re-derivation, scorer and mutations; d1..5 output frozen."""
import dataclasses
import hashlib

import numpy as np
import pytest

from scenetruth import families as F
from scenetruth.core import Reject, png_bytes, rng_for
from scenetruth.eval.types import Task
from scenetruth.factory import build
from scenetruth.scoring import parse_time, score

FAM = "hmi_trend"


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
    assert sorted(F.get(FAM).LEVELS) == list(range(1, 9))
    assert F.max_difficulty(FAM) == 8


@pytest.mark.parametrize("d", [6, 8])
def test_deep_build_is_deterministic(d):
    a, b = build(FAM, 7, 2, d), build(FAM, 7, 2, d)
    assert a.png == b.png and a.task == b.task
    for attempt in range(30):  # first attempt the generator accepts, generated twice
        try:
            i1 = F.get(FAM).generate(rng_for(5, FAM, d, attempt), d)
        except Reject:
            continue
        i2 = F.get(FAM).generate(rng_for(5, FAM, d, attempt), d)
        assert png_bytes(i1.image) == png_bytes(i2.image) and i1.qas == i2.qas
        return
    pytest.fail("no accepted attempt")


@pytest.mark.parametrize("seed,d,sha", [
    (0, 1, "db5619618ac89467fecc571596390220e9c45fbdc95c0d4995a6f9ce18e76241"),
    (3, 3, "ba67dbb98bfb7c107f891a0c1ed9dac1b6a27d78e84410743081c0e254d70a22"),
    (7, 5, "3d3db32ab6ca98dc6668b103d418e6e91d0330a060792c7ea11bd652576da0ae"),
])
def test_d1_to_d5_golden(seed, d, sha):
    assert hashlib.sha256(build(FAM, 42, seed * 10 + d, d).png).hexdigest() == sha


@pytest.mark.parametrize("d", [6, 7, 8])
def test_deep_builds_never_raise(d):
    for i in range(10):
        assert build(FAM, 42, i, d).attempt <= 10


@pytest.mark.parametrize("d", [6, 7, 8])
@pytest.mark.parametrize("seed", [101, 202, 303])
def test_rederive_score_and_mutations(seed, d):
    mod, inst, got = _verified(FAM, seed, d)
    assert len(inst.qas) >= 2 and len({qa.template for qa in inst.qas}) == len(inst.qas)
    for qa, measured in zip(inst.qas, got):
        assert "axes" in qa.params
        # answer() must not depend on the axes metadata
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
