"""The independent HMI pixel checkers (scripts/hmi_audit) agree with the generator on a fresh run, never
disagree, and reject a corrupted answer."""
import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import audit_hmi  # noqa: E402
from hmi_audit import core  # noqa: E402

FAMS = ["hmi_trend", "hmi_alarm_log", "hmi_shift_diff", "hmi_pid_count", "hmi_gauge", "hmi_lcd", "hmi_annunciator"]


@pytest.fixture(scope="module")
def verdicts(tmp_path_factory):
    from scenetruth.factory import make_run
    run = tmp_path_factory.mktemp("hmiaudit") / "t"
    make_run(run, 7, 120, FAMS, log=lambda *a, **k: None)
    rows = []
    for line in open(run / "tasks.jsonl"):
        t = json.loads(line)
        mine, v, info = audit_hmi.check_task(run, t)
        rows.append((t, mine, v, info))
    return rows


def wrong(t, mine=None):
    """A key outside the tolerance of both the true answer and the checker's own (agreeing) reading."""
    ans, tol = t["answer"], t["meta"].get("tolerance") or 0
    if isinstance(ans, bool):
        return None
    if isinstance(ans, int):
        top = max(ans, mine) if isinstance(mine, (int, float)) and not isinstance(mine, bool) else ans
        return int(top + tol) + 1
    others = [c for c in (t.get("choices") or []) if str(c).lower() != str(ans).lower()]
    return others[0] if others else None


@pytest.mark.parametrize("fam", FAMS)
def test_checker_answers_and_never_disagrees(verdicts, fam):
    mine = [(t, v) for t, _, v, _ in verdicts if t["family"] == fam]
    assert not [t["task_id"] for t, v in mine if v == "DISAGREE"]
    assert sum(v == "AGREE" for _, v in mine) >= 6, fam


def test_checker_rejects_corrupted_answers(verdicts):
    n = 0
    for t, m, v, _ in verdicts:
        w = wrong(t, m) if v == "AGREE" else None
        if w is None:
            continue
        n += 1
        assert not core.agrees(dict(t, answer=w), m), (t["task_id"], w, m)
    assert n >= 20


def test_registry_lists_new_checkers():
    from hmi_audit import CHECKERS
    assert set(FAMS) <= set(CHECKERS)


DEEP = {"hmi_shift_diff": (6, 7, 8), "hmi_alarm_log": (5, 7, 9), "hmi_annunciator": (6, 7, 8)}  # B19 deep readers: (family, difficulties) each run on its own
# B20 paths at the difficulties that reach them: gauge degraded faces + joint scale labels, trend slot legend,
# lcd well shift search, annunciator deep-row split/refill, alarm_log light-theme tag length + stem lookup
DEEP.update({"hmi_gauge": (7, 8, 9), "hmi_trend": (6, 8, 9), "hmi_lcd": (7, 8, 9), "hmi_annunciator": (6, 8, 9),
             "hmi_alarm_log": (5, 8, 9)})


@pytest.mark.parametrize("fam", sorted(DEEP))
def test_deep_reader_agrees_and_rejects_corrupted(tmp_path, fam):
    from scenetruth.factory import make_run
    rows = []
    for d in DEEP[fam]:
        run = tmp_path / f"d{d}"
        make_run(run, 19, 4, [fam], difficulty=d, log=lambda *a, **k: None)
        for line in open(run / "tasks.jsonl"):
            t = json.loads(line)
            mine, v, _ = audit_hmi.check_task(run, t)
            rows.append((t, mine, v))
    assert not [t["task_id"] for t, _, v in rows if v == "DISAGREE"]
    agree = [(t, m) for t, m, v in rows if v == "AGREE"]
    assert len(agree) >= 6, (fam, len(agree))
    bad = [(t, wrong(t, m), m) for t, m in agree if wrong(t, m) is not None]
    assert len(bad) >= 6
    assert not [t["task_id"] for t, w, m in bad if core.agrees(dict(t, answer=w), m)]
