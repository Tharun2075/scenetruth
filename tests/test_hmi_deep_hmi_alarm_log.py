"""hmi_alarm_log deep levels d6..d10: pixel re-derivation, scorer acceptance, mutations, determinism, and
d1..d5 output unchanged (golden PNG hashes taken before the deep levels were added)."""
import dataclasses
import hashlib

import numpy as np
import pytest

from scenetruth import families as F
from scenetruth.core import Reject, png_bytes, rng_for
from scenetruth.eval.types import Task
from scenetruth.factory import build
from scenetruth.scoring import parse_time, score

FAM = "hmi_alarm_log"

def _pix(png: bytes) -> str:
    """Hash of decoded pixels (stable across zlib builds, e.g. Mac vs Docker)."""
    import io
    from PIL import Image
    from scenetruth.core import pixel_sha256
    return pixel_sha256(Image.open(io.BytesIO(png)))

GOLDEN = [  # (index, d, pixel_sha256 of build(FAM, 42, index, d).png)
    (1, 1, "7818300c78d32ed29107e8987034aa8e70d6268cdd2e7748d4e7f8e88781be8d"),
    (33, 3, "dfee1aa20f6b66653215f2dad94081b5dfb3213bb22c9c3809ba373116c102df"),
    (75, 5, "5c8729ee72427ff56113c2c59bf3bc0784d3d87755cad177794e3053cadbf1cc"),
]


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


@pytest.mark.parametrize("d", [6, 7, 8, 9, 10])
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


@pytest.mark.parametrize("d", [6, 7, 8, 9, 10])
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
    assert sorted(F.get(FAM).LEVELS) == list(range(1, 11))


@pytest.mark.parametrize("index,d,sha", GOLDEN)
def test_d1_to_d5_unchanged(index, d, sha):
    assert _pix(build(FAM, 42, index, d).png) == sha


@pytest.mark.parametrize("d", [6, 7, 8, 9, 10])
def test_deep_builds_never_raise_and_remake_cheap(d):
    att = [build(FAM, 42, i, d).attempt + 1 for i in range(12)]
    assert sum(att) / len(att) <= 3


def test_every_deep_template_is_reached():
    want = {"unack_nth_value", "count_pri_between", "max_value_unack", "count_before_high", "value_diff",
            "nth_high_after", "kth_oldest", "largest_gap"}
    got = {qa.template for d in range(6, 11) for s in range(4) for qa in _verified(FAM, 500 + s, d)[1].qas}
    assert want <= got, want - got
