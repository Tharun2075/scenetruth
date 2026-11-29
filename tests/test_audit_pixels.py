"""The independent pixel checker (scripts/audit_pixels.py) agrees with the generator and is not lenient."""
import json
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import audit_pixels as AP  # noqa: E402


@pytest.fixture(scope="module")
def checked(tmp_path_factory):
    out = tmp_path_factory.mktemp("audit")
    subprocess.run([sys.executable, "-m", "scenetruth.cli", "make", "--seed", "3", "--n", "120",
                    "--out", str(out), "--run", "t"], check=True, cwd=ROOT, capture_output=True)
    run = out / "t"
    rows = []
    for line in open(run / "tasks.jsonl"):
        t = json.loads(line)
        mine, method, _ = AP.check(AP.load(run / t["image_path"]), t)
        rows.append((t, mine, method))
    return rows


def mutate(t):
    """A wrong answer the checker must reject, or None when no clear wrong answer exists."""
    ans, tol = t["answer"], t["meta"].get("tolerance") or 0
    if t["answer_type"] == "int":
        return ans + tol + 1
    if t["meta"]["params"]["t"] == "time":
        h, m = map(int, str(ans).split(":"))
        return f"{(h % 12) + 1}:{(m + 30) % 60:02d}"
    others = [c for c in (t.get("choices") or []) if str(c).lower() != str(ans).lower()]
    return others[0] if others else None


def test_checker_agrees_with_generator(checked):
    px = [(t, m) for t, m, method in checked if method == "pixel"]
    assert len(px) >= 80
    bad = [(t["task_id"], t["answer"], m) for t, m in px if not AP.agrees(t["answer"], m, t)]
    assert not bad, bad


def test_checker_flags_corrupted_answers(checked):
    n = 0
    for t, m, method in checked:
        if method != "pixel":
            continue
        wrong = mutate(t)
        if wrong is None:
            continue
        n += 1
        assert not AP.agrees(wrong, m, t), (t["task_id"], wrong, m)
    assert n >= 60


def test_text_family_has_no_pixel_method(checked):
    assert all(method == "none" for t, _, method in checked if t["family"] == "text")
