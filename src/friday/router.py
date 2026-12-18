from __future__ import annotations

import ast
import base64
import json
import os
import re
import threading
import time
from dataclasses import dataclass, field
from typing import Any, Callable

import httpx

from friday.config import Config
from friday.families import Seat
from friday.guardrails import QUALITY_GATE_AGENTS, render as render_guardrails
from friday.governor import BudgetBlocked, Governor
from friday.ledger import Ledger, git_head
from friday.redact import scrub
from friday.registry import Registry
from friday.util import new_run_id, now_iso, write_text

SchemaCheck = Callable[[Any], list[str]]


class RouterError(RuntimeError):
    pass


class CostUnknown(RouterError):
    pass


class SchemaFailure(RouterError):
    def __init__(self, msg: str, run_id: str):
        super().__init__(msg)
        self.run_id = run_id


class ModelUnavailable(RouterError):
    pass


@dataclass
class CallResult:
    run_id: str
    text: str
    data: Any = None
    usd: float = 0.0
    model: str = ""
    finish_reason: str | None = None
    truncated: bool = False
    extra: dict[str, Any] = field(default_factory=dict)


_ARITH = re.compile(r"-?\d+(?:\.\d+)?(?:\s*[-+*/]\s*-?\d+(?:\.\d+)?)+")


def _safe_arith(expr: str) -> float:
    """Evaluate a JSON value that is only numbers and + - * /."""
    def walk(node: ast.AST) -> float:
        if isinstance(node, ast.Constant) and isinstance(node.value, (int, float)) and not isinstance(node.value, bool):
            return float(node.value)
        if isinstance(node, ast.UnaryOp) and isinstance(node.op, (ast.UAdd, ast.USub)):
            n = walk(node.operand)
            return n if isinstance(node.op, ast.UAdd) else -n
        if isinstance(node, ast.BinOp) and isinstance(node.op, (ast.Add, ast.Sub, ast.Mult, ast.Div)):
            a, b = walk(node.left), walk(node.right)
            if isinstance(node.op, ast.Add):
                return a + b
            if isinstance(node.op, ast.Sub):
                return a - b
            if isinstance(node.op, ast.Mult):
                return a * b
            if b == 0:
                raise ValueError("division by zero")
            return a / b
        raise ValueError("not arithmetic")

    return walk(ast.parse(expr, mode="eval").body)


def _fold_arithmetic(text: str) -> str:
    """Replace a bare numeric expression outside strings with its value."""
    out: list[str] = []
    i = 0
    start = 0
    n = len(text)
    in_str = False
    esc = False
    while i < n:
        ch = text[i]
        if in_str:
            if esc:
                esc = False
            elif ch == "\\":
                esc = True
            elif ch == '"':
                in_str = False
            i += 1
            continue
        if ch == '"':
            in_str = True
            i += 1
            continue
        m = _ARITH.match(text, i)
        if m and any(op in m.group(0) for op in "+-*/"):
            try:
                val = _safe_arith(m.group(0))
            except (ValueError, SyntaxError, ZeroDivisionError):
                i += 1
                continue
            out.append(text[start:i])
            rounded = round(val)
            out.append(str(int(rounded)) if abs(val - rounded) < 1e-6 else format(val, ".10g"))
            i = m.end()
            start = i
            continue
        i += 1
    out.append(text[start:])
    return "".join(out)


def _loads(chunk: str) -> Any:
    """Parse the first JSON value. A second value after it is ignored."""
    dec = json.JSONDecoder()
    err: json.JSONDecodeError | None = None
    for candidate in (chunk.strip(), _fold_arithmetic(chunk).strip()):
        try:
            data, _ = dec.raw_decode(candidate)
            return data
        except json.JSONDecodeError as e:
            err = e
    assert err is not None
    raise err


def extract_json(text: str) -> Any:
    fenced = re.findall(r"```(?:json)?\s*(.*?)\s*```", text, re.S)
    for chunk in reversed(fenced):
        try:
            return _loads(chunk)
        except json.JSONDecodeError:
            continue
    starts = [i for i in (text.find("{"), text.find("[")) if i >= 0]
    if not starts:
        raise json.JSONDecodeError("no JSON object found", text, 0)
    return _loads(text[min(starts):])


def http_client(cfg: Config, transport: httpx.BaseTransport | None = None, base_url: str | None = None,
                api_key: str | None = None) -> httpx.Client:
    base = (base_url or os.environ.get("LITELLM_API_BASE") or "").rstrip("/")
    key = api_key if api_key is not None else os.environ.get("LITELLM_API_KEY", "")
    headers = {"Authorization": f"Bearer {key}"} if key else {}
    return httpx.Client(base_url=base or "http://fake.invalid", headers=headers, transport=transport,
                        timeout=httpx.Timeout(cfg.pipeline["timeouts_s"]["chat"]))


class Langfuse:
    def __init__(self) -> None:
        self.pk = os.environ.get("LANGFUSE_PUBLIC_KEY")
        self.sk = os.environ.get("LANGFUSE_SECRET_KEY")
        self.host = (os.environ.get("LANGFUSE_HOST") or "").rstrip("/")

    @property
    def enabled(self) -> bool:
        return bool(self.pk and self.sk and self.host)

    def export(self, row: dict[str, Any], prompt: str, response: str, on_trace: Callable[[str], None]) -> None:
        if not self.enabled:
            return

        def _send() -> None:
            trace_id = row["run_id"]
            auth = base64.b64encode(f"{self.pk}:{self.sk}".encode()).decode()
            ts = now_iso()
            batch = [
                {"id": trace_id + "-t", "type": "trace-create", "timestamp": ts,
                 "body": {"id": trace_id, "name": row.get("agent"),
                          "tags": [str(row.get("agent")), str(row.get("deliverable")), str(row.get("phase"))],
                          "metadata": {"run_id": row["run_id"], "phase": row.get("phase")}}},
                {"id": trace_id + "-g", "type": "generation-create", "timestamp": ts,
                 "body": {"traceId": trace_id, "name": row.get("agent"), "model": row.get("model_returned"),
                          "input": scrub(prompt), "output": scrub(response),
                          "usage": {"input": row.get("tokens_in"), "output": row.get("tokens_out")},
                          "metadata": {"usd": row.get("usd")}}},
            ]
            try:
                r = httpx.post(f"{self.host}/api/public/ingestion", json={"batch": batch},
                               headers={"Authorization": f"Basic {auth}"}, timeout=3.0)
                if r.status_code < 300:
                    on_trace(trace_id)
            except Exception:
                pass

        threading.Thread(target=_send, daemon=True).start()


class Router:
    def __init__(self, cfg: Config, ledger: Ledger, governor: Governor, registry: Registry,
                 client: httpx.Client, seats: dict[str, Seat], *, backoff: list[float] | None = None,
                 live_check: Callable[[], None] | None = None):
        self.cfg = cfg
        self.ledger = ledger
        self.gov = governor
        self.reg = registry
        self.client = client
        self.seats = seats
        self.backoff = backoff if backoff is not None else list(cfg.pipeline["retries"]["backoff_s"])
        self.live_check = live_check
        self.langfuse = Langfuse()
        self.overrides: dict[str, str] = {}

    # ------------------------------------------------------------------
    def model_for(self, role: str) -> str:
        if role in self.overrides:
            return self.overrides[role]
        if role not in self.seats:
            raise RouterError(f"no seat resolved for role {role}")
        return self.seats[role].model

    def _family(self, model: str) -> str:
        return self.cfg.model_index[model]["family"]

    def _evidence_dir(self, run_id: str):
        return self.cfg.paths.evidence / run_id

    def _post(self, model: str, prompt: str, max_out: int, meta: dict[str, Any], timeout: float) -> httpx.Response:
        body = {"model": model, "messages": [{"role": "user", "content": prompt}], "max_tokens": max_out,
                "metadata": meta}
        return self.client.post("/v1/chat/completions", json=body, timeout=timeout)

    def _send_with_retries(self, model: str, prompt: str, max_out: int, meta: dict[str, Any], timeout: float
                           ) -> tuple[httpx.Response | None, int, str | None]:
        retries = 0
        last_err = None
        attempts = 1 + int(self.cfg.pipeline["retries"]["transport_max"])
        for i in range(attempts):
            try:
                resp = self._post(model, prompt, max_out, meta, timeout)
            except httpx.TimeoutException as e:
                last_err = f"timeout: {e}"
                resp = None
            except httpx.TransportError as e:
                last_err = f"transport: {e}"
                resp = None
            if resp is not None:
                if resp.headers.get("x-litellm-response-cost") is not None:
                    return resp, retries, None
                if resp.status_code == 429 or resp.status_code >= 500:
                    last_err = f"http {resp.status_code}"
                else:
                    return resp, retries, None
            if i < attempts - 1:
                retries += 1
                time.sleep(self.backoff[min(i, len(self.backoff) - 1)] if self.backoff else 0)
        return None, retries, last_err

    @staticmethod
    def _model_missing(resp: httpx.Response) -> bool:
        if resp.status_code == 404:
            return True
        if resp.status_code == 400:
            t = resp.text.lower()
            return "model" in t and ("not found" in t or "invalid model" in t or "does not exist" in t)
        return False

    def _record_model_switch(self, run_id: str, from_model: str, to_model: str, resp: httpx.Response, est: Any) -> None:
        """Append token counts whenever a call moves from one model to another."""
        usage: dict[str, Any] = {}
        try:
            usage = resp.json().get("usage") or {}
        except Exception:
            usage = {}
        row = {"at": now_iso(), "run_id": run_id, "from_model": from_model, "to_model": to_model,
               "tokens_in": usage.get("prompt_tokens"), "tokens_out": usage.get("completion_tokens"),
               "estimate_tokens_in": est.in_tokens, "estimate_tokens_out": est.out_tokens}
        path = self.cfg.paths.state / "model_switches.jsonl"
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("a", encoding="utf-8", newline="\n") as handle:
            handle.write(json.dumps(row) + "\n")

    # ------------------------------------------------------------------
    def call(self, agent: str, ctx: dict[str, str], *, deliverable: str | None, phase: str, max_out: int,
             role: str | None = None, template_id: str | None = None, parent_run_id: str | None = None,
             operator: str | None = None, schema: SchemaCheck | None = None, expect_json: bool = False,
             timeout: float | None = None, margin_usd: float = 0.0, ceiling_usd: float | None = None,
             repair: bool = True, model: str | None = None, preamble: bool = True) -> CallResult:
        if self.live_check:
            self.live_check()
        role = role or agent
        tmpl = self.reg.get(template_id) if template_id else self.reg.by_agent(agent)
        prompt = scrub(self.reg.render(tmpl.id, ctx) if preamble else tmpl.render(ctx))
        if agent in QUALITY_GATE_AGENTS or role in QUALITY_GATE_AGENTS:
            prompt = render_guardrails(self.cfg.guardrails) + "\n" + prompt
        model = model or self.model_for(role)
        est = self.gov.estimate(model, len(prompt), max_out)
        run_id = new_run_id()
        commit, dirty = git_head(self.cfg.paths.root)
        base_row = dict(run_id=run_id, parent_run_id=parent_run_id, agent=agent, template_id=tmpl.id,
                        template_version=tmpl.meta["version"], template_sha256=tmpl.sha256, git_commit=commit,
                        git_dirty=dirty, deliverable=deliverable, phase=phase, operator=operator,
                        model_requested=model, family=self._family(model), estimate_usd=est.usd,
                        safety_factor=est.factor, source="router")
        if ceiling_usd is not None and est.usd > ceiling_usd:
            self.ledger.start(**base_row)
            self.ledger.finish(run_id, status="refused_budget", usd=0.0, cost_source="none",
                               finish_reason=f"estimate {est.usd:.4f} over per-call ceiling {ceiling_usd:.2f}")
            raise BudgetBlocked(phase, self.gov.spent(phase), est.usd, ceiling_usd)
        try:
            self.gov.check(phase, est.usd, margin_usd)
        except BudgetBlocked:
            self.ledger.start(**base_row)
            self.ledger.finish(run_id, status="refused_budget", usd=0.0, cost_source="none", finish_reason="envelope")
            raise
        ev = self._evidence_dir(run_id)
        prompt_path = ev / "prompt.md"
        write_text(prompt_path, prompt)
        base_row["prompt_path"] = prompt_path.relative_to(self.cfg.paths.root).as_posix()
        self.ledger.start(**base_row)

        meta = {"friday_agent": agent, "run_id": run_id, "deliverable": deliverable, "phase": phase}
        t_out = timeout or float(self.cfg.pipeline["timeouts_s"]["chat"])
        t0 = time.monotonic()
        resp, retries, err = self._send_with_retries(model, prompt, max_out, meta, t_out)
        if resp is not None and (self._model_missing(resp) or resp.status_code == 429) and role in self.seats \
                and self.seats[role].alternate and role not in self.overrides:
            alt = self.seats[role].alternate
            self.overrides[role] = alt
            self.ledger.finish(run_id, status="failed", usd=0.0, cost_source="none", http_status=resp.status_code,
                               finish_reason=f"model unavailable, switching to alternate {alt}", retries=retries)
            self._record_model_switch(run_id, model, alt, resp, est)
            return self.call(agent, ctx, deliverable=deliverable, phase=phase, max_out=max_out, role=role,
                             template_id=template_id, parent_run_id=run_id, operator=operator, schema=schema,
                             expect_json=expect_json, timeout=timeout, margin_usd=margin_usd,
                             ceiling_usd=ceiling_usd, repair=repair)
        latency_ms = int((time.monotonic() - t0) * 1000)
        if resp is None:
            self.ledger.finish(run_id, status="failed", usd=0.0, cost_source="none", finish_reason=err,
                               retries=retries, latency_ms=latency_ms)
            raise RouterError(f"{agent}: transport failure after {retries} retries: {err}")

        cost_hdr = resp.headers.get("x-litellm-response-cost")
        local_est = bool(self.gov._state().get("local_estimate"))
        if cost_hdr is None and not local_est:
            self.ledger.finish(run_id, status="billed_failed", usd=est.usd, cost_source="estimate",
                               http_status=resp.status_code, finish_reason="no cost header: refused, charged at estimate",
                               retries=retries, latency_ms=latency_ms)
            raise CostUnknown(f"{agent}: response carried no x-litellm-response-cost header")
        usd = float(cost_hdr) if cost_hdr is not None else est.usd
        cost_source = "header" if cost_hdr is not None else "estimate"

        if resp.status_code >= 400:
            self.ledger.finish(run_id, status="billed_failed" if usd else "failed", usd=usd, cost_source=cost_source,
                               http_status=resp.status_code, finish_reason=resp.text[:200], retries=retries,
                               latency_ms=latency_ms)
            raise RouterError(f"{agent}: HTTP {resp.status_code}")
        try:
            payload = resp.json()
            choice = payload["choices"][0]
            text = choice["message"]["content"] or ""
            finish_reason = choice.get("finish_reason")
            usage = payload.get("usage") or {}
        except Exception:
            self.ledger.finish(run_id, status="billed_failed", usd=usd, cost_source=cost_source,
                               http_status=resp.status_code, finish_reason="unusable body", retries=retries,
                               latency_ms=latency_ms)
            raise RouterError(f"{agent}: unusable response body (billed, not retried)")

        resp_path = ev / "response.md"
        write_text(resp_path, scrub(text))
        tin = int(usage.get("prompt_tokens") or 0)
        tout = int(usage.get("completion_tokens") or 0)
        cached = int((usage.get("prompt_tokens_details") or {}).get("cached_tokens") or 0)
        reasoning = int((usage.get("completion_tokens_details") or {}).get("reasoning_tokens") or 0)
        data = None
        errors: list[str] = []
        if expect_json or schema:
            try:
                data = extract_json(text)
                errors = schema(data) if schema else []
            except (json.JSONDecodeError, ValueError) as e:
                errors = [f"invalid JSON: {e}"]
        status = "ok" if not errors else "failed"
        row = dict(status=status, usd=usd, cost_source=cost_source, http_status=resp.status_code,
                   finish_reason=finish_reason, model_returned=payload.get("model") or model,
                   response_id=payload.get("id"), latency_ms=latency_ms, tokens_in=tin, tokens_out=tout,
                   tokens_cached=cached, tokens_reasoning=reasoning,
                   tokens_per_s=round(tout / (latency_ms / 1000), 2) if latency_ms else None,
                   retries=retries, schema_ok=(not errors) if (expect_json or schema) else None,
                   response_path=resp_path.relative_to(self.cfg.paths.root).as_posix())
        finished = self.ledger.finish(run_id, **row)
        self.langfuse.export({**base_row, **finished}, prompt, text,
                             lambda tid: self.ledger.finish(run_id, status=status, langfuse_trace_id=tid))
        result = CallResult(run_id, text, data, usd, model, finish_reason, finish_reason == "length")
        if not errors:
            return result
        if not repair:
            raise SchemaFailure(f"{agent}: output failed schema after repair: {errors[:5]}", run_id)
        return self._repair(agent, role, text, errors, deliverable, phase, run_id, operator, schema, expect_json)

    def _repair(self, agent: str, role: str, bad: str, errors: list[str], deliverable: str | None, phase: str,
                parent: str, operator: str | None, schema: SchemaCheck | None, expect_json: bool) -> CallResult:
        cap_chars = int(self.cfg.pipeline["output_caps"]["repair_input"]) * 4
        err_txt = "\n".join(errors)[: cap_chars // 4]
        body = bad[: cap_chars - len(err_txt)]
        ctx = {"errors": err_txt, "bad_output": body}
        return self.call(agent, ctx, deliverable=deliverable, phase=phase, max_out=self.cfg.pipeline["output_caps"]["draft"],
                         role=role, template_id="REPAIR-001", parent_run_id=parent, operator=operator,
                         schema=schema, expect_json=expect_json, repair=False)
