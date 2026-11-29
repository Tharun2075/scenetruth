"""Break-point search: fresh probe tasks, binary search finds the first dial below 50%."""
from scenetruth.eval.cache import DiskCache
from scenetruth.eval.search import probe_tasks, search_one


class DialOracle:
    """Answers right up to dial `cut`, wrong above it."""
    name = kind = "oracle"
    version = "t"
    cacheable = False

    def __init__(self, cut):
        self.cut = cut

    def ask(self, task):
        return str(task.answer) if task.difficulty <= self.cut else "zzz-wrong"


def test_search_finds_first_failing_dial(tmp_path):
    cache = DiskCache(tmp_path / "c")
    for cut, want in [(2, 3), (0, 1), (5, None)]:
        r = search_one(DialOracle(cut), "counting", cache, tmp_path / "p", k=4)
        assert r["breakpoint"] == want
        assert len(r["probes"]) <= 4  # binary search, not a full sweep


def test_probe_tasks_are_fresh_and_deterministic(tmp_path):
    a = probe_tasks("gauge", 3, 3, tmp_path / "a")
    b = probe_tasks("gauge", 3, 3, tmp_path / "b")
    assert [t.answer for t in a] == [t.answer for t in b]
    assert all(t.difficulty == 3 for t in a)
    assert len({t.task_id for t in a}) == 3
