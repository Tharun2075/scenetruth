"""Task families. Each module exposes:

  generate(rng, difficulty) -> core.Instance   scene graph + image + candidate QAs (answers from the graph)
  measure(arr, scene, mask) -> facts           facts re-derived from rendered PIXELS (independent signal)
  answer(facts, params) -> value               the template's answer function, applied to either fact set

The factory keeps a task only when answer(measure(png), qa.params) agrees with the scene-graph
answer (see ``agrees``); otherwise the candidate is rejected and regenerated with a new seed.
"""
from __future__ import annotations

from importlib import import_module

from ..core import ALL_FAMILIES

def get(name: str):
    if name not in ALL_FAMILIES:
        raise KeyError(f"unknown family {name!r}; choose from {ALL_FAMILIES}")
    return import_module(f"{__name__}.{name}")


def levels(name: str, upto: int = 10) -> list[int]:
    """A family's difficulty levels up to `upto`: the LEVELS keys for HMI modules (1..8 or 1..10, plus the
    hard 11..14 added in B21; modules whose dial stops at 8 have no 9, 10), 1..5 for the legacy families."""
    lv = getattr(get(name), "LEVELS", None)
    return sorted(k for k in lv if k <= upto) if isinstance(lv, dict) else list(range(1, min(5, upto) + 1))


def max_difficulty(name: str, upto: int = 10) -> int:
    """Top of a family's v1 difficulty dial (levels up to `upto`, default 10: the hard 11..14 are opt-in)."""
    return levels(name, upto)[-1]


def agrees(qa, measured) -> bool:
    if measured is None:
        return False
    if qa.answer_type == "int":
        # measured pixel values are floats; they must ROUND to the answer (0.45) within half the tolerance
        return abs(float(measured) - float(qa.answer)) <= qa.tolerance / 2 + 0.45
    if qa.norm == "time":
        from ..scoring import parse_time
        a, b = parse_time(str(measured)), parse_time(str(qa.answer))
        if a is None or b is None:
            return False
        d = abs(a - b) % 720
        return min(d, 720 - d) <= qa.tolerance
    return str(measured).strip().lower() == str(qa.answer).strip().lower()
