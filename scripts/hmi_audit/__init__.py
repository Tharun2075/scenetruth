"""Independent pixel checkers for the HMI modules (one file per module, each exposes check(rgb, task))."""
import importlib

_NAMES = ["gauge", "trend", "pid_count", "annunciator", "lcd", "shift_diff", "alarm_log"]
CHECKERS = {}
for _n in _NAMES:
    try:
        CHECKERS["hmi_" + _n] = importlib.import_module(f"{__name__}.{_n}").check
    except ModuleNotFoundError as _e:
        if _e.name != f"{__name__}.{_n}":
            raise
