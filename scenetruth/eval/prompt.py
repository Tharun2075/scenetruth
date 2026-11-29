"""One fixed prompt template and a tolerant parser. The prompt never sees Task.answer."""
from __future__ import annotations

import hashlib
import re

from .types import Task

TEMPLATE = (
    "You are shown an image and a question about it.\n"
    "Question: {question}\n"
    "{options}"
    "{format_hint}"
    "Think briefly if you need to, then finish with exactly one line of the form\n"
    "ANSWER: <x>\n"
)

_HINTS = {
    "int": "The answer is a single integer.\n",
    "choice": "The answer must be exactly one of the options above.\n",
    "str": "The answer is a short text.\n",
}


def build_prompt(task: Task) -> str:
    options = ""
    if task.answer_type == "choice" and task.choices:
        options = "Options: " + " | ".join(task.choices) + "\n"
    return TEMPLATE.format(
        question=task.question,
        options=options,
        format_hint=_HINTS.get(task.answer_type, ""),
    )


def prompt_hash(prompt: str) -> str:
    return hashlib.sha256(prompt.encode()).hexdigest()[:16]


_ANS = re.compile(r"ANSWER\s*[:=]\s*(.+)", re.IGNORECASE)


def parse_answer(text: str, task: Task) -> str | None:
    """Return normalised answer or None when unparseable. Last ANSWER line wins."""
    if not text:
        return None
    hits = _ANS.findall(text)
    if hits:
        raw = hits[-1]
    elif len(text.strip()) <= 30 and "\n" not in text.strip():
        raw = text  # tolerant: small models often reply with the bare answer
    else:
        return None
    raw = raw.strip().strip("*`\"' .").strip()
    if task.answer_type == "int":
        m = re.search(r"-?\d[\d,]*", raw)
        if not m:
            return None
        return str(int(m.group(0).replace(",", "")))
    if task.answer_type == "choice" and task.choices:
        low = raw.lower()
        for c in task.choices:
            if low == c.lower():
                return c
        # option mentioned inside extra text; accept only if exactly one matches
        found = [c for c in task.choices if re.search(rf"\b{re.escape(c.lower())}\b", low)]
        return found[0] if len(found) == 1 else None
    return raw


def is_correct(pred: str | None, task: Task) -> bool:
    if pred is None:
        return False
    if task.answer_type == "int":
        try:
            return int(pred) == int(task.answer)
        except ValueError:
            return False
    return pred.strip().lower() == str(task.answer).strip().lower()
