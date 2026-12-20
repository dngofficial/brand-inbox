"""Strict Chat Completions transport. Credentials stay on the server."""
from dataclasses import asdict
import hashlib
import http.client
import json
import os
from pathlib import Path
import re
import tempfile
import time

from .loader import strict_json
from .commercial import compare
from .policy import blocked, suspicious
from .schema import SCHEMA, parse_result

PROVIDERS = {
    "adaption": ("api.prod.adaptionlabs.ai", "/api/v1/chat/completions", "ADAPTION_API_KEY", "qwen3.5-397b"),
    "openai": ("api.openai.com", "/v1/chat/completions", "OPENAI_API_KEY", "gpt-4.1-mini"),
}
PROMPT = Path(__file__).with_name("prompts").joinpath("triage.md").read_text(encoding="utf-8")
VALIDATION_RETRY_GUIDANCE = (
    "The previous response failed local validation. Check the exact thread ID, required fields, labels and citations. "
    "Copy each quote verbatim from the cited message body, including punctuation and relative dates. "
    "Every populated deal term must cite a brand message. Use null if only the creator states the term. "
    "A brand saying it initiated a payment does not confirm an invoice amount stated only by the creator."
)


class ProviderError(ValueError):
    pass


class CompletionLimitError(ValueError):
    pass


class ResultValidationError(ValueError):
    pass


def atomic_write(path, content):
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = None
    try:
        with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", dir=path.parent, delete=False) as f:
            tmp = Path(f.name)
            f.write(content)
        os.replace(tmp, path)
    finally:
        if tmp is not None:
            tmp.unlink(missing_ok=True)


class ChatProvider:
    def __init__(self, name, model=None):
        self.name = name
        self.host, self.path, key, default_model = PROVIDERS[name]
        self.key = os.getenv(key, "").strip()
        if not self.key or not re.fullmatch(r"[!-~]+", self.key):
            raise ProviderError(f"Set {key} in the server environment for {name}")
        self.model = model or os.getenv("INBOX_MODEL") or default_model
        if not re.fullmatch(r"[a-zA-Z0-9_.-]{1,128}", self.model):
            raise ProviderError("Use a direct model ID")
        self.prompt = PROMPT
        self.max_completion_tokens = 12_288 if (name, self.model) == ("adaption", "qwen3.5-397b") else 4096
        self.timeout = float(os.getenv("INBOX_TIMEOUT", "60"))
        self.retries = int(os.getenv("INBOX_RETRIES", "1"))
        self.limit = int(os.getenv("INBOX_MAX_CALLS", "0"))
        if not 1 <= self.timeout <= 300 or not 0 <= self.retries <= 2 or self.limit < 0:
            raise ProviderError("Invalid timeout, retries or call cap")
        cache = os.getenv("INBOX_CACHE")
        self.cache = Path(cache) if cache else None
        self.usage = dict(calls=0, cache_hits=0, blocked=0, prompt_tokens=0, completion_tokens=0,
                          cached_tokens=0, usage_reports=0, cost_reports=0, reported_cost_usd=None)

    def request(self, payload):
        conn = http.client.HTTPSConnection(self.host, timeout=self.timeout)
        try:
            conn.request("POST", self.path, payload, {"Content-Type": "application/json",
                                                       "Authorization": "Bearer " + self.key})
            res = conn.getresponse()
            if res.status in (408, 429) or res.status >= 500:
                raise OSError(f"HTTP {res.status}")
            if res.status != 200:
                raise ProviderError(f"{self.name} HTTP {res.status}. Check access, model and schema support.")
            raw = res.read(1_000_001)
            if len(raw) > 1_000_000:
                raise ValueError("Oversize model response")
            return strict_json(raw)
        finally:
            conn.close()

    def completion(self, response):
        usage = response.get("usage") or {}
        if all(type(usage.get(k)) is int and usage[k] >= 0 for k in ("prompt_tokens", "completion_tokens")):
            self.usage["usage_reports"] += 1
            for k in ("prompt_tokens", "completion_tokens"):
                self.usage[k] += usage[k]
            cached = (usage.get("prompt_tokens_details") or {}).get("cached_tokens")
            if type(cached) is int and cached >= 0:
                self.usage["cached_tokens"] += cached
        cost = usage.get("cost")
        if type(cost) in (float, int) and 0 <= cost < 1e9:
            self.usage["cost_reports"] += 1
            self.usage["reported_cost_usd"] = (self.usage["reported_cost_usd"] or 0) + cost
        choice = response["choices"][0]
        msg = choice["message"]
        finish_reason = choice.get("finish_reason")
        if msg.get("refusal") or finish_reason == "content_filter":
            raise ProviderError(f"{self.name} declined the request")
        if finish_reason == "length":
            raise CompletionLimitError(f"completion truncated (max_completion_tokens={self.max_completion_tokens})")
        if finish_reason != "stop" or msg.get("tool_calls") or msg["role"] != "assistant":
            raise ValueError("Incomplete or unexpected completion")
        return strict_json(msg["content"])

    def analyze(self, creator, thread, as_of):
        if suspicious(creator, thread):
            self.usage["blocked"] += 1
            return blocked(thread)
        context = {"as_of": as_of, "days_since_latest": (as_of - thread.latest.sent_at).days,
                   "creator": asdict(creator), "thread": asdict(thread),
                   "fee_check": compare(creator,thread)}
        record = json.dumps(context, ensure_ascii=False, default=str)
        if len(record) > 120000:
            raise ProviderError("Thread context exceeds 120000 characters")
        body = {"model": self.model, "max_completion_tokens": self.max_completion_tokens, "store": False,
                "messages": [{"role": "system", "content": self.prompt}, {"role": "user", "content": record}],
                "response_format": {"type": "json_schema", "json_schema": {
                    "name": "brand_triage", "strict": True, "schema": SCHEMA}}}
        payload = json.dumps(body, ensure_ascii=False, sort_keys=True).encode()
        identity = f"{self.name}/{self.model}"
        def parse(data):
            return parse_result(data, creator, thread, as_of, identity)
        if self.cache:
            digest = hashlib.sha256(b"v1:" + self.name.encode() + payload).hexdigest()
            path = self.cache / (digest + ".json")
            if path.is_file():
                result = parse(strict_json(path.read_bytes()))
                self.usage["cache_hits"] += 1
                return result
        for attempt in range(self.retries + 1):
            if self.limit and self.usage["calls"] >= self.limit:
                raise ProviderError("INBOX_MAX_CALLS reached before batch completion")
            self.usage["calls"] += 1
            try:
                data = self.completion(self.request(payload))
                try:
                    result = parse(data)
                except ValueError as exc:
                    raise ResultValidationError(str(exc)) from exc
                break
            except ProviderError:
                raise
            except (OSError, http.client.HTTPException, ValueError, KeyError, IndexError,
                    TypeError, AttributeError, RecursionError) as exc:
                if attempt == self.retries:
                    if isinstance(exc, CompletionLimitError):
                        reason = str(exc)
                    elif isinstance(exc, ResultValidationError):
                        reason = f"invalid or ungrounded response ({exc})"
                    elif isinstance(exc, (OSError, http.client.HTTPException)):
                        reason = "transport failure"
                    else:
                        reason = "invalid or ungrounded response"
                    raise ProviderError(f"{self.name} {reason} for {thread.id} after {attempt+1} attempt(s)") from None
                if isinstance(exc, ResultValidationError):
                    # Keep the cache key tied to the original request so a corrected result is reusable.
                    body["messages"][0]["content"] = self.prompt + "\n\n" + VALIDATION_RETRY_GUIDANCE
                    payload = json.dumps(body, ensure_ascii=False, sort_keys=True).encode()
                time.sleep(0.5 * (2 ** attempt))
        if self.cache:
            atomic_write(path, json.dumps(data, ensure_ascii=False, allow_nan=False))
        return result
