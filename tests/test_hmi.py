"""HMI families: determinism, pixel re-derivation per template, scorer acceptance and answer mutations.

A mutation is the smallest wrong answer an operator could give: one tick / count off for numbers, a
different tag or breaker from the offered choices, a time 90 minutes away. agrees() must refuse each one.
"""
import dataclasses

import numpy as np
import pytest

from scenetruth import families as F
from scenetruth.core import FAMILIES, HMI_FAMILIES, Reject, png_bytes, rng_for
from scenetruth.eval.types import Task
from scenetruth.factory import build
from scenetruth.scoring import parse_time, score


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


def test_families_are_the_hmi_modules():
    assert FAMILIES == list(HMI_FAMILIES) and len(FAMILIES) == 7
    assert all(f.startswith("hmi_") for f in FAMILIES)


@pytest.mark.parametrize("fam", HMI_FAMILIES)
def test_build_is_deterministic(fam):
    a, b = build(fam, 7, 2, 3), build(fam, 7, 2, 3)
    assert a.png == b.png and a.task == b.task
    i1 = F.get(fam).generate(rng_for(5, fam, 1), 4)
    i2 = F.get(fam).generate(rng_for(5, fam, 1), 4)
    assert png_bytes(i1.image) == png_bytes(i2.image) and i1.qas == i2.qas


@pytest.mark.parametrize("d", [1, 3, 5])
@pytest.mark.parametrize("fam", HMI_FAMILIES)
def test_rederive_score_and_mutations(fam, d):
    mod, inst, got = _verified(fam, 101, d)
    assert len(inst.qas) >= 2 and len({qa.template for qa in inst.qas}) == len(inst.qas)
    for qa, measured in zip(inst.qas, got):
        assert "axes" in qa.params
        # answer() must not depend on the axes metadata
        bare = {k: v for k, v in qa.params.items() if k != "axes"}
        assert F.agrees(qa, mod.answer(mod.measure(np.asarray(inst.image.convert("RGB")), inst.scene, None), bare))
        assert F.agrees(qa, qa.answer)
        t = Task("t", fam, d, "x.png", qa.question, qa.answer_type, qa.choices, qa.answer,
                 {"tolerance": qa.tolerance, "norm": qa.norm})
        assert score(t, str(qa.answer)), (qa.template, qa.answer)
        muts = _mutants(qa, inst)
        assert muts, qa.template
        for m in muts:
            assert not F.agrees(qa, m), (qa.template, qa.answer, m)
            wrong = dataclasses.replace(qa, answer=m)
            assert not F.agrees(wrong, measured), (qa.template, m, measured)
            assert not score(t, str(m)), (qa.template, m)


@pytest.mark.parametrize("fam", HMI_FAMILIES)
def test_every_template_appears(fam):
    seen = set()
    for d in range(1, 6):
        for s in range(4):
            _, inst, _ = _verified(fam, 300 + s, d)
            seen |= {qa.template for qa in inst.qas}
    assert len(seen) >= 3, seen


def test_legacy_families_still_load():
    from scenetruth.core import LEGACY_FAMILIES
    for f in LEGACY_FAMILIES:
        mod = F.get(f)
        assert callable(mod.generate) and callable(mod.measure) and callable(mod.answer)
