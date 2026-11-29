"""Answer normalisers and the scorer shared by generation, verification and eval.

``score(task, raw_response) -> bool``
  * int    : extract the answer number (``ANSWER: x`` line wins, else the last
             integer or number word); correct when |x - answer| <= meta.tolerance.
  * choice : exact option (case/punctuation-insensitive), a unique whole-word
             option mention, or an option letter A-D.
  * str    : lowercase, strip punctuation and leading articles; exact match.
             meta.norm == 'time' parses H:MM and compares on a 12-hour dial with
             meta.tolerance minutes.
"""
from __future__ import annotations

import re
from typing import Any

NUMBER_WORDS = {w: i for i, w in enumerate(
    "zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen "
    "fifteen sixteen seventeen eighteen nineteen twenty".split())}
_ANS = re.compile(r"(?:final\s+)?answer\s*(?:is)?\s*[:=]?\s*(.+)", re.IGNORECASE)
_INT = re.compile(r"-?\d[\d,]*(?:\.\d+)?")
_ARTICLES = re.compile(r"^(?:the|a|an)\s+")


def _field(task: Any, name: str, default=None):
    if isinstance(task, dict):
        return task.get(name, default)
    return getattr(task, name, default)


def answer_span(raw: str) -> str:
    """The part of a response that carries the answer: the last 'answer:' line, else all of it."""
    raw = (raw or "").strip()
    hits = [m.group(1) for line in raw.splitlines() if (m := _ANS.search(line))]
    return hits[-1].strip() if hits else raw


def norm_text(s: Any) -> str:
    s = str(s).lower().strip()
    s = re.sub(r"[^\w\s:-]", " ", s)
    s = re.sub(r"\s+", " ", s).strip()
    return _ARTICLES.sub("", s)


def parse_int(raw: str) -> float | None:
    span = answer_span(raw)
    nums = _INT.findall(span)
    if nums:
        # inside an explicit answer line take the first number, else the last one in the text
        pick = nums[0] if span != (raw or "").strip() else nums[-1]
        try:
            return float(pick.replace(",", ""))
        except ValueError:
            return None
    words = [w for w in re.findall(r"[a-z]+", span.lower()) if w in NUMBER_WORDS]
    return float(NUMBER_WORDS[words[-1]]) if words else None


def parse_time(raw: str) -> int | None:
    """Minutes past 12:00 on a 12-hour dial, or None."""
    m = re.findall(r"(\d{1,2})\s*[:.h]\s*(\d{2})", answer_span(raw))
    if not m:
        return None
    h, mm = int(m[-1][0]), int(m[-1][1])
    if mm > 59 or h > 24:
        return None
    return (h % 12) * 60 + mm


def parse_choice(raw: str, choices: list[str]) -> str | None:
    span = norm_text(answer_span(raw))
    normed = {norm_text(c): c for c in choices}
    if span in normed:
        return normed[span]
    found = [c for n, c in normed.items() if re.search(rf"(?<!\w){re.escape(n)}(?!\w)", span)]
    if len(found) == 1:
        return found[0]
    m = re.fullmatch(r"(?:option\s+)?\(?([a-d])\)?", span)
    if m and "abcd".index(m.group(1)) < len(choices):
        return choices["abcd".index(m.group(1))]
    return None


def score(task: Any, raw_response: str) -> bool:
    atype = _field(task, "answer_type")
    answer = _field(task, "answer")
    meta = _field(task, "meta") or {}
    tol = float(meta.get("tolerance", 0) or 0)
    if atype == "int":
        x = parse_int(raw_response)
        return x is not None and abs(x - float(answer)) <= tol + 1e-9
    if atype == "choice":
        choices = _field(task, "choices") or [answer]
        got = parse_choice(raw_response, list(choices))
        return got is not None and norm_text(got) == norm_text(answer)
    if atype == "str":
        if meta.get("norm") == "time":
            got, want = parse_time(raw_response), parse_time(str(answer))
            if got is None or want is None:
                return False
            d = abs(got - want) % 720
            return min(d, 720 - d) <= tol
        span = norm_text(answer_span(raw_response))
        return span == norm_text(answer)
    raise ValueError(f"unknown answer_type {atype!r}")
