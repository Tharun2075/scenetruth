"""Hard levels d11..d14 (B21): every HMI module has them, they are deterministic, they re-derive from the
pixels, the independent checker agrees or abstains (never disagrees), and the v1 plan / d1..d10 output is
unchanged byte for byte."""
import hashlib
import json
import sys
from pathlib import Path

import pytest

from scenetruth import families as F
from scenetruth.factory import build, decode, make_run, plan, verify_run

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import audit_hmi  # noqa: E402

FAMS = ["hmi_gauge", "hmi_trend", "hmi_pid_count", "hmi_annunciator", "hmi_lcd", "hmi_shift_diff",
        "hmi_alarm_log"]
HARD = [11, 12, 13, 14]

# v1 = out/b8-seed42 (make --seed 42 --n 1400 --families hmi, before B21)
V1_PLAN_SHA = "0d11639a22a3e7c30bb4353c1c2a017ce447cef3ab813ab0548035f988b41cb8"
V1_PIXELS = {  # each module's deepest v1 task: (family, index, difficulty) -> pixel_sha256
    ("hmi_alarm_log", 69, 10): "dd0ad4316e39763dde29a027d3f009a6fab9b0476ce47ba455b078242153443b",
    ("hmi_annunciator", 52, 8): "b27dcefaa00cc79b79664305a6f923e2208824c735fe3c69182fdd33b8f11f1d",
    ("hmi_gauge", 49, 8): "15fa0e5dafe5f0f5c71c253134790585ac1cd354448788f8e190686cac446b2b",
    ("hmi_lcd", 67, 10): "5ffb1640ee20e94ee2a7dd77ec6d25b606a1a20f62dd960526511e1d21318b76",
    ("hmi_pid_count", 65, 10): "78b9a2d565ca68300533cdbf3d6841967ba913ef1ef7e7c1ba42cb607560500c",
    ("hmi_shift_diff", 54, 8): "200fad842aab9fcdf7dd33e5e14ad84efc94d0e1e6dcd75caa40d19ce9197a9f",
    ("hmi_trend", 50, 8): "c3854123560e0263fb6746fe2479a5176abaee6d9e1b6c42a15808bbddd7c4fa",
}


def test_every_module_has_hard_levels():
    for f in FAMS:
        assert F.levels(f, 14)[-4:] == HARD, f
        assert max(F.levels(f)) <= 10, f  # default upto=10 never serves a hard level


def test_v1_plan_unchanged():
    p = plan(1400, FAMS)
    assert hashlib.sha256(json.dumps(p).encode()).hexdigest() == V1_PLAN_SHA
    assert all(d <= 10 for _, _, d in p)
    assert plan(1400, FAMS, upto=10) == p


@pytest.mark.parametrize("key", sorted(V1_PIXELS))
def test_v1_pixels_unchanged(key):
    fam, idx, d = key
    b = build(fam, 42, idx, d)
    assert hashlib.sha256(decode(b.png).tobytes()).hexdigest() == V1_PIXELS[key]


def test_upto14_plan_cycles_hard_levels():
    p = plan(14 * 7 * 2, FAMS, upto=14)
    for f in FAMS:
        ds = {d for g, _, d in p if g == f}
        assert set(HARD) <= ds, f


@pytest.mark.parametrize("fam", FAMS)
def test_hard_build_deterministic(fam):
    a, b = build(fam, 5, 3, 14), build(fam, 5, 3, 14)
    assert a.png == b.png and a.task == b.task


@pytest.fixture(scope="module")
def hard_run(tmp_path_factory):
    run = tmp_path_factory.mktemp("hard") / "r"
    rows = [(f, i, d) for i, (f, d) in enumerate((f, d) for d in HARD for f in FAMS)]
    from scenetruth.factory import write_files
    from scenetruth.store import Store
    (run / "images").mkdir(parents=True)
    (run / "masks").mkdir()
    store = Store(run / "manifest.sqlite")
    for f, i, d in rows:
        b = build(f, 21, i, d)
        write_files(run, b)
        store.upsert_built(b, {"family": f, "seed": 21, "index": i, "difficulty": d})
    store.export_jsonl(run / "tasks.jsonl")
    return run


def test_hard_tasks_rederive_from_pixels(hard_run):
    r = verify_run(hard_run)
    assert r["ok"] == 28 and not r["bad"]


def test_hard_checker_never_disagrees(hard_run):
    verdicts = []
    for line in open(hard_run / "tasks.jsonl"):
        t = json.loads(line)
        _, v, info = audit_hmi.check_task(hard_run, t)
        assert v != "DISAGREE", (t["task_id"], t["answer"], info)
        verdicts.append(v)
    assert verdicts.count("AGREE") >= 14  # the checker reads most hard screens, not only abstains


def test_make_run_upto14_deterministic(tmp_path):
    make_run(tmp_path / "a", 9, 7, FAMS, difficulty=13, log=None, upto=14)
    make_run(tmp_path / "b", 9, 7, FAMS, difficulty=13, log=None, upto=14)
    assert (tmp_path / "a" / "tasks.jsonl").read_bytes() == (tmp_path / "b" / "tasks.jsonl").read_bytes()


# B23: d11..d14 of these modules ask one multi-step reasoning question each (filters, sums, whole-screen counts); B26 d13/d14 bar reads
REASONING = {"hmi_annunciator": {"prefix_lit_count", "prefix_lone_count", "unack_prefix_count", "unack_lone_count"}, "hmi_lcd": {"unit_sum", "bar_above", "bar_outside"},
             "hmi_shift_diff": {"changed_load_net", "big_change_net", "load_story_net", "bar_rose_past", "bar_crossed"}, "hmi_trend": {"total_crossings", "crowded_crossings"}}


@pytest.mark.parametrize("fam", sorted(REASONING))
def test_hard_levels_ask_reasoning_templates(fam):
    for d in HARD:
        for i in range(3):
            b = build(fam, 7, i, d)
            assert b.task.meta["template"] in REASONING[fam], (fam, d, i, b.task.meta["template"])
            assert isinstance(b.task.answer, int)
