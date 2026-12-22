import os
import json
import time
import hashlib
import inspect
import logging
import threading
from collections import OrderedDict

from dotenv import load_dotenv

try:  # httpx ships with google-genai; optional here so unit tests don't need the SDK
    import httpx

    _NETWORK_ERRORS = (httpx.TransportError,)
except ImportError:  # pragma: no cover
    _NETWORK_ERRORS = ()

load_dotenv()
log = logging.getLogger(__name__)

# Tried in this order. Several models on purpose: free-tier quotas and outages hit
# individual models, so the client moves to the next one.
# Override without touching code: GEMINI_MODELS="a,b,c" in .env.
DEFAULT_MODELS = [
    "gemini-3.5-flash-lite",
    "gemini-3.1-flash-lite",
    "gemini-3.5-flash",
]


def configured_models():
    names = [m.strip() for m in os.getenv("GEMINI_MODELS", "").split(",") if m.strip()]
    return names or list(DEFAULT_MODELS)


MODELS = configured_models()

TRANSIENT_HTTP_CODES = (408, 429, 500, 502, 503, 504)


class LLMUnavailableError(Exception):
    """Raised when every model failed or the time budget ran out."""


def parse_json_reply(raw):
    """json.loads that tolerates a ```json fence and treats an empty reply
    (e.g. blocked by a safety filter) as malformed JSON, which is retried."""
    if raw is None or not str(raw).strip():
        raise json.JSONDecodeError("empty reply", "", 0)
    text = str(raw).strip()
    if text.startswith("```"):
        text = text.split("\n", 1)[1] if "\n" in text else ""
        text = text.rsplit("```", 1)[0]
    return json.loads(text)


def is_transient(error):
    """True if retrying the same request might succeed.

    Transient: request timeout / rate limit / server errors / overload / network
    trouble / malformed JSON (regenerating can give valid JSON).
    Permanent: 404 (bad model name), 400 (bad request), 401/403 (bad key),
    missing API key.
    """
    if isinstance(error, (TimeoutError, json.JSONDecodeError) + _NETWORK_ERRORS):
        return True
    return getattr(error, "code", None) in TRANSIENT_HTTP_CODES


def _accepts(adapter, name):
    """Older/external/fake adapters may not take a newer keyword; don't break them."""
    try:
        params = inspect.signature(adapter.complete).parameters
    except (TypeError, ValueError):
        return False
    return name in params or any(p.kind is p.VAR_KEYWORD for p in params.values())


def _accepts_timeout(adapter):
    return _accepts(adapter, "timeout_s")


class GeminiAdapter:
    """Talks to Gemini. Construction never needs an API key or the SDK:
    both are only touched on the first real request, so a missing key becomes a
    normal LLM failure (-> fallback) instead of crashing the app at startup."""

    def __init__(self, model, timeout_s=10):
        self.model = model
        self.timeout_s = timeout_s
        self._client = None

    def _get_client(self):
        if self._client is None:
            api_key = os.getenv("GEMINI_API_KEY")
            if not api_key:
                raise RuntimeError("GEMINI_API_KEY is missing from the environment / .env file")
            from google import genai
            from google.genai import types

            self._client = genai.Client(
                api_key=api_key,
                http_options=types.HttpOptions(timeout=int(self.timeout_s * 1000)),
            )
        return self._client

    def complete(self, prompt, system=None, timeout_s=None, response_schema=None):
        client = self._get_client()
        from google.genai import types

        # Never wait longer than the caller's remaining time budget.
        effective = self.timeout_s if timeout_s is None else min(self.timeout_s, timeout_s)
        extra = {}
        if response_schema is not None:
            # Structured output: Gemini decodes against the schema, so the reply is valid
            # JSON of that shape. response_mime_type alone still let flash-lite emit broken
            # \uXXXX escapes in Arabic text (JSONDecodeError, a wasted attempt each time).
            extra["response_schema"] = response_schema
        config = types.GenerateContentConfig(
            system_instruction=system,
            response_mime_type="application/json",  # ask for JSON output only
            temperature=0.2,
            http_options=types.HttpOptions(timeout=max(1, int(effective * 1000))),  # ms
            **extra,
        )
        resp = client.models.generate_content(
            model=self.model, contents=prompt, config=config
        )
        return resp.text


class LLMClient:
    def __init__(self, adapters=None, retries_per_model=2, backoff_s=1.0, cache_max=256):
        # `is not None`: an explicit empty list means "no adapters", not "use defaults"
        self.adapters = (
            adapters if adapters is not None else [GeminiAdapter(m) for m in MODELS]
        )
        self.retries_per_model = retries_per_model
        self.backoff_s = backoff_s
        self.cache_max = cache_max
        self._cache = OrderedDict()  # LRU: oldest entries are dropped first
        self._lock = threading.Lock()  # the app may serve several requests at once
        self.last_model = None  # which model produced the last answer

    @staticmethod
    def _key(prompt, system, response_schema=None):
        schema = json.dumps(response_schema, sort_keys=True) if response_schema else ""
        return hashlib.sha256(f"{system}||{prompt}||{schema}".encode("utf-8")).hexdigest()

    def _remember(self, key, data):
        with self._lock:
            self._cache[key] = data
            self._cache.move_to_end(key)
            while len(self._cache) > self.cache_max:
                self._cache.popitem(last=False)

    def generate(self, prompt, system=None, use_cache=True, budget_s=15, response_schema=None):
        """Return parsed JSON. NOTE: the cache stores anything that parsed as JSON,
        i.e. replies that have NOT been validated. Callers that validate their
        replies (like MentorEngine) should pass use_cache=False and cache the
        validated result themselves.

        `response_schema` (optional, Gemini schema dict) asks for structured output of
        that shape. Adapters that do not take it are called without it."""
        key = self._key(prompt, system, response_schema)
        if use_cache:
            with self._lock:
                if key in self._cache:
                    self._cache.move_to_end(key)
                    return self._cache[key]

        deadline = time.monotonic() + budget_s
        last_error = None

        for adapter in self.adapters:
            for attempt in range(self.retries_per_model):
                remaining = deadline - time.monotonic()
                if remaining <= 0:
                    raise LLMUnavailableError(
                        f"time budget exhausted; last error: {last_error}"
                    )
                try:
                    # The in-flight request is capped by the remaining budget too.
                    kwargs = {"timeout_s": remaining} if _accepts_timeout(adapter) else {}
                    if response_schema is not None and _accepts(adapter, "response_schema"):
                        kwargs["response_schema"] = response_schema
                    raw = adapter.complete(prompt, system, **kwargs)
                    data = parse_json_reply(raw)
                    self.last_model = getattr(adapter, "model", "fake")
                    if use_cache:
                        self._remember(key, data)
                    return data
                except Exception as e:
                    last_error = e
                    log.warning(
                        "LLM attempt failed (model=%s, attempt=%d): %r",
                        getattr(adapter, "model", "?"), attempt + 1, e,
                    )
                    if not is_transient(e):
                        break  # permanent: retrying is pointless, next model now
                    if attempt < self.retries_per_model - 1:
                        remaining = deadline - time.monotonic()
                        wait = self.backoff_s * (2 ** attempt)
                        time.sleep(max(0, min(wait, remaining)))
            # this model failed; move on to the next one

        raise LLMUnavailableError(str(last_error) if last_error else "no adapters configured")