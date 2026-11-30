"""Offline tests for BedrockAdapter: no network, no AWS keys; the bedrock-runtime client is faked."""
import json

import pytest

from scenetruth.eval import fixtures
from scenetruth.eval.adapters import BedrockAdapter, make_adapters
from scenetruth.eval.runner import LIMITS, evaluate_one, load_tasks


@pytest.fixture(scope="module")
def task(tmp_path_factory):
    d = tmp_path_factory.mktemp("brun")
    fixtures.make_fixture_tasks(d, 3)
    return load_tasks(d)[0]


class ClientError(Exception):
    def __init__(self, code):
        super().__init__(code)
        self.response = {"Error": {"Code": code}}


class FakeRuntime:
    def __init__(self, replies):
        self.replies, self.calls = list(replies), []

    def converse(self, **kw):
        self.calls.append(kw)
        r = self.replies.pop(0)
        if isinstance(r, Exception):
            raise r
        return r


def _ok(text, tin=100, tout=50):
    return {"output": {"message": {"role": "assistant", "content": [{"text": text}]}},
            "usage": {"inputTokens": tin, "outputTokens": tout}}


def _ad(model, tmp_path, replies, **kw):
    rt = FakeRuntime(replies)
    return BedrockAdapter(model, client=rt, base_delay=0, ledger=str(tmp_path / "ledger.jsonl"), **kw), rt


def test_vision_sends_image_bytes_and_records_cost(task, tmp_path):
    ad, rt = _ad("qwen.qwen3-vl-235b-a22b", tmp_path, [_ok(f"ANSWER: {task.answer}", 1000, 200)])
    row = evaluate_one(ad, task, None)
    assert row["status"] == "ok" and row["correct"]
    kw = rt.calls[0]
    assert kw["modelId"] == "qwen.qwen3-vl-235b-a22b" and kw["inferenceConfig"]["temperature"] == 0
    img = kw["messages"][0]["content"][0]["image"]
    assert img["format"] in ("png", "jpeg") and img["source"]["bytes"] == open(task.image_path, "rb").read()
    led = [json.loads(l) for l in open(tmp_path / "ledger.jsonl")]
    assert led[0]["in"] == 1000 and led[0]["out"] == 200
    assert led[0]["usd"] == pytest.approx((1000 * 0.53 + 200 * 2.66) / 1e6) and ad.spent_usd > 0


def test_reasoning_parts_are_dropped(task, tmp_path):
    reply = _ok("ANSWER: 3")
    reply["output"]["message"]["content"].insert(0, {"reasoningContent": {"reasoningText": {"text": "hmm"}}})
    ad, _ = _ad("moonshotai.kimi-k2.5", tmp_path, [reply])
    assert ad.ask(task) == "ANSWER: 3"


def test_text_only_model_sends_no_image(task, tmp_path):
    ad, rt = _ad("openai.gpt-oss-120b-1:0", tmp_path, [_ok("ANSWER: 1")])
    assert ad.text_only
    ad.ask(task)
    assert list(rt.calls[0]["messages"][0]["content"][0]) == ["text"]


def test_throttle_backs_off_then_succeeds(task, tmp_path):
    ad, rt = _ad("google.gemma-3-27b-it", tmp_path, [ClientError("ThrottlingException"), _ok("ANSWER: 2")])
    assert ad.ask(task) == "ANSWER: 2" and len(rt.calls) == 2


def test_throttle_exhausted_is_skipped(task, tmp_path):
    ad, _ = _ad("google.gemma-3-27b-it", tmp_path, [ClientError("ThrottlingException")] * 3, max_retries=2)
    row = evaluate_one(ad, task, None)
    assert row["status"] == "skipped" and "Throttling" in row["response"]


def test_access_denied_is_skipped_not_retried(task, tmp_path):
    ad, rt = _ad("google.gemma-3-4b-it", tmp_path, [ClientError("AccessDeniedException")])
    row = evaluate_one(ad, task, None)
    assert row["status"] == "skipped" and len(rt.calls) == 1


def test_spend_cap_persists_across_runs(task, tmp_path, monkeypatch):
    monkeypatch.setenv("SCENETRUTH_BEDROCK_CAP_USD", "0.01")
    ad, _ = _ad("mistral.mistral-large-3-675b-instruct", tmp_path, [])
    ad._record(task, 100_000, 10_000, 1.0)  # 0.065 USD at list price
    ad2, rt = _ad("mistral.mistral-large-3-675b-instruct", tmp_path, [_ok("ANSWER: 1")])
    assert ad2.spent_usd > 0.01
    row = evaluate_one(ad2, task, None)
    assert row["status"] == "skipped" and "cap" in row["response"] and rt.calls == []


def test_unknown_model_priced_high(tmp_path):
    ad, _ = _ad("some.new-model", tmp_path, [])
    assert ad.cost_usd(1_000_000, 0) >= 5.0


def test_registry_and_limits():
    ad = make_adapters(["bedrock:openai.gpt-oss-120b-1:0"])[0]
    assert isinstance(ad, BedrockAdapter) and ad.kind == "bedrock"
    assert ad.version == "openai.gpt-oss-120b-1:0" and ad.name == "openai.gpt-oss-120b-1:0"
    assert "bedrock" in LIMITS
