"""The keyless CPU model: Docker pins the same weights as the adapter, and it answers when installed."""
import os
import re
from pathlib import Path

import pytest

from scenetruth.eval.adapters import CpuVLMAdapter, make_adapters

ROOT = Path(__file__).resolve().parents[1]


def test_dockerfile_pins_adapter_weights():
    if not (ROOT / "Dockerfile").exists():
        pytest.skip("Dockerfile not in this tree (inside the image)")
    df = (ROOT / "Dockerfile").read_text()
    assert re.search(rf"ARG CPU_VLM_REPO={re.escape(CpuVLMAdapter.DEFAULT)}\n", df)
    assert re.search(rf"ARG CPU_VLM_REV={CpuVLMAdapter.REVISION}\n", df), \
        "Fix: set Dockerfile ARG CPU_VLM_REV to CpuVLMAdapter.REVISION"


def test_cpu_adapter_registered():
    ad = make_adapters(["cpu"])[0]
    assert ad.kind == "cpu" and ad.version == CpuVLMAdapter.DEFAULT and ad.cacheable


def test_cpu_model_answers_one_task(tmp_path):
    pytest.importorskip("torch")
    pytest.importorskip("transformers")
    os.environ.setdefault("HF_HUB_OFFLINE", "1")
    from scenetruth.eval.runner import evaluate_one, load_tasks
    from scenetruth.factory import make_run
    make_run(tmp_path / "t", 7, 1, log=None)
    task = load_tasks(tmp_path / "t")[0]
    row = evaluate_one(CpuVLMAdapter(), task, None)
    if row["status"] == "skipped":
        pytest.skip(row["response"])
    assert row["status"] in ("ok", "unparsed") and row["response"].startswith("ANSWER:")
