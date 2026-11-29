import json
import shutil
import sqlite3
from pathlib import Path

import pytest

from scenetruth.eval import fixtures
from scenetruth.eval.adapters import ModelSkipped, OracleAdapter, RandomBaseline
from scenetruth.eval.breakpoints import (accuracy_table, binary_search_breakpoint,
                                         first_below, leaderboard_md, write_reports)
from scenetruth.eval.cache import DiskCache, cache_key, file_sha256
from scenetruth.eval.demo import run_demo
from scenetruth.eval.prompt import build_prompt, parse_answer, prompt_hash
from scenetruth.eval.runner import evaluate_one, load_tasks, run_eval
from scenetruth.eval.types import Task


@pytest.fixture(scope="module")
def run_dir(tmp_path_factory):
    d = tmp_path_factory.mktemp("run") / "run"
    fixtures.make_fixture_tasks(d, 10)
    return d


def test_prompt_never_contains_answer(run_dir):
    for t in load_tasks(run_dir):
        t.answer = "ZZSENTINELZZ"
        t.meta = {"values": "ZZSENTINELZZ"}
        assert "ZZSENTINELZZ" not in build_prompt(t)


def test_prompt_hash_stable_and_cache_keys_differ_per_image(run_dir):
    ts = load_tasks(run_dir)
    assert prompt_hash(build_prompt(ts[0])) == prompt_hash(build_prompt(ts[0]))
    shas = {file_sha256(t.image_path) for t in ts}
    assert len(shas) == len(ts)
    ph = prompt_hash(build_prompt(ts[0]))
    keys = {cache_key("m", "v", ph, s) for s in shas}
    assert len(keys) == len(ts)
    assert cache_key("m", "v1", ph, "x") != cache_key("m", "v2", ph, "x")
    assert cache_key("m1", "v", ph, "x") != cache_key("m2", "v", ph, "x")


def test_parser_tolerant():
    t = Task("a", "f", 1, "x.png", "q", "int", None, "5")
    c = Task("b", "f", 1, "x.png", "q", "choice", ["A", "B"], "A")
    assert parse_answer("Let me see.\nANSWER: 12\n", t) == "12"
    assert parse_answer("answer: **1,200**.", t) == "1200"
    assert parse_answer("ANSWER: 3\nsorry ANSWER: 4", t) == "4"
    assert parse_answer("no idea about the picture at all, it is blurry and long", t) is None
    assert parse_answer("ANSWER: b", c) == "B"
    assert parse_answer("B", c) == "B"
    assert parse_answer("ANSWER: both A and B", c) is None


def test_oracle_and_random(run_dir, tmp_path):
    ts = load_tasks(run_dir)
    rows = run_eval(ts, [OracleAdapter(), RandomBaseline(seed=1)], tmp_path / "o", tmp_path / "c")
    orc = [r for r in rows if r["model"] == "oracle"]
    assert all(r["correct"] for r in orc) and len(orc) == len(ts)
    rnd = [r for r in rows if r["model"] == "random"]
    assert 0 < sum(r["correct"] for r in rnd) < len(rnd) or len(rnd) < 5
    assert [r["pred"] for r in rnd] == [r["pred"] for r in run_eval(
        ts, [RandomBaseline(seed=1)], tmp_path / "o2", tmp_path / "c")]  # seeded determinism
    assert (tmp_path / "o" / "results.jsonl").exists()


class Counting:
    name, version, cacheable = "count", "v1", True

    def __init__(self):
        self.calls = 0

    def ask(self, task):
        self.calls += 1
        return f"ANSWER: {task.answer}"


def test_cache_rerun_costs_nothing(run_dir, tmp_path):
    ts = load_tasks(run_dir)
    ad = Counting()
    r1 = run_eval(ts, [ad], tmp_path / "a", tmp_path / "c")
    assert ad.calls == len(ts) and not any(r["cached"] for r in r1)
    r2 = run_eval(ts, [ad], tmp_path / "b", tmp_path / "c")
    assert ad.calls == len(ts) and all(r["cached"] for r in r2)
    assert [r["pred"] for r in r1] == [r["pred"] for r in r2]


def test_cache_miss_on_changed_image_or_version(run_dir, tmp_path):
    ts = load_tasks(run_dir)
    ad, cache = Counting(), DiskCache(tmp_path / "c")
    evaluate_one(ad, ts[0], cache)
    img = Path(ts[0].image_path)
    img2 = tmp_path / "other.png"
    shutil.copy(ts[1].image_path, img2)  # same task text, different image
    t2 = Task(**{**ts[0].__dict__, "image_path": str(img2)})
    assert not evaluate_one(ad, t2, cache)["cached"]
    ad.version = "v2"
    assert not evaluate_one(ad, ts[0], cache)["cached"]


def test_offline_skips_uncached(run_dir, tmp_path):
    ts = load_tasks(run_dir)[:2]
    ad = Counting()
    rows = run_eval(ts, [ad], tmp_path / "a", tmp_path / "c", offline=True)
    assert ad.calls == 0 and all(r["status"] == "skipped" for r in rows)


def test_skipped_model_excluded_from_accuracy(run_dir, tmp_path):
    class Dead(Counting):
        name = "dead"

        def ask(self, task):
            raise ModelSkipped("429")
    rows = run_eval(load_tasks(run_dir)[:3], [Dead()], tmp_path / "a", tmp_path / "c")
    assert all(r["status"] == "skipped" for r in rows)
    assert accuracy_table(rows) == {} or not accuracy_table(rows)["bar_chart"]


def test_sqlite_written_when_manifest_has_db(run_dir, tmp_path):
    out = tmp_path / "o"
    out.mkdir()
    sqlite3.connect(out / "manifest.sqlite").close()
    run_eval(load_tasks(run_dir)[:3], [OracleAdapter()], out, tmp_path / "c")
    n = sqlite3.connect(out / "manifest.sqlite").execute(
        "select count(*) from eval_results").fetchone()[0]
    assert n == 3


def test_breakpoints_and_reports(run_dir, tmp_path):
    ts = load_tasks(run_dir)
    weak = OracleAdapter(error_rate_by=lambda t: t.difficulty >= 5)
    weak.name = "weak"
    rows = run_eval(ts, [OracleAdapter(), weak], tmp_path / "o", tmp_path / "c")
    t = accuracy_table(rows)["bar_chart"]
    assert first_below(t["weak"]) == 5 and first_below(t["oracle"]) is None
    write_reports(rows, tmp_path / "rep")
    assert (tmp_path / "rep" / "breakpoints.png").stat().st_size > 1000
    md = (tmp_path / "rep" / "leaderboard.md").read_text()
    assert "bar_chart" in md and "bp=5" in md and "spread" in md


def test_binary_search():
    assert binary_search_breakpoint(lambda d: 1.0 if d < 7 else 0.2, 1, 20) == 7
    assert binary_search_breakpoint(lambda d: 1.0, 1, 20) is None
    assert binary_search_breakpoint(lambda d: 0.0, 1, 20) == 1


def test_demo_with_oracle_and_random(run_dir, tmp_path):
    ad = RandomBaseline(seed=3)
    ad.cacheable = False
    lines = []
    res = run_demo(run_dir, tmp_path / "c", adapter=ad, out=lines.append)
    assert len(res) == 5 and any("WRONG" in x for x in lines)


class _Fixed:
    name, kind, cacheable, version = "fixed", "fixed", False, "v1"

    def __init__(self, reply):
        self.reply = reply

    def ask(self, task):
        return self.reply


def test_runner_honours_gauge_tolerance(tmp_path):
    """The runner scores through scenetruth.scoring.score, so meta.tolerance counts."""
    from scenetruth.factory import build
    t = None
    for i in range(40):
        cand = build("gauge", 7, i, 3).task
        if float(cand.meta.get("tolerance") or 0) > 0:
            t = cand
            break
    assert t is not None, "no gauge task with tolerance found"
    d = {k: getattr(t, k) for k in ("difficulty", "question", "answer", "answer_type",
                                    "choices", "meta")}
    img = tmp_path / "g.png"
    img.write_bytes(b"x")
    task = Task(task_id="g1", family="gauge", difficulty=d["difficulty"], question=d["question"],
                answer=str(d["answer"]), answer_type=d["answer_type"], image_path=str(img),
                choices=d.get("choices"), meta=d["meta"])
    tol = float(task.meta["tolerance"])
    if task.answer_type == "int":
        near, far = str(int(float(task.answer) + tol)), str(int(float(task.answer) + tol + 5))
    else:  # H:MM with minute tolerance
        h, m = map(int, task.answer.split(":"))
        def hm(dm):
            tot = (h % 12) * 60 + m + dm
            return f"{(tot // 60) % 12 or 12}:{tot % 60:02d}"
        near, far = hm(int(tol)), hm(int(tol) + 10)
    assert evaluate_one(_Fixed(f"ANSWER: {near}"), task, None)["correct"]
    assert not evaluate_one(_Fixed(f"ANSWER: {far}"), task, None)["correct"]
