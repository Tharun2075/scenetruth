"""d13/d14 items keep every graphical read at least MARGIN_PX clear of its threshold (state, before degrade)."""
import pytest

from scenetruth import factory
from scenetruth.families import _hmi

FAMS = ["hmi_lcd", "hmi_shift_diff", "hmi_trend", "hmi_annunciator", "hmi_alarm_log"]


def test_margin_constant():
    assert _hmi.MARGIN_PX == 6
    assert _hmi.margin_ok(6) and _hmi.margin_ok(-6) and not _hmi.margin_ok(5)


@pytest.mark.parametrize("fam", FAMS)
@pytest.mark.parametrize("d", [13, 14])
def test_margin_in_state(fam, d):
    for idx in range(4):
        p = factory.build(fam, 42, idx, d).task.meta["params"]
        assert p["margin_px"] >= _hmi.MARGIN_PX, (fam, d, idx, p["margin_px"])
        assert p["near_n"] >= 1
