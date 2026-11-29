"""Model adapters. All use temperature 0; keys come from env only and are never printed."""
from __future__ import annotations

import base64
import hashlib
import mimetypes
import os
import random
import threading
import time

from .prompt import build_prompt
from .types import Task


class ModelSkipped(Exception):
    """Model unavailable (no key, quota exhausted); the runner marks it skipped."""


def _img_b64(path: str) -> tuple[str, str]:
    mt = mimetypes.guess_type(path)[0] or "image/png"
    with open(path, "rb") as f:
        return mt, base64.b64encode(f.read()).decode()


# USD per million tokens (input, output); spend is counted from response.usage
PRICES = {"claude-haiku-5-5": (0.10, 0.50), "claude-sonnet-5-5": (2.0, 10.0),
          "claude-opus-5-5": (4.0, 20.0)}


class ClaudeAdapter:
    name = "claude"
    cacheable = True

    def __init__(self, model: str | None = None, max_retries: int = 5):
        self.version = model or os.environ.get("SCENETRUTH_CLAUDE_MODEL", "claude-haiku-5-5")
        self.max_retries = max_retries
        self._client = None
        # per-process hard stop; thinking is always on for 5.5 models, so effort low keeps it short
        self.cap = float(os.environ.get("SCENETRUTH_SPEND_CAP", "20"))
        self.effort = os.environ.get("SCENETRUTH_CLAUDE_EFFORT", "low")
        self.tokens_in = self.tokens_out = 0
        self._ulock = threading.Lock()

    @property
    def spend(self) -> float:
        pi, po = PRICES.get(self.version, (4.0, 20.0))
        return (self.tokens_in * pi + self.tokens_out * po) / 1e6

    def _c(self):
        if self._client is None:
            key = os.environ.get("ANTHROPIC_API_KEY")
            if not key:
                raise ModelSkipped("ANTHROPIC_API_KEY not set")
            import anthropic
            self._client = anthropic.Anthropic(api_key=key, max_retries=self.max_retries)
        return self._client

    def ask(self, task: Task) -> str:
        if self.spend >= self.cap:
            raise ModelSkipped(f"claude spend cap {self.cap} USD reached")
        mt, data = _img_b64(task.image_path)
        try:
            r = self._c().messages.create(
                model=self.version, max_tokens=4096, output_config={"effort": self.effort},
                messages=[{"role": "user", "content": [
                    {"type": "image", "source": {"type": "base64", "media_type": mt, "data": data}},
                    {"type": "text", "text": build_prompt(task)}]}])
        except ModelSkipped:
            raise
        except Exception as e:  # auth / quota after SDK retries
            if "rate" in str(e).lower() or "429" in str(e) or "auth" in str(e).lower():
                raise ModelSkipped(f"claude: {type(e).__name__}") from e
            raise
        with self._ulock:
            self.tokens_in += r.usage.input_tokens
            self.tokens_out += r.usage.output_tokens
        return "".join(b.text for b in r.content if getattr(b, "type", "") == "text")


class GeminiAdapter:
    name = "gemini"
    cacheable = True

    def __init__(self, model: str | None = None, max_retries: int = 4, base_delay: float = 5.0):
        self.version = model or os.environ.get("SCENETRUTH_GEMINI_MODEL", "gemini-2.5-flash")
        self.max_retries, self.base_delay = max_retries, base_delay
        self._client = None
        self._dead = False  # once quota is exhausted, skip the rest without hammering

    def _c(self):
        if self._client is None:
            key = os.environ.get("GEMINI_API_KEY")
            if not key:
                raise ModelSkipped("GEMINI_API_KEY not set")
            from google import genai
            self._client = genai.Client(api_key=key)
        return self._client

    def ask(self, task: Task) -> str:
        if self._dead:
            raise ModelSkipped("gemini quota exhausted")
        from google.genai import types as gt
        mt, _ = _img_b64(task.image_path)
        with open(task.image_path, "rb") as f:
            part = gt.Part.from_bytes(data=f.read(), mime_type=mt)
        for attempt in range(self.max_retries + 1):
            try:
                r = self._c().models.generate_content(
                    model=self.version, contents=[part, build_prompt(task)],
                    config=gt.GenerateContentConfig(temperature=0))
                return r.text or ""
            except ModelSkipped:
                raise
            except Exception as e:
                if "429" in str(e) or "RESOURCE_EXHAUSTED" in str(e):
                    if attempt == self.max_retries:
                        self._dead = True
                        raise ModelSkipped("gemini 429 after backoff") from e
                    time.sleep(self.base_delay * 2 ** attempt)
                    continue
                raise
        raise ModelSkipped("gemini")


class LocalVLMAdapter:
    """Qwen2.5-VL via mlx-vlm (Apache-2.0). Serialised: one Metal model, one lock."""
    name = "local"
    cacheable = True

    def __init__(self, model: str | None = None):
        self.version = model or os.environ.get(
            "SCENETRUTH_LOCAL_MODEL", "mlx-community/Qwen2.5-VL-3B-Instruct-4bit")
        self._m = None
        self._lock = threading.Lock()

    def _load(self):
        if self._m is None:
            try:
                from mlx_vlm import load
                from mlx_vlm.utils import load_config
                model, proc = load(self.version)
                self._m = (model, proc, load_config(self.version))
            except Exception as e:
                raise ModelSkipped(f"local model unavailable: {type(e).__name__}") from e
        return self._m

    def ask(self, task: Task) -> str:
        with self._lock:
            from mlx_vlm import generate
            from mlx_vlm.prompt_utils import apply_chat_template
            model, proc, cfg = self._load()
            prompt = apply_chat_template(proc, cfg, build_prompt(task), num_images=1)
            out = generate(model, proc, prompt, image=[task.image_path],
                           max_tokens=256, temperature=0.0, verbose=False)
            return getattr(out, "text", str(out))


def _rng(seed: int, task: Task) -> random.Random:
    h = hashlib.sha256(f"{seed}:{task.task_id}".encode()).hexdigest()
    return random.Random(int(h[:16], 16))


class RandomBaseline:
    """Seeded, uniform over choices; ints uniform in a plausible range."""
    name = "random"
    cacheable = False

    def __init__(self, seed: int = 0, int_range: tuple[int, int] = (0, 20)):
        self.seed, self.int_range = seed, int_range
        self.version = f"seed{seed}"

    def ask(self, task: Task) -> str:
        r = _rng(self.seed, task)
        if task.answer_type == "choice" and task.choices:
            a = r.choice(task.choices)
        elif task.answer_type == "int":
            lo, hi = self.int_range
            a = str(r.randint(lo, hi))
        else:
            a = "unknown"
        return f"ANSWER: {a}"


class OracleAdapter:
    """Test-only: reads Task.answer. Never registered in the CLI model list."""
    name = "oracle"
    cacheable = False
    version = "v1"

    def __init__(self, error_rate_by=None):
        # optional callable(task)->bool deciding to answer wrongly (for break-point tests)
        self.wrong = error_rate_by

    def ask(self, task: Task) -> str:
        if self.wrong and self.wrong(task):
            return "ANSWER: -999" if task.answer_type == "int" else "ANSWER: wrong"
        return f"ANSWER: {task.answer}"


REGISTRY = {"claude": ClaudeAdapter, "gemini": GeminiAdapter,
            "local": LocalVLMAdapter, "random": RandomBaseline}


def make_adapters(specs: list[str]) -> list:
    """Spec is `kind` or `kind:version`, e.g. claude:claude-sonnet-5-5 or
    local:mlx-community/gemma-4-31b-it-4bit. A versioned spec gets its own result label."""
    out = []
    for spec in specs:
        kind, _, version = spec.partition(":")
        ad = REGISTRY[kind](version) if version and kind != "random" else REGISTRY[kind]()
        ad.kind = kind
        if version:
            ad.name = version.rsplit("/", 1)[-1]
        out.append(ad)
    return out
