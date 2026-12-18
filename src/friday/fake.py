"""Fake LiteLLM: the same handler backs an in-process httpx transport and a localhost HTTP server.

Modes: FULL (cost headers, /key/info 200), HEADERS_ONLY (cost headers, /key/info 403),
SPEND_BLIND (no cost headers, /key/info 403). Responses come from tests/golden plus a few dynamic responders.
"""
from __future__ import annotations

import json
import re
import threading
from collections import Counter
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any

import httpx

from friday.checks import HUMAN_CHANGE_KINDS

DEFAULT_MODELS = ["gpt-4o-mini", "gpt-4.1-mini", "claude-3-5-haiku", "claude-sonnet-4", "gemini-2.0-flash",
                  "gemini-2.5-flash", "deepseek-chat", "gpt-5.3-codex"]


class FakeLLM:
    def __init__(self, golden_dir: Path, mode: str = "FULL", key: str | None = "sk-rehearsal",
                 models: list[str] | None = None, cost_usd: float = 0.0021, fail_first_review: set[str] | None = None):
        self.golden = golden_dir
        self.mode = mode
        self.key = key
        self.models = list(models or DEFAULT_MODELS)
        self.cost = cost_usd
        self.fail_first_review = set(fail_first_review if fail_first_review is not None else {"D2"})
        self.counts: Counter = Counter()
        self.calls: list[dict[str, Any]] = []
        self.down = False
        self.drop_cost_once = False
        self.status_queue: list[int] = []
        self.overrides: dict[str, list[str]] = {}
        self.key_spend = 0.0
        self.lock = threading.Lock()

    # ---- canned content ------------------------------------------------------------
    def golden_text(self, agent: str) -> str:
        for ext in (".json", ".md"):
            p = self.golden / f"{agent}{ext}"
            if p.exists():
                return p.read_text(encoding="utf-8")
        raise KeyError(f"no golden output for {agent}")

    def respond(self, agent: str, deliverable: str | None, prompt: str) -> str:
        if agent in self.overrides and self.overrides[agent]:
            return self.overrides[agent].pop(0)
        if agent == "smoke":
            return "OK"
        if agent == "A8":
            return self.review(deliverable or "D1", prompt)
        if agent == "A7":
            return self.d5(prompt)
        if agent == "merge_resolver":
            return self.resolve(prompt)
        return self.golden_text(agent)

    def review(self, d: str, prompt: str) -> str:
        self.counts[("A8", d)] += 1
        n = self.counts[("A8", d)]
        base = (self.golden / "A8_pass.md").read_text(encoding="utf-8")
        m = re.search(r'<<<DATA current_deliverable name="([^"]+)"', prompt)
        name = m.group(1) if m else d
        base = base.replace("Problem & success snapshot", name).replace("D1 (Gate 1)", f"{d}")
        body, block = base.split("```json", 1)
        score = json.loads(block.rsplit("```", 1)[0])
        ups = sorted(set(re.findall(r'"deliverable":\s*"(D[1-5])"', prompt)))
        score["upstream_gates"] = {u: "Verified" for u in ups}
        if ups:
            score["g12_sources_read"]["upstream_consistency"] = "VERIFIED"
            body = body.replace("Not applicable for D1.", "Consistent with " + ", ".join(ups) + " (VERIFIED).")
        failing = d in self.fail_first_review and n == 1
        if failing:
            score.update(overall=84.0, verdict="NOT CUSTOMER-READY — IMPROVEMENT REQUIRED", open_high=1)
            score["gaps"] = [{"id": "GAP-1", "severity": "High", "material": True, "section": "Options compared",
                              "issue": "Options lack a side-by-side comparison of agents, tiers and reversal triggers",
                              "recommended_edit": "Add a comparison table"}]
            body = body.replace("Overall: 92.4 / 100 — CUSTOMER-READY", "Overall: 84.0 / 100 — NOT CUSTOMER-READY — IMPROVEMENT REQUIRED")
        heads = re.search(r"<<<DATA deliverable_headings\n(.*?)\nDATA>>>", prompt, re.S)
        rows = []
        for ln in (heads.group(1).splitlines() if heads else []):
            if not ln.startswith("- "):
                continue
            title = ln[2:].strip()
            if not title or title == "(none)":
                continue
            rating = 1 if failing and title.lower() == "options compared" else 5
            rows.append({"heading": title, "rating": rating})
        if rows:
            score["section_scores"] = rows
            score["overall"] = 84.0 if failing else 92.4
        return body + "```json\n" + json.dumps(score, ensure_ascii=False) + "\n```\n"

    def d5(self, prompt: str) -> str:
        m = re.search(r"<<<DATA ai_vs_human_evidence_table\n(.*?)\nDATA>>>", prompt, re.S)
        rows = json.loads(m.group(1)) if m else []
        human = [r for r in rows if r["kind"] in HUMAN_CHANGE_KINDS]
        ai = [r for r in rows if r["kind"] == "ai_assist"][:5]
        lines = ["# D5 Delivery & risk plan (SYNTHETIC dry-run case)", "",
                 "## 1. Phased roadmap", "", "Phase 1 pilot on one region; phase 2 all regions; phase 3 status page (ASSUMPTION).", "",
                 "## 2. Risks and dependencies", "", "| Id | Risk or dependency | Owner | Mitigation |", "|---|---|---|---|",
                 "| OQ-JUR | Regulator not named | Compliance lead | ASSUMPTION: regulator-neutral controls |",
                 "| OQ-SLA | Contact deadline not stated | Billing operations manager | ASSUMPTION: 1 working day |",
                 "| RK-1 | Ranking bias | Billing operations manager | Analyst reviews top 10 weekly |", "",
                 "## 3. Value", "", "Estimated value: 0.5 FTE released per month (estimated, ASSUMPTION inputs).",
                 "Measured: POC tests T-1 to T-3 passed on synthetic data (measured, D4 evidence EV-1).", "",
                 "## Where AI helped and where human judgement changed the outcome", "",
                 "| Evidence id | Kind | What happened |", "|---|---|---|"]
        for r in human + ai:
            lines.append(f"| {r['id']} | {r['kind']} | {r['what']} |")
        if not human:
            lines.append("")
            lines.append("No human override or edit occurred in this run.")
        return "\n".join(lines) + "\n"

    def resolve(self, prompt: str) -> str:
        files = []
        for m in re.finditer(r"===== (.+?) =====\n(.*?)(?=\n===== |\nDATA>>>)", prompt, re.S):
            path, content = m.group(1).strip(), m.group(2)
            out, keep = [], True
            for ln in content.splitlines():
                if ln.startswith("<<<<<<< "):
                    keep = True
                    continue
                if ln.startswith("=======") and keep is not None:
                    keep = False
                    continue
                if ln.startswith(">>>>>>> "):
                    keep = True
                    continue
                if keep:
                    out.append(ln)
            files.append({"path": path, "content": "\n".join(out) + "\n"})
        return json.dumps({"files": files, "explanation": "kept the branch side, which carries the newer requirement tags"})

    # ---- HTTP ---------------------------------------------------------------------------
    def handle(self, method: str, path: str, headers: dict[str, str], body: bytes) -> tuple[int, dict[str, str], bytes]:
        h = {k.lower(): v for k, v in headers.items()}
        if self.key and h.get("authorization") != f"Bearer {self.key}":
            return 401, {"content-type": "application/json"}, b'{"error":{"message":"invalid key"}}'
        path = path.split("?", 1)[0]
        if method == "GET" and path in ("/v1/models", "/models"):
            return 200, {"content-type": "application/json"}, json.dumps({"data": [{"id": m} for m in self.models]}).encode()
        if method == "GET" and path == "/key/info":
            if self.mode != "FULL":
                return 403, {"content-type": "application/json"}, b'{"error":{"message":"forbidden"}}'
            return 200, {"content-type": "application/json"}, json.dumps(
                {"key": "sk-...", "info": {"spend": round(self.key_spend, 6), "max_budget": 50.0}}).encode()
        if method == "GET" and path in ("/openapi.json", "/health", "/health/liveliness"):
            return 200, {"content-type": "application/json"}, b'{"ok": true}'
        if method == "POST" and path in ("/v1/chat/completions", "/chat/completions"):
            req = json.loads(body or b"{}")
            with self.lock:
                if self.status_queue:
                    code = self.status_queue.pop(0)
                    return code, {"content-type": "application/json"}, json.dumps({"error": {"message": f"injected {code}"}}).encode()
            model = req.get("model")
            if model not in self.models:
                return 404, {"content-type": "application/json"}, json.dumps({"error": {"message": f"model {model} not found"}}).encode()
            meta = req.get("metadata") or {}
            prompt = req["messages"][-1]["content"]
            agent = meta.get("friday_agent", "unknown")
            text = self.respond(agent, meta.get("deliverable"), prompt)
            with self.lock:
                self.calls.append({"agent": agent, "deliverable": meta.get("deliverable"), "model": model})
                n = len(self.calls)
                out_h = {"content-type": "application/json"}
                send_cost = self.mode != "SPEND_BLIND" and not self.drop_cost_once
                self.drop_cost_once = False
                self.key_spend += self.cost
                if send_cost:
                    out_h["x-litellm-response-cost"] = str(self.cost)
                    out_h["x-litellm-key-spend"] = str(round(self.key_spend, 6))
                    out_h["x-litellm-key-max-budget"] = "50.0"
            payload = {"id": f"chatcmpl-fake-{n}", "model": model, "object": "chat.completion",
                       "choices": [{"index": 0, "message": {"role": "assistant", "content": text}, "finish_reason": "stop"}],
                       "usage": {"prompt_tokens": max(1, len(prompt) // 4), "completion_tokens": max(1, len(text) // 4),
                                 "prompt_tokens_details": {"cached_tokens": 0}, "completion_tokens_details": {"reasoning_tokens": 0}}}
            return 200, out_h, json.dumps(payload).encode()
        return 404, {"content-type": "application/json"}, b'{"error":{"message":"no route"}}'

    def transport(self) -> httpx.MockTransport:
        def _h(request: httpx.Request) -> httpx.Response:
            if self.down:
                raise httpx.ConnectError("router down (fake)", request=request)
            code, hdrs, body = self.handle(request.method, request.url.raw_path.decode(), dict(request.headers), request.content)
            return httpx.Response(code, headers=hdrs, content=body)
        return httpx.MockTransport(_h)

    def serve(self, port: int = 0) -> tuple[ThreadingHTTPServer, str]:
        fake = self

        class H(BaseHTTPRequestHandler):
            def _do(self) -> None:
                n = int(self.headers.get("content-length") or 0)
                body = self.rfile.read(n) if n else b""
                code, hdrs, out = fake.handle(self.command, self.path, dict(self.headers), body)
                self.send_response(code)
                for k, v in hdrs.items():
                    self.send_header(k, v)
                self.send_header("content-length", str(len(out)))
                self.end_headers()
                self.wfile.write(out)

            do_GET = _do
            do_POST = _do

            def log_message(self, *args: Any) -> None:
                pass

        srv = ThreadingHTTPServer(("127.0.0.1", port), H)
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        return srv, f"http://127.0.0.1:{srv.server_address[1]}"


def main(argv: list[str] | None = None) -> int:
    """python -m friday.fake --mode FULL --port 4000 (used by the rehearsal and for manual demos)."""
    import argparse
    import time
    ap = argparse.ArgumentParser(prog="friday.fake")
    ap.add_argument("--mode", default="FULL", choices=["FULL", "HEADERS_ONLY", "SPEND_BLIND"])
    ap.add_argument("--port", type=int, default=4000)
    ap.add_argument("--golden", default=str(Path(__file__).resolve().parents[2] / "tests" / "golden"))
    a = ap.parse_args(argv)
    srv, url = FakeLLM(Path(a.golden), mode=a.mode).serve(a.port)
    print(f"fake LiteLLM on {url} mode={a.mode}", flush=True)
    try:
        while True:
            time.sleep(1)
    except KeyboardInterrupt:
        srv.shutdown()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
