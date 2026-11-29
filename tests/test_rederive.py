"""Every kept task must re-derive from PNG pixels; >= 200 tasks per family across difficulties 1-5."""
import io

import numpy as np
import pytest
from PIL import Image

from scenetruth import families as F
from scenetruth.core import ALL_FAMILIES, QA
from scenetruth.factory import build, decode
from scenetruth.scoring import score

N = 200


@pytest.mark.parametrize("family", ALL_FAMILIES)
def test_rederivation_agrees(family):
    mod = F.get(family)
    templates, failures = set(), []
    for i in range(N):
        b = build(family, 2026, i, 1 + i % 5)
        t = b.task
        mask = None if b.mask_png is None else np.asarray(Image.open(io.BytesIO(b.mask_png)))
        facts = mod.measure(decode(b.png), b.scene, mask)
        qa = QA(t.meta["template"], t.question, t.answer_type, t.answer, t.choices, t.meta["tolerance"],
                t.meta["norm"], t.meta["params"])
        if facts is None or not F.agrees(qa, mod.answer(facts, qa.params)) or not score(t, str(t.answer)):
            failures.append(t.task_id)
        templates.add(t.meta["template"])
    assert not failures, failures[:5]
    assert len(templates) >= 3, templates
