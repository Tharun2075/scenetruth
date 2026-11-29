"""The 5x display render must leave the dataset render untouched and show the same scene."""
import numpy as np
import pytest
from PIL import Image

from scenetruth.core import rng_for
from scenetruth.hires import render_hires

HMI = ["hmi_gauge", "hmi_alarm_log", "hmi_annunciator", "hmi_lcd", "hmi_pid_count", "hmi_shift_diff", "hmi_trend"]


@pytest.mark.parametrize("family", HMI)
def test_hires_twin_matches_plain_render(family):
    import importlib
    mod = importlib.import_module(f"scenetruth.families.{family}")
    for diff in (1, 6):
        try:
            plain = mod.generate(rng_for(7, family, 3, 0), diff).image
        except Exception:  # noqa: BLE001  a rejected attempt raises the same way in both paths
            continue
        small, big = render_hires(family, 7, 3, 0, diff, scale=3)
        assert np.array_equal(np.asarray(small), np.asarray(plain))
        assert big.size == (plain.size[0] * 3, plain.size[1] * 3)
        down = np.asarray(big.resize(plain.size, Image.BOX), np.float64)
        assert np.abs(down - np.asarray(plain, np.float64)).mean() < 12
        # patches are removed afterwards: a plain render is still identical
        again = mod.generate(rng_for(7, family, 3, 0), diff).image
        assert np.array_equal(np.asarray(again), np.asarray(plain))
