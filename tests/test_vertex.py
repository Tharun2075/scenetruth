"""Offline tests for VertexAdapter: no network, no gcloud; the HTTP post, token and genai client are mocked."""
import json
from types import SimpleNamespace

import pytest

from scenetruth.eval import fixtures
from scenetruth.eval.adapters import VertexAdapter, make_adapters
from scenetruth.eval.runner import LIMITS, evaluate_one, load_tasks


@pytest.fixture(scope="module")
def task(tmp_path_factory):
    d = tmp_path_factory.mktemp("vrun")
    fixtures.make_fixture_tasks(d, 3)
    return load_tasks(d)[0]


def _maas(model, tmp_path, replies, **kw):
    calls = []

    def post(url, body, headers):
        calls.append((url, body, headers))
        r = replies.pop(0)
        return r if isinstance(r, tuple) else (200, r)

    ad = VertexAdapter(model, token_fn=lambda: "tok", http_post=post, base_delay=0,
                       ledger=str(tmp_path / "ledger.jsonl"), **kw)
    return ad, calls


def _ok(text, tin=100, tout=50):
    return {"choices": [{"message": {"content": text}}],
            "usage": {"prompt_tokens": tin, "completion_tokens": tout}}


def test_maas_vision_sends_image_and_records_cost(task, tmp_path):
    ad, calls = _maas("google/gemma-4-26b-a4b-it-maas", tmp_path, [_ok(f"ANSWER: {task.answer}", 1000, 200)])
    row = evaluate_one(ad, task, None)
    assert row["status"] == "ok" and row["correct"]
    url, body, headers = calls[0]
    assert "/locations/global/endpoints/openapi/chat/completions" in url
    assert url.startswith("https://aiplatform.googleapis.com/")
    assert body["temperature"] == 0 and headers["Authorization"] == "Bearer tok"
    assert body["messages"][0]["content"][0]["image_url"]["url"].startswith("data:image/")
    led = [json.loads(l) for l in open(tmp_path / "ledger.jsonl")]
    assert led[0]["in"] == 1000 and led[0]["out"] == 200
    assert led[0]["inr"] == pytest.approx(ad.cost_inr(1000, 200)) and ad.spent_inr > 0


def test_text_only_model_sends_no_image(task, tmp_path):
    ad, calls = _maas("openai/gpt-oss-120b-maas", tmp_path, [_ok("ANSWER: 1")])
    assert ad.text_only
    ad.ask(task)
    content = calls[0][1]["messages"][0]["content"]
    assert [c["type"] for c in content] == ["text"]


def test_regional_maas_host(tmp_path):
    ad, _ = _maas("meta/llama-4-maverick-17b-128e-instruct-maas", tmp_path, [])
    assert ad._maas_url().startswith("https://us-east5-aiplatform.googleapis.com/v1/projects/")


def test_429_backs_off_then_succeeds(task, tmp_path):
    ad, calls = _maas("openai/gpt-oss-120b-maas", tmp_path, [(429, {"error": "quota"}), _ok("ANSWER: 2")])
    assert ad.ask(task) == "ANSWER: 2" and len(calls) == 2


def test_429_exhausted_is_skipped(task, tmp_path):
    ad, _ = _maas("openai/gpt-oss-120b-maas", tmp_path, [(429, {})] * 3, max_retries=2)
    row = evaluate_one(ad, task, None)
    assert row["status"] == "skipped" and "429" in row["response"]


def test_spend_cap_persists_across_runs(task, tmp_path, monkeypatch):
    monkeypatch.setenv("SCENETRUTH_VERTEX_CAP_INR", "1")
    ad, _ = _maas("gemini-4-neon", tmp_path, [])
    ad._record(task, 100_000, 10_000, 1.0)  # ~38 INR at list price
    ad2, calls = _maas("gemini-4-neon", tmp_path, [_ok("ANSWER: 1")])
    assert ad2.spent_inr > 1
    row = evaluate_one(ad2, task, None)
    assert row["status"] == "skipped" and "cap" in row["response"] and not calls


def test_gemini_path_counts_thinking_as_output(task, tmp_path):
    pytest.importorskip("google.genai")  # optional SDK, not in the Docker image
    seen = {}

    class Models:
        def generate_content(self, model, contents, config):
            seen.update(model=model, n=len(contents), temp=config.temperature)
            u = SimpleNamespace(prompt_token_count=1200, candidates_token_count=10, thoughts_token_count=300)
            return SimpleNamespace(text="ANSWER: 4", usage_metadata=u)

    ad = VertexAdapter("gemini-3.8-flash", token_fn=lambda: "tok", ledger=str(tmp_path / "l.jsonl"))
    ad._genai = lambda: SimpleNamespace(models=Models())
    assert ad.ask(task) == "ANSWER: 4"
    assert seen == {"model": "gemini-3.8-flash", "n": 2, "temp": 0}
    led = json.loads(open(tmp_path / "l.jsonl").read())
    assert led["in"] == 1200 and led["out"] == 310


def test_registry_and_limits():
    ad = make_adapters(["vertex:openai/gpt-oss-120b-maas"])[0]
    assert ad.kind == "vertex" and ad.name == "gpt-oss-120b-maas" and "vertex" in LIMITS
