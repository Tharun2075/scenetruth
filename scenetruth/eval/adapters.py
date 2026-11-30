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
        # optional append-only USD ledger (SCENETRUTH_CLAUDE_LEDGER): the cap then holds across runs
        self.ledger = os.environ.get("SCENETRUTH_CLAUDE_LEDGER")
        self._prior = 0.0
        if self.ledger and os.path.exists(self.ledger):
            import json
            with open(self.ledger) as f:
                self._prior = sum(json.loads(l).get("usd", 0.0) for l in f if l.strip())

    @property
    def spend(self) -> float:
        pi, po = PRICES.get(self.version, (4.0, 20.0))
        return (self.tokens_in * pi + self.tokens_out * po) / 1e6

    def _record(self, task: Task, tin: int, tout: int) -> None:
        if not self.ledger:
            return
        import json
        pi, po = PRICES.get(self.version, (4.0, 20.0))
        with open(self.ledger, "a") as f:
            f.write(json.dumps({"ts": time.time(), "model": self.version, "task_id": task.task_id,
                                "in": tin, "out": tout, "usd": (tin * pi + tout * po) / 1e6}) + "\n")

    def _c(self):
        if self._client is None:
            key = os.environ.get("ANTHROPIC_API_KEY")
            if not key:
                raise ModelSkipped("ANTHROPIC_API_KEY not set")
            import anthropic
            self._client = anthropic.Anthropic(api_key=key, max_retries=self.max_retries)
        return self._client

    def ask(self, task: Task) -> str:
        if self._prior + self.spend >= self.cap:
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
            self._record(task, r.usage.input_tokens, r.usage.output_tokens)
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


# Vertex AI list prices, USD per 1M tokens (input, output), global endpoint, read 2026-11-29.
# Thinking tokens bill as output. Sources: cloud.google.com/vertex-ai/generative-ai/pricing
# and cloud.google.com/model-garden/partner-models/pricing.
VERTEX_PRICES = {"gemini-4-neon": (3.0, 15.0), "gemini-4-hydrogen": (1.5, 7.5),
                 "gemini-3.8-flash": (0.75, 3.75), "gemini-3.1-pro-preview": (2.0, 12.0),
                 "meta/llama-4-maverick-17b-128e-instruct-maas": (0.35, 1.15),
                 "google/gemma-4-26b-a4b-it-maas": (0.15, 0.60),
                 "openai/gpt-oss-120b-maas": (0.09, 0.36)}
VERTEX_TEXT_ONLY = {"openai/gpt-oss-120b-maas"}  # no image input: a text-only baseline
VERTEX_MAAS_LOCATION = {"meta/": "us-east5", "openai/": "global", "google/": "global"}
USD_INR = float(os.environ.get("SCENETRUTH_USD_INR", "85"))


def _gcloud_token(account: str) -> str:
    import subprocess
    cmd = ["gcloud", "auth", "print-access-token"] + ([f"--account={account}"] if account else [])
    return subprocess.run(cmd, capture_output=True, text=True, check=True).stdout.strip()


class VertexAdapter:
    """Vertex AI: Gemini ids via google-genai (vertexai=True); `publisher/model` ids via the
    OpenAI-compatible MaaS endpoint. Spend is estimated from token counts x VERTEX_PRICES and
    kept in an append-only ledger, so the INR cap holds across resumed runs."""
    name = "vertex"
    cacheable = True
    token_ttl = 45 * 60

    def __init__(self, model: str | None = None, max_retries: int = 6, base_delay: float = 4.0,
                 token_fn=None, http_post=None, ledger: str | None = None):
        self.version = model or os.environ.get("SCENETRUTH_VERTEX_MODEL", "gemini-3.8-flash")
        self.project = os.environ.get("SCENETRUTH_VERTEX_PROJECT", "scenetruth-eval-1129")
        self.account = os.environ.get("SCENETRUTH_VERTEX_ACCOUNT", "")  # "" = gcloud active account
        self.cap_inr = float(os.environ.get("SCENETRUTH_VERTEX_CAP_INR", "2000"))
        self.ledger = ledger or os.environ.get("SCENETRUTH_VERTEX_LEDGER", "out/vertex-ledger.jsonl")
        self.text_only = self.version in VERTEX_TEXT_ONLY
        self.max_retries, self.base_delay = max_retries, base_delay
        self._token_fn = token_fn or (lambda: _gcloud_token(self.account))
        self._post = http_post
        self._tok, self._tok_at = None, 0.0
        self._client = None
        self._lock = threading.Lock()
        self._spent_inr = self._ledger_total()

    # ---- spend ledger -------------------------------------------------------------
    def _ledger_total(self) -> float:
        import json
        if not os.path.exists(self.ledger):
            return 0.0
        with open(self.ledger) as f:
            return sum(json.loads(l).get("inr", 0.0) for l in f if l.strip())

    def cost_inr(self, tin: int, tout: int) -> float:
        pi, po = VERTEX_PRICES.get(self.version, (4.0, 20.0))  # unknown id: priced high
        return (tin * pi + tout * po) / 1e6 * USD_INR

    @property
    def spent_inr(self) -> float:
        return self._spent_inr

    def _record(self, task: Task, tin: int, tout: int, latency: float) -> None:
        import json
        inr = self.cost_inr(tin, tout)
        with self._lock:
            self._spent_inr += inr
            d = os.path.dirname(self.ledger)
            if d:
                os.makedirs(d, exist_ok=True)
            with open(self.ledger, "a") as f:
                f.write(json.dumps({"ts": time.time(), "model": self.version, "task_id": task.task_id,
                                    "in": tin, "out": tout, "latency_s": round(latency, 3),
                                    "inr": inr}) + "\n")

    # ---- auth ---------------------------------------------------------------------
    def _token(self) -> str:
        with self._lock:
            if self._tok is None or time.time() - self._tok_at > self.token_ttl:
                try:
                    self._tok, self._tok_at = self._token_fn(), time.time()
                except Exception as e:
                    raise ModelSkipped(f"vertex auth: {type(e).__name__}") from e
                self._client = None
            return self._tok

    def _genai(self):
        tok = self._token()
        with self._lock:  # one shared client; a second one racing in gets closed under the first
            if self._client is None:
                from google import genai
                from google.oauth2.credentials import Credentials
                self._client = genai.Client(vertexai=True, project=self.project, location="global",
                                            credentials=Credentials(tok))
            return self._client

    # ---- calls --------------------------------------------------------------------
    def _ask_gemini(self, task: Task) -> tuple[str, int, int]:
        from google.genai import types as gt
        contents = [build_prompt(task)]
        if not self.text_only:
            mt, _ = _img_b64(task.image_path)
            with open(task.image_path, "rb") as f:
                contents.insert(0, gt.Part.from_bytes(data=f.read(), mime_type=mt))
        r = self._genai().models.generate_content(
            model=self.version, contents=contents, config=gt.GenerateContentConfig(temperature=0))
        u = r.usage_metadata
        tin = getattr(u, "prompt_token_count", 0) or 0
        tout = (getattr(u, "candidates_token_count", 0) or 0) + (getattr(u, "thoughts_token_count", 0) or 0)
        return r.text or "", tin, tout

    def _maas_url(self) -> str:
        loc = next((v for k, v in VERTEX_MAAS_LOCATION.items() if self.version.startswith(k)), "global")
        host = "aiplatform.googleapis.com" if loc == "global" else f"{loc}-aiplatform.googleapis.com"
        return (f"https://{host}/v1/projects/{self.project}/locations/{loc}"
                "/endpoints/openapi/chat/completions")

    def _ask_maas(self, task: Task) -> tuple[str, int, int]:
        content = [{"type": "text", "text": build_prompt(task)}]
        if not self.text_only:
            mt, data = _img_b64(task.image_path)
            content.insert(0, {"type": "image_url", "image_url": {"url": f"data:{mt};base64,{data}"}})
        body = {"model": self.version, "temperature": 0, "max_tokens": 4096,
                "messages": [{"role": "user", "content": content}]}
        headers = {"Authorization": f"Bearer {self._token()}", "Content-Type": "application/json"}
        status, j = (self._post or _http_post_json)(self._maas_url(), body, headers)
        if status != 200:
            raise RuntimeError(f"HTTP {status}: {str(j)[:200]}")
        u = j.get("usage") or {}
        msg = (j.get("choices") or [{}])[0].get("message") or {}
        return msg.get("content") or "", u.get("prompt_tokens", 0), u.get("completion_tokens", 0)

    def ask(self, task: Task) -> str:
        if self._spent_inr >= self.cap_inr:
            raise ModelSkipped(f"vertex spend cap {self.cap_inr:.0f} INR reached")
        call = self._ask_maas if "/" in self.version else self._ask_gemini
        for attempt in range(self.max_retries + 1):
            t0 = time.time()
            try:
                text, tin, tout = call(task)
            except ModelSkipped:
                raise
            except Exception as e:
                msg = str(e)
                if "429" in msg or "RESOURCE_EXHAUSTED" in msg or "HTTP 503" in msg:
                    if attempt == self.max_retries:
                        raise ModelSkipped("vertex 429 after backoff") from e
                    time.sleep(self.base_delay * 2 ** attempt)
                    continue
                if "401" in msg or "UNAUTHENTICATED" in msg:
                    with self._lock:
                        self._tok = None
                    if attempt < self.max_retries:
                        continue
                raise
            self._record(task, tin, tout, time.time() - t0)
            return text
        raise ModelSkipped("vertex")


def _http_post_json(url: str, body: dict, headers: dict) -> tuple[int, dict]:
    import json
    import urllib.error
    import urllib.request
    req = urllib.request.Request(url, data=json.dumps(body).encode(), headers=headers, method="POST")
    try:
        with urllib.request.urlopen(req, timeout=180) as r:
            return r.status, json.loads(r.read())
    except urllib.error.HTTPError as e:
        try:
            return e.code, json.loads(e.read())
        except Exception:
            return e.code, {}


class LocalVLMAdapter:
    """Qwen2.5-VL via mlx-vlm (Apache-2.0). Serialised: one Metal model, one lock."""
    name = "local"
    cacheable = True

    def __init__(self, model: str | None = None):
        self.version = model or os.environ.get(
            "SCENETRUTH_LOCAL_MODEL", "mlx-community/Qwen2.5-VL-3B-Instruct-4bit")
        self.max_tokens = int(os.environ.get("SCENETRUTH_LOCAL_MAX_TOKENS", "256"))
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
                           max_tokens=self.max_tokens, temperature=0.0, verbose=False)
            return getattr(out, "text", str(out))


class CpuVLMAdapter:
    """SmolVLM-500M-Instruct (Apache-2.0) via transformers on CPU: the keyless local model in Docker.
    Weights are baked into the image at build (scripts/fetch_cpu_vlm.py); runs offline."""
    name = "smolvlm"
    cacheable = True
    DEFAULT = "HuggingFaceTB/SmolVLM-500M-Instruct"
    REVISION = "753c1752602b5e739af7a7fa6947a635051897a3"

    def __init__(self, model: str | None = None):
        self.version = model or os.environ.get("SCENETRUTH_CPU_MODEL", self.DEFAULT)
        self.max_tokens = int(os.environ.get("SCENETRUTH_CPU_MAX_TOKENS", "24"))
        self._m = None
        self._lock = threading.Lock()

    def _load(self):
        if self._m is None:
            try:
                import torch
                from transformers import AutoModelForImageTextToText, AutoProcessor
                rev = self.REVISION if self.version == self.DEFAULT else None
                proc = AutoProcessor.from_pretrained(self.version, revision=rev)
                model = AutoModelForImageTextToText.from_pretrained(
                    self.version, revision=rev, dtype=torch.float32).eval()
                self._m = (torch, model, proc)
            except Exception as e:
                raise ModelSkipped(f"cpu model unavailable: {type(e).__name__}") from e
        return self._m

    def ask(self, task: Task) -> str:
        with self._lock:
            from PIL import Image
            torch, model, proc = self._load()
            # a 500M model copies "<x>" from the shared template: ask it plainly, answer only
            hint = {"int": "Answer with a single number only.",
                    "choice": "Answer with exactly one of the options only."}.get(task.answer_type, "")
            opts = f"\nOptions: {', '.join(task.choices)}" if task.answer_type == "choice" and task.choices else ""
            text = f"{task.question}{opts}\n{hint}"
            msgs = [{"role": "user", "content": [{"type": "image"}, {"type": "text", "text": text}]}]
            prompt = proc.apply_chat_template(msgs, add_generation_prompt=True)
            with Image.open(task.image_path) as im:
                inputs = proc(text=prompt, images=[im.convert("RGB")], return_tensors="pt")
            with torch.inference_mode():
                ids = model.generate(**inputs, max_new_tokens=self.max_tokens, do_sample=False)
            out = proc.batch_decode(ids[:, inputs["input_ids"].shape[1]:], skip_special_tokens=True)[0]
            line = out.strip().splitlines()[0].strip().rstrip(".") if out.strip() else ""
            return f"ANSWER: {line.removeprefix('Answer:').strip()}"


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


# USD per 1M tokens (in, out), us-east-1 on-demand standard, AWS Price List offer AmazonBedrock
# (publication 2026-11-06): AWS-sold, so promotional credits cover them (no Marketplace).
BEDROCK_PRICES = {
    "qwen.qwen3-vl-235b-a22b": (0.53, 2.66),
    "google.gemma-3-4b-it": (0.04, 0.08),
    "google.gemma-3-27b-it": (0.23, 0.38),
    "mistral.mistral-large-3-675b-instruct": (0.50, 1.50),
    "moonshotai.kimi-k2.5": (0.60, 3.00),
    "openai.gpt-oss-120b-1:0": (0.15, 0.60),
}
BEDROCK_TEXT_ONLY = {"openai.gpt-oss-120b-1:0"}
BEDROCK_RETRY = {"ThrottlingException", "ServiceUnavailableException", "ModelNotReadyException",
                 "InternalServerException", "ModelTimeoutException"}


def _bedrock_client(region: str):
    """boto3 bedrock-runtime. Default: the standard AWS credential chain (env vars, ~/.aws, role).
    If SCENETRUTH_BEDROCK_KEY_ID is set, the matching secret is read per process via the
    `secret-get` helper and never printed or written."""
    import subprocess
    import boto3
    from botocore.config import Config
    cfg = Config(read_timeout=300, retries={"max_attempts": 1}, max_pool_connections=32)
    key_id = os.environ.get("SCENETRUTH_BEDROCK_KEY_ID", "")
    if not key_id:
        return boto3.client("bedrock-runtime", region_name=region, config=cfg)
    secret = subprocess.run(["secret-get", os.environ.get("SCENETRUTH_BEDROCK_SECRET_SERVICE", "aws-thatched-bedrock"),
                             key_id], capture_output=True, text=True, check=True).stdout.strip()
    return boto3.client("bedrock-runtime", region_name=region, aws_access_key_id=key_id,
                        aws_secret_access_key=secret, config=cfg)


class BedrockAdapter:
    """AWS Bedrock Converse API (`bedrock:<modelId>`). The image goes in as raw bytes; spend is
    token counts x BEDROCK_PRICES in an append-only USD ledger, so the cap holds across runs."""
    name = "bedrock"
    cacheable = True

    def __init__(self, model: str | None = None, max_retries: int = 8, base_delay: float = 2.0,
                 client=None, ledger: str | None = None, max_tokens: int | None = None):
        self.version = model or os.environ.get("SCENETRUTH_BEDROCK_MODEL", "qwen.qwen3-vl-235b-a22b")
        self.region = os.environ.get("SCENETRUTH_BEDROCK_REGION", "us-east-1")
        self.cap_usd = float(os.environ.get("SCENETRUTH_BEDROCK_CAP_USD", "40"))
        self.ledger = ledger or os.environ.get("SCENETRUTH_BEDROCK_LEDGER", "out/bedrock-ledger.jsonl")
        self.text_only = self.version in BEDROCK_TEXT_ONLY
        max_tokens = max_tokens or int(os.environ.get("SCENETRUTH_BEDROCK_MAX_TOKENS", "2048"))
        self.max_retries, self.base_delay, self.max_tokens = max_retries, base_delay, max_tokens
        # a cached answer cut off at a smaller maxTokens is asked again, not reused
        self.reask_unparsed = max_tokens > 2048
        self._client = client
        self._lock = threading.Lock()
        self._spent_usd = self._ledger_total()

    def _ledger_total(self) -> float:
        import json
        if not os.path.exists(self.ledger):
            return 0.0
        with open(self.ledger) as f:
            return sum(json.loads(l).get("usd", 0.0) for l in f if l.strip())

    def cost_usd(self, tin: int, tout: int) -> float:
        pi, po = BEDROCK_PRICES.get(self.version, (5.0, 25.0))  # unknown id: priced high
        return (tin * pi + tout * po) / 1e6

    @property
    def spent_usd(self) -> float:
        return self._spent_usd

    def _record(self, task: Task, tin: int, tout: int, latency: float) -> None:
        import json
        usd = self.cost_usd(tin, tout)
        with self._lock:
            self._spent_usd += usd
            d = os.path.dirname(self.ledger)
            if d:
                os.makedirs(d, exist_ok=True)
            with open(self.ledger, "a") as f:
                f.write(json.dumps({"ts": time.time(), "model": self.version, "task_id": task.task_id,
                                    "in": tin, "out": tout, "latency_s": round(latency, 3),
                                    "usd": usd}) + "\n")

    def _rt(self):
        with self._lock:
            if self._client is None:
                try:
                    self._client = _bedrock_client(self.region)
                except Exception as e:
                    raise ModelSkipped(f"bedrock auth: {type(e).__name__}") from e
            return self._client

    def ask(self, task: Task) -> str:
        if self._spent_usd >= self.cap_usd:
            raise ModelSkipped(f"bedrock spend cap reached: {self._spent_usd:.2f} >= {self.cap_usd:.0f} USD")
        content = [{"text": build_prompt(task)}]
        if not self.text_only:
            mt, _ = _img_b64(task.image_path)
            with open(task.image_path, "rb") as f:
                content.insert(0, {"image": {"format": mt.split("/")[-1].replace("jpg", "jpeg"),
                                             "source": {"bytes": f.read()}}})
        rt = self._rt()
        for attempt in range(self.max_retries + 1):
            t0 = time.time()
            try:
                r = rt.converse(modelId=self.version, messages=[{"role": "user", "content": content}],
                                inferenceConfig={"temperature": 0.0, "maxTokens": self.max_tokens})
            except Exception as e:
                code = getattr(e, "response", {}).get("Error", {}).get("Code", type(e).__name__)
                if code in BEDROCK_RETRY and attempt < self.max_retries:
                    time.sleep(self.base_delay * 2 ** attempt * (0.5 + random.random()))
                    continue
                if code in BEDROCK_RETRY or code in ("AccessDeniedException", "ValidationException"):
                    raise ModelSkipped(f"bedrock {code}: {str(e)[:200]}") from e
                raise
            u = r.get("usage", {})
            self._record(task, u.get("inputTokens", 0), u.get("outputTokens", 0), time.time() - t0)
            parts = r["output"]["message"]["content"]
            return "".join(p.get("text", "") for p in parts)
        raise ModelSkipped("bedrock retries exhausted")


REGISTRY = {"claude": ClaudeAdapter, "gemini": GeminiAdapter, "vertex": VertexAdapter,
            "bedrock": BedrockAdapter,
            "local": LocalVLMAdapter, "cpu": CpuVLMAdapter, "random": RandomBaseline}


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
