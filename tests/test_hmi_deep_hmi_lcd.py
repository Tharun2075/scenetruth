"""hmi_lcd deep levels d6..d10: pixel re-derivation, scorer acceptance, mutations, determinism, and
golden PNG hashes (re-taken after the bold bar-segment digits; d8/d10 pin the reasoning templates)."""
import dataclasses
import hashlib

import numpy as np
import pytest

from scenetruth import families as F
from scenetruth.core import Reject, png_bytes, rng_for
from scenetruth.eval.types import Task
from scenetruth.factory import build
from scenetruth.scoring import parse_time, score

FAM = "hmi_lcd"
GOLDEN = [  # (index, d, sha256 of build(FAM, 42, index, d).png)
    (1, 1, "687c672156ef8768fb6d447ce1e7fcb39997f86cef0a18d25f3c76892ea0b4a6"),
    (33, 3, "a6e22beedefa83cb17920aaecf807440ec7da7b118b3e6500033fe3fa070c9cd"),
    (75, 5, "174a3299a52ed62d09cb4f8dea07e7e5e5c649ce2c39a1e2c0208394a2ac81bb"),
    (7, 8, "91751435b01b34d13d9dda6e3009e801a451016b467ead04cbac17066eaceeed"),
    (9, 10, "bb68ee52741e68b5df23e7e38b669f6c3342a80dfb770bf6b7c8ca0626f46192"),
]
DEEP = [6, 7, 8, 9, 10]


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
    pool = list(qa.choices or []) + [c for q in inst.qas for c in (q.choices or [])] + ["XV-999"]
    wrong = [str(c) for c in pool if str(c).lower() != str(qa.answer).lower()]
    return sorted(set(wrong[:max(1, len(qa.choices or []) - 1)]))


@pytest.mark.parametrize("d", DEEP)
def test_rederive_score_and_mutations(d):
    mod, inst, got = _verified(FAM, 101, d)
    assert len(inst.qas) >= 2 and len({qa.template for qa in inst.qas}) == len(inst.qas)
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


@pytest.mark.parametrize("d", DEEP)
def test_deep_is_deterministic(d):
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


def test_levels_cover_1_to_10():
    assert set(F.get(FAM).LEVELS) >= set(range(1, 11))


@pytest.mark.parametrize("index,d,sha", GOLDEN)
def test_golden_png(index, d, sha):
    assert hashlib.sha256(build(FAM, 42, index, d).png).hexdigest() == sha
