"""Manifest integrity tests T8 a-f."""
import json
import threading

import pytest

from scenetruth.factory import make_run
from scenetruth.store import StaleWrite, Store


@pytest.fixture()
def run(tmp_path):
    make_run(tmp_path / "r", 5, 8, log=None)
    return tmp_path / "r"


def _store(run):
    return Store(run / "manifest.sqlite")


def _tid(run, k=0):
    return [r["task"].task_id for r in _store(run).served_tasks()][k]


def _parallel(*fns):
    gate, out = threading.Barrier(len(fns)), [None] * len(fns)

    def go(i, f):
        gate.wait()
        out[i] = f()
    ts = [threading.Thread(target=go, args=(i, f)) for i, f in enumerate(fns)]
    [t.start() for t in ts]
    [t.join() for t in ts]
    return out


def test_t8a_stale_write_rejected_then_reapplied(run):
    s, tid = _store(run), _tid(run)
    s.patch(tid, "note", "first")
    s.patch(tid, "note", "second")
    v = s.get_task_row(tid)["version"]           # writer A reads v3
    assert v == 3
    _store(run).set_field(tid, "note", "other writer", v)  # writer B lands v4
    with pytest.raises(StaleWrite):
        s.set_field(tid, "note", "A's edit", v)
    row = s.get_task_row(tid)                    # A re-reads ...
    assert row["version"] == 4 and row["note"] == "other writer"
    assert s.set_field(tid, "note", "A's edit", row["version"]) == 5   # ... and re-applies on v4
    assert s.get_task_row(tid)["note"] == "A's edit"


def test_t8b_concurrent_field_writes_both_land(run):
    tid = _tid(run)
    _parallel(lambda: _store(run).patch(tid, "note", "reviewed"),
              lambda: _store(run).patch(tid, "difficulty", 5))
    s = _store(run)
    row = s.get_task_row(tid)
    assert row["note"] == "reviewed" and row["difficulty"] == 5 and row["version"] == 3
    audit = s.audit(tid)
    assert len(audit) == 2 and {a["field"] for a in audit} == {"note", "difficulty"}


def test_t8c_params_edit_marks_stale_and_regenerates_in_order(run):
    s, tid = _store(run), _tid(run)
    before = s.get_task_row(tid)
    s.edit_params(tid, {"difficulty": 1 + before["difficulty"] % 5})
    sc = s.scene_row(tid)
    assert (sc["image_state"], sc["answer_state"]) == ("stale", "stale")
    assert tid not in [r["task"].task_id for r in s.served_tasks()]
    s.export_jsonl(run / "tasks.jsonl")
    assert tid not in (run / "tasks.jsonl").read_text()
    # the answer may not be regenerated before the image
    from scenetruth.factory import build
    p = sc["params"]
    with pytest.raises(RuntimeError):
        s.regenerate_answer(tid, build(p["family"], p["seed"], p["index"], p["difficulty"]))
    b = s.regenerate_image(tid, run)
    sc = s.scene_row(tid)
    assert (sc["image_state"], sc["answer_state"]) == ("fresh", "stale")
    assert tid not in [r["task"].task_id for r in s.served_tasks()]
    s.regenerate_answer(tid, b)
    served = {r["task"].task_id: r["task"] for r in s.served_tasks()}
    assert served[tid].difficulty == p["difficulty"]
    assert served[tid].meta["png_sha256"] != before["meta"]["png_sha256"]
    assert [j["op"] for j in s.journal() if j["entity_id"] == tid] == ["regenerate_image", "regenerate_answer"]
    from scenetruth.factory import verify_run
    s.export_jsonl(run / "tasks.jsonl")
    r = verify_run(run)
    assert not r["bad"] and r["ok"] == 8


def test_t8d_one_claim_wins_no_duplicate_evals(run):
    tid = _tid(run)
    wins = _parallel(lambda: _store(run).claim(tid, "m1", "w1"), lambda: _store(run).claim(tid, "m1", "w2"))
    assert sorted(wins) == [False, True]
    winner = "w1" if wins[0] else "w2"
    loser = "w2" if wins[0] else "w1"
    wrote = _parallel(lambda: _store(run).record_eval(tid, "m1", winner, "7", True),
                      lambda: _store(run).record_eval(tid, "m1", winner, "7", True),
                      lambda: _store(run).record_eval(tid, "m1", loser, "8", False))
    assert sorted(wrote) == [False, False, True]
    assert len(_store(run).evals(tid)) == 1
    assert _store(run).claim(tid, "m2", "w2")     # another model is a separate claim


def test_t8e_delete_removes_only_its_rows_and_journals(run):
    s = _store(run)
    a, b = _tid(run, 0), _tid(run, 1)
    for t in (a, b):
        s.claim(t, "m", "w")
        s.record_eval(t, "m", "w", "x", False)
    eid = s.evals(a)[0]["eval_id"]
    detail = s.delete_scene(a)
    with pytest.raises(KeyError):
        s.get_task_row(a)
    assert s.evals(a) == [] and len(s.evals(b)) == 1 and s.get_task_row(b)
    assert len(s.served_tasks()) == 7
    j = s.journal("delete_scene")[-1]["detail"]
    assert j == detail and j["task_ids"] == [a] and j["eval_ids"] == [eid] and j["claims"] == [[a, "m"]]


def test_t8f_hand_edit_is_quarantined_not_overwritten(run):
    s, path = _store(run), run / "tasks.jsonl"
    assert s.check_export(path) == "ok"
    lines = path.read_text().splitlines()
    row = json.loads(lines[0])
    row["answer"] = "hand edited"
    edited = "\n".join([json.dumps(row)] + lines[1:]) + "\n"
    path.write_text(edited)
    assert s.check_export(path) == "edited"
    s.export_jsonl(path)
    q = s.quarantined()
    assert len(q) == 1 and q[0]["content"].decode() == edited
    from pathlib import Path
    assert Path(q[0]["moved_to"]).read_text() == edited          # the edit is kept byte-for-byte
    assert s.check_export(path) == "ok" and "hand edited" not in path.read_text()
    assert s.journal("quarantine")
