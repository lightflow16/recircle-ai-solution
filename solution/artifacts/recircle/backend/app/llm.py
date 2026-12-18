"""LLM gateway: OpenAI-compatible client, JSON-mode calls, deterministic fallback,
token / cost accounting and embeddings (remote or local 384-dim hashed).

Every agent goes through `call_json`. If no API key is configured, the call fails or it
times out (20 s), the caller's deterministic fallback output is used and the run is
labelled mode="fallback". Nothing here can change a safety or refund decision: agents
merge LLM output through their own guards.
"""
from __future__ import annotations

import hashlib
import json
import math
import re
import time
from dataclasses import dataclass, field

from . import config

# USD per 1M tokens (approximate public list prices; used for the budget meter only)
PRICES = {
    "gpt-4o-mini": (0.15, 0.60),
    "gpt-4o": (2.50, 10.00),
    "text-embedding-3-small": (0.02, 0.0),
}

_client = None


def client():
    global _client
    if _client is None and config.live_enabled():
        from openai import OpenAI

        _client = OpenAI(api_key=config.LLM_API_KEY, base_url=config.LLM_BASE_URL, timeout=config.LLM_TIMEOUT_S, max_retries=0)
    return _client


def mode() -> str:
    return "live" if config.live_enabled() else "fallback"


def cost(model: str, tokens_in: int, tokens_out: int) -> float:
    p_in, p_out = PRICES.get(model, (0.5, 1.5))
    return round(tokens_in / 1e6 * p_in + tokens_out / 1e6 * p_out, 6)


@dataclass
class CallMeta:
    mode: str = "fallback"
    model: str | None = None
    tokens_in: int = 0
    tokens_out: int = 0
    latency_ms: int = 0
    cost_usd: float = 0.0
    error: str | None = None
    extra: dict = field(default_factory=dict)


def call_json(system_prompt: str, payload: dict, fallback: dict, *, model: str | None = None,
              force_fallback: bool = False) -> tuple[dict, CallMeta]:
    """Ask the model for a JSON object. Returns (output, meta). On any failure returns fallback."""
    t0 = time.perf_counter()
    meta = CallMeta()
    if force_fallback or not config.live_enabled():
        meta.latency_ms = int((time.perf_counter() - t0) * 1000)
        return dict(fallback), meta
    model = model or config.LLM_MODEL
    try:
        resp = client().chat.completions.create(
            model=model,
            response_format={"type": "json_object"},
            temperature=0.2,
            messages=[
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": "Case context (JSON):\n" + json.dumps(payload, default=str)
                 + "\n\nDeterministic baseline proposal you may refine (JSON):\n" + json.dumps(fallback, default=str)
                 + "\n\nRespond with a single JSON object using exactly the output schema in your instructions."},
            ],
        )
        out = json.loads(resp.choices[0].message.content or "{}")
        meta.mode = "live"
        meta.model = model
        meta.tokens_in = resp.usage.prompt_tokens if resp.usage else 0
        meta.tokens_out = resp.usage.completion_tokens if resp.usage else 0
        meta.cost_usd = cost(model, meta.tokens_in, meta.tokens_out)
        meta.latency_ms = int((time.perf_counter() - t0) * 1000)
        return out, meta
    except Exception as exc:  # noqa: BLE001 - any failure degrades to deterministic fallback
        meta.error = f"{type(exc).__name__}: {str(exc)[:200]}"
        meta.latency_ms = int((time.perf_counter() - t0) * 1000)
        return dict(fallback), meta


def vision_findings(image_b64: str, mime: str, label: str) -> tuple[list[str], CallMeta]:
    """Live only: ask the vision model for short visible-condition findings of an uploaded photo."""
    meta = CallMeta()
    if not config.live_enabled():
        return [], meta
    t0 = time.perf_counter()
    try:
        resp = client().chat.completions.create(
            model=config.LLM_VISION_MODEL,
            response_format={"type": "json_object"},
            messages=[
                {"role": "system", "content": "You describe visible condition of returned retail products. Return JSON {\"findings\": [short phrases]}. Describe only what is visible; never certify safety."},
                {"role": "user", "content": [
                    {"type": "text", "text": f"Photo label: {label}. List up to 5 visible condition findings."},
                    {"type": "image_url", "image_url": {"url": f"data:{mime};base64,{image_b64}"}},
                ]},
            ],
        )
        out = json.loads(resp.choices[0].message.content or "{}")
        meta.mode, meta.model = "live", config.LLM_VISION_MODEL
        meta.tokens_in = resp.usage.prompt_tokens if resp.usage else 0
        meta.tokens_out = resp.usage.completion_tokens if resp.usage else 0
        meta.cost_usd = cost(meta.model, meta.tokens_in, meta.tokens_out)
        meta.latency_ms = int((time.perf_counter() - t0) * 1000)
        return [str(f) for f in out.get("findings", [])][:5], meta
    except Exception as exc:  # noqa: BLE001
        meta.error = str(exc)[:200]
        return [], meta


# ---------------------------------------------------------------- embeddings

_TOKEN = re.compile(r"[a-z0-9]+")
_STOP = set("a an the and or of to in on for with is are be by as at from it this that any all must may not no".split())


def _stem(w: str) -> str:
    for suf in ("ing", "ed", "es", "s"):
        if len(w) > 4 and w.endswith(suf):
            return w[: -len(suf)]
    return w


def hashed_embedding(text: str, dim: int = config.EMBED_DIM) -> list[float]:
    """Local deterministic 384-dim hashed bag-of-words (+ bigrams) embedding, L2-normalised."""
    words = [_stem(w) for w in _TOKEN.findall(text.lower()) if w not in _STOP]
    feats = words + [f"{a}_{b}" for a, b in zip(words, words[1:])]
    v = [0.0] * dim
    for f in feats:
        h = int(hashlib.md5(f.encode()).hexdigest(), 16)
        v[h % dim] += 1.0 if (h >> 9) & 1 else -1.0
    n = math.sqrt(sum(x * x for x in v)) or 1.0
    return [x / n for x in v]


def embed(texts: list[str], prefer: str | None = None) -> tuple[list[list[float]], str]:
    """Embed texts. prefer='hashed' forces the local embedding (used to stay in the same
    vector space as stored rows). Returns (vectors, embedding_space)."""
    if prefer != "hashed" and config.live_enabled():
        try:
            resp = client().embeddings.create(model=config.EMBED_MODEL, input=texts, dimensions=config.EMBED_DIM)
            return [d.embedding for d in resp.data], f"remote:{config.EMBED_MODEL}"
        except Exception:  # noqa: BLE001
            pass
    return [hashed_embedding(t) for t in texts], "hashed"
