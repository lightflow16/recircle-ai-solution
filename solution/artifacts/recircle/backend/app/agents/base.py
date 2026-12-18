"""Shared agent plumbing: prompt loading and the guarded LLM call.

Pattern for every agent:
  1. compute a deterministic fallback output from case facts (always available);
  2. in live mode, ask the model to refine it under the agent's system prompt (JSON mode);
  3. pass the model output through the agent's guard, which re-imposes every field that is
     owned by a deterministic service (safety gate, calculator, refund policy, evidence check).
"""
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

from .. import llm

PROMPTS = Path(__file__).parent / "prompts"


@lru_cache(maxsize=None)
def prompt(agent_id: str) -> str:
    return (PROMPTS / f"{agent_id}.md").read_text()


@dataclass
class AgentResult:
    output: dict
    summary: str
    meta: llm.CallMeta


def invoke(agent_id: str, payload: dict, fallback: dict, guard, force_fallback: bool = False, model: str | None = None):
    raw, meta = llm.call_json(prompt(agent_id), payload, fallback, model=model, force_fallback=force_fallback)
    if meta.mode == "live":
        try:
            out = guard(raw, fallback)
        except Exception as exc:  # malformed model output -> deterministic fallback, labelled as such
            out, meta.mode, meta.error = fallback, "fallback", f"guard rejected output: {exc}"
    else:
        out = fallback
    return out, meta


def as_list(v) -> list[str]:
    if isinstance(v, list):
        return [str(x) for x in v][:8]
    return []
