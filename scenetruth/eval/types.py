"""Shared interface between the SceneTruth generator core and the evaluation layer.

tasks.jsonl holds one Task per line (``Task.to_json``), answer included.
Models must never see ``Task.answer`` or ``Task.meta``; adapters build their
prompt from ``image_path``, ``question``, ``answer_type`` and ``choices`` only.

CLI hook: ``scenetruth.cli`` calls ``scenetruth.eval.cli.register(app)`` if that
module exists, so the evaluation layer can add ``eval`` / ``demo`` commands to
the same typer app without editing ``scenetruth/cli.py``.
"""
from __future__ import annotations

import json
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any, Iterator, Literal, Protocol, runtime_checkable

AnswerType = Literal["int", "choice", "str"]


@dataclass
class Task:
    task_id: str
    family: str
    difficulty: int
    image_path: str  # relative to the run directory (e.g. "images/xxx.png")
    question: str
    answer_type: AnswerType
    choices: list[str] | None
    answer: Any  # int for 'int', one of choices for 'choice', str for 'str'. Hidden from models.
    meta: dict = field(default_factory=dict)  # tolerance, norm, template, hashes, seed ... Hidden from models.

    def to_json(self) -> str:
        return json.dumps(asdict(self), sort_keys=True, ensure_ascii=False)

    @classmethod
    def from_dict(cls, d: dict) -> "Task":
        return cls(**{k: d[k] for k in cls.__dataclass_fields__ if k in d})

    def image_abspath(self, run_dir: str | Path) -> Path:
        return Path(run_dir) / self.image_path


def load_tasks(path: str | Path) -> Iterator[Task]:
    """Yield Tasks from a tasks.jsonl file (or a run directory containing one)."""
    p = Path(path)
    if p.is_dir():
        p = p / "tasks.jsonl"
    with p.open(encoding="utf-8") as fh:
        for line in fh:
            if line.strip():
                yield Task.from_dict(json.loads(line))


@runtime_checkable
class ModelAdapter(Protocol):
    name: str

    def ask(self, task: Task) -> str:
        """Return the model's raw text response for ``task`` (image + question)."""
        ...


def score(task: Task, raw_response: str) -> bool:
    """True if ``raw_response`` answers ``task`` correctly (see scenetruth.scoring)."""
    from scenetruth.scoring import score as _score

    return _score(task, raw_response)
