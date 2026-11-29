import hashlib

from scenetruth.factory import build, make_run


def _shas(d):
    return sorted(hashlib.sha256(p.read_bytes()).hexdigest() for p in (d / "images").glob("*.png"))


def test_same_seed_same_bytes(tmp_path):
    make_run(tmp_path / "a", 11, 24, log=None)
    make_run(tmp_path / "b", 11, 24, log=None)
    a, b = _shas(tmp_path / "a"), _shas(tmp_path / "b")
    assert len(a) == 24 and a == b
    assert (tmp_path / "a" / "tasks.jsonl").read_bytes() == (tmp_path / "b" / "tasks.jsonl").read_bytes()


def test_different_seed_differs(tmp_path):
    make_run(tmp_path / "a", 11, 16, log=None)
    make_run(tmp_path / "c", 12, 16, log=None)
    assert not set(_shas(tmp_path / "a")) & set(_shas(tmp_path / "c"))


def test_build_is_pure():
    x, y = build("chart", 5, 3, 4), build("chart", 5, 3, 4)
    assert x.png == y.png and x.task == y.task
