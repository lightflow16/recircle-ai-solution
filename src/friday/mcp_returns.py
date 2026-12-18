# REQ-054
"""Retailer returns & reverse-logistics MCP endpoint (REQ-054).

The retailer publishes one MCP endpoint that four audiences consume, each
scoped to the tools its work needs:

- ``retailer`` (the company itself): every tool, including
  ``fresh_order_recommendation`` — how much fresh stock to order once
  expected returns and resellable returns are netted off.
- ``third_party_logistics``: volumes, pipeline status and pickup ageing.
- ``insurer``: transit damage / post-return loss exposure and disposition.
- ``regulator`` (regulatory authority): aggregate compliance only.

Privacy by design: tools return aggregates only. The underlying records
carry no names, addresses, payment data or free text, and no tool returns
row-level records to any audience.

Transport: MCP JSON-RPC 2.0 (protocol 2024-11-05) over stdio, or streamable
HTTP (``POST /mcp``, ``GET /health``). Standard library only, so the server
the pipeline emits into a POC (``poc/mcp/server.py``) runs anywhere Python
runs, with no credentials and no real systems. Data is a deterministic
seeded synthetic set until a live feed replaces ``generate_returns``.

Run it:  ``python -m friday.mcp_returns --http --port 8793``
         ``python -m friday.mcp_returns``            (stdio)
Emit it: ``python -m friday.mcp_returns --emit poc/mcp``
"""
from __future__ import annotations

import hashlib
import inspect
import json
import math
import random
from pathlib import Path
from typing import Any

PROTOCOL_VERSION = "2024-11-05"
SERVER_NAME = "retailer-returns-reverse-logistics"
DEFAULT_SEED = 184851

AUDIENCES = ("retailer", "third_party_logistics", "insurer", "regulator")

# Audience -> tools it may call. Anything not listed is refused, not hidden.
AUDIENCE_TOOLS: dict[str, tuple[str, ...]] = {
    "retailer": ("returns_summary", "return_rate_by_dimension", "reverse_logistics_pipeline",
                 "disposition_economics", "insurance_exposure", "compliance_report",
                 "fresh_order_recommendation"),
    "third_party_logistics": ("returns_summary", "return_rate_by_dimension",
                              "reverse_logistics_pipeline"),
    "insurer": ("returns_summary", "disposition_economics", "insurance_exposure"),
    "regulator": ("returns_summary", "return_rate_by_dimension", "compliance_report"),
}

_CATEGORIES = {  # category: (base return rate, avg unit value, resellable share of returns)
    "apparel": (0.28, 45.0, 0.72), "footwear": (0.24, 70.0, 0.68),
    "electronics": (0.11, 220.0, 0.45), "home": (0.13, 85.0, 0.55),
    "beauty": (0.09, 30.0, 0.30),
}
_REGIONS = ("north", "south", "east", "west")
_CHANNELS = ("online", "store", "marketplace")
_REASONS = ("size_fit", "changed_mind", "damaged", "defective", "late_delivery", "wrong_item")
_DISPOSITIONS = ("resell", "refurbish", "repair", "recycle", "write_off")
_STATUSES = ("label_created", "picked_up", "in_transit", "received", "inspected", "disposed")


# --------------------------------------------------------------------------- dataset
def generate_returns(seed: int = DEFAULT_SEED, orders: int = 600) -> list[dict[str, Any]]:
    """Deterministic synthetic orders with returns. No PII fields exist to leak."""
    rng = random.Random(seed)
    records: list[dict[str, Any]] = []
    for i in range(orders):
        category = rng.choice(list(_CATEGORIES))
        rate, value, _resell = _CATEGORIES[category]
        units = rng.randint(1, 4)
        returned = sum(1 for _ in range(units) if rng.random() < rate)
        rec: dict[str, Any] = {
            "order_ref": "ORD-" + hashlib.sha1(f"{seed}:{i}".encode()).hexdigest()[:10].upper(),
            "category": category, "region": rng.choice(_REGIONS),
            "channel": rng.choice(_CHANNELS), "units_ordered": units,
            "units_returned": returned, "unit_value": value,
            "value_band": "high" if value >= 100 else ("mid" if value >= 50 else "low"),
            "reason": None, "disposition": None, "logistics_status": None,
            "pickup_delay_days": None, "transit_damage": False, "claim_value": 0.0,
            "docs_complete": None,
        }
        if returned:
            reason = rng.choice(_REASONS)
            rec["reason"] = reason
            rec["disposition"] = rng.choices(
                _DISPOSITIONS, weights=[55, 15, 12, 10, 8])[0]
            rec["logistics_status"] = rng.choice(_STATUSES)
            rec["pickup_delay_days"] = round(rng.uniform(0.5, 9.0), 1)
            rec["transit_damage"] = reason == "damaged" or rng.random() < 0.04
            rec["claim_value"] = round(returned * value * (0.6 if rec["transit_damage"] else 0.15), 2)
            rec["docs_complete"] = rng.random() < 0.93
        records.append(rec)
    return records


def _rate(returned: float, ordered: float) -> float:
    return round(returned / ordered, 4) if ordered else 0.0


# --------------------------------------------------------------------------- analytics (tools)
def returns_summary(records: list[dict[str, Any]], args: dict[str, Any]) -> dict[str, Any]:
    ordered = sum(r["units_ordered"] for r in records)
    returned = sum(r["units_returned"] for r in records)
    by_category = {}
    for cat in _CATEGORIES:
        sub = [r for r in records if r["category"] == cat]
        by_category[cat] = {
            "units_ordered": sum(r["units_ordered"] for r in sub),
            "units_returned": sum(r["units_returned"] for r in sub),
            "return_rate": _rate(sum(r["units_returned"] for r in sub),
                                 sum(r["units_ordered"] for r in sub)),
        }
    return {"units_ordered": ordered, "units_returned": returned,
            "return_rate": _rate(returned, ordered), "orders": len(records),
            "by_category": by_category, "aggregate_only": True}


def return_rate_by_dimension(records: list[dict[str, Any]], args: dict[str, Any]) -> dict[str, Any]:
    dim = str(args.get("dimension") or "category")
    if dim not in ("category", "region", "channel", "reason"):
        raise ValueError("dimension must be one of category, region, channel, reason")
    groups: dict[str, dict[str, float]] = {}
    for r in records:
        key = r.get(dim) or "none"
        g = groups.setdefault(key, {"units_ordered": 0, "units_returned": 0})
        g["units_ordered"] += r["units_ordered"]
        g["units_returned"] += r["units_returned"]
    return {"dimension": dim, "groups": {
        k: {**v, "return_rate": _rate(v["units_returned"], v["units_ordered"])}
        for k, v in sorted(groups.items())}, "aggregate_only": True}


def reverse_logistics_pipeline(records: list[dict[str, Any]], args: dict[str, Any]) -> dict[str, Any]:
    rets = [r for r in records if r["units_returned"]]
    by_status = {s: sum(r["units_returned"] for r in rets if r["logistics_status"] == s)
                 for s in _STATUSES}
    delays = [r["pickup_delay_days"] for r in rets if r["pickup_delay_days"] is not None]
    by_region: dict[str, int] = {}
    for r in rets:
        by_region[r["region"]] = by_region.get(r["region"], 0) + r["units_returned"]
    return {"returned_units_in_pipeline": sum(by_status.values()), "by_status": by_status,
            "by_region": dict(sorted(by_region.items())),
            "avg_pickup_delay_days": round(sum(delays) / len(delays), 2) if delays else 0.0,
            "pickups_over_5_days": sum(1 for d in delays if d > 5), "aggregate_only": True}


def disposition_economics(records: list[dict[str, Any]], args: dict[str, Any]) -> dict[str, Any]:
    out: dict[str, dict[str, Any]] = {}
    for disp in _DISPOSITIONS:
        sub = [r for r in records if r.get("disposition") == disp]
        units = sum(r["units_returned"] for r in sub)
        factor = {"resell": 0.85, "refurbish": 0.55, "repair": 0.4,
                  "recycle": 0.08, "write_off": 0.0}[disp]
        out[disp] = {"units": units,
                     "recovered_value": round(sum(r["units_returned"] * r["unit_value"] for r in sub) * factor, 2)}
    return {"by_disposition": out, "aggregate_only": True}


def insurance_exposure(records: list[dict[str, Any]], args: dict[str, Any]) -> dict[str, Any]:
    rets = [r for r in records if r["units_returned"]]
    damaged = [r for r in rets if r["transit_damage"]]
    by_band: dict[str, dict[str, float]] = {}
    for r in rets:
        b = by_band.setdefault(r["value_band"], {"claim_value": 0.0, "returned_units": 0})
        b["claim_value"] = round(b["claim_value"] + r["claim_value"], 2)
        b["returned_units"] += r["units_returned"]
    return {"returned_units": sum(r["units_returned"] for r in rets),
            "transit_damaged_units": sum(r["units_returned"] for r in damaged),
            "total_claim_value": round(sum(r["claim_value"] for r in rets), 2),
            "exposure_by_value_band": by_band, "aggregate_only": True}


def compliance_report(records: list[dict[str, Any]], args: dict[str, Any]) -> dict[str, Any]:
    rets = [r for r in records if r["units_returned"]]
    n = len(rets) or 1
    return {"returns_events": len(rets),
            "docs_complete_rate": round(sum(1 for r in rets if r["docs_complete"]) / n, 4),
            "pickup_within_7d_rate": round(
                sum(1 for r in rets if (r["pickup_delay_days"] or 99) <= 7) / n, 4),
            "recycle_or_writeoff_units": sum(
                r["units_returned"] for r in rets if r["disposition"] in ("recycle", "write_off")),
            "row_level_data_shared": False, "aggregate_only": True}


def fresh_order_recommendation(records: list[dict[str, Any]], args: dict[str, Any]) -> dict[str, Any]:
    """Fresh units to order so net sellable stock meets ``target_net_units``.

    Per fresh unit ordered, expected sellable units are
    ``(1 - return_rate) + return_rate * resellable_share``: kept orders plus
    returned units that come back resellable. Inverting that gives the order.
    """
    target = int(args.get("target_net_units") or 0)
    if target <= 0:
        raise ValueError("target_net_units must be a positive integer")
    category = str(args.get("category") or "")
    sub = [r for r in records if not category or r["category"] == category]
    if not sub:
        raise ValueError(f"unknown category: {category}")
    ordered = sum(r["units_ordered"] for r in sub)
    returned = sum(r["units_returned"] for r in sub)
    rate = _rate(returned, ordered)
    resellable = sum(r["units_returned"] for r in sub if r.get("disposition") in ("resell", "refurbish"))
    resell_share = round(resellable / returned, 4) if returned else 0.0
    effective = (1 - rate) + rate * resell_share
    recommended = math.ceil(target / effective) if effective > 0 else target
    return {"category": category or "all", "target_net_units": target,
            "historical_return_rate": rate, "resellable_share_of_returns": resell_share,
            "expected_sellable_per_fresh_unit": round(effective, 4),
            "recommended_fresh_units": recommended,
            "formula": "ceil(target / ((1-return_rate) + return_rate*resellable_share))",
            "aggregate_only": True}


TOOL_FUNCS = {
    "returns_summary": returns_summary, "return_rate_by_dimension": return_rate_by_dimension,
    "reverse_logistics_pipeline": reverse_logistics_pipeline,
    "disposition_economics": disposition_economics, "insurance_exposure": insurance_exposure,
    "compliance_report": compliance_report, "fresh_order_recommendation": fresh_order_recommendation,
}

TOOL_DESCRIPTIONS = {
    "returns_summary": "Overall return volumes and rates, overall and by category.",
    "return_rate_by_dimension": "Return rate grouped by category, region, channel or reason.",
    "reverse_logistics_pipeline": "Returned units by logistics status/region and pickup ageing (3PL view).",
    "disposition_economics": "Returned units and recovered value by disposition (resell/refurbish/repair/recycle/write-off).",
    "insurance_exposure": "Transit-damage units and claim exposure by invoice value band (insurer view).",
    "compliance_report": "Aggregate compliance: documentation completeness, pickup SLA, recycle/write-off (regulator view).",
    "fresh_order_recommendation": "Fresh units to order to hit a net sellable target, netting expected returns and resellable returns (retailer view).",
}


def tool_catalogue(audience: str = "retailer") -> list[dict[str, Any]]:
    if audience not in AUDIENCE_TOOLS:
        raise ValueError(f"unknown audience: {audience}; expected one of {', '.join(AUDIENCES)}")
    schemas: dict[str, dict[str, Any]] = {
        "return_rate_by_dimension": {"type": "object", "properties": {
            "dimension": {"type": "string", "enum": ["category", "region", "channel", "reason"]}}},
        "fresh_order_recommendation": {"type": "object", "required": ["target_net_units"], "properties": {
            "target_net_units": {"type": "integer", "minimum": 1},
            "category": {"type": "string", "enum": sorted(_CATEGORIES)}}},
    }
    return [{"name": name, "description": TOOL_DESCRIPTIONS[name],
             "inputSchema": schemas.get(name, {"type": "object", "properties": {}})}
            for name in AUDIENCE_TOOLS[audience]]


def call_tool(records: list[dict[str, Any]], name: str, args: dict[str, Any] | None,
              audience: str = "retailer") -> dict[str, Any]:
    """Audience gate: a tool outside the audience scope is refused, never served."""
    catalogue = tool_catalogue(audience)  # raises on unknown audience
    if name not in {t["name"] for t in catalogue}:
        raise PermissionError(f"audience '{audience}' may not call tool '{name}'")
    return TOOL_FUNCS[name](records, args or {})


# --------------------------------------------------------------------------- MCP protocol
class ReturnsMcpServer:
    """MCP JSON-RPC 2.0 handler. ``handle`` returns None for notifications."""

    def __init__(self, records: list[dict[str, Any]] | None = None, seed: int = DEFAULT_SEED):
        self.records = records if records is not None else generate_returns(seed=seed)

    def handle(self, payload: dict[str, Any], audience: str = "retailer") -> dict[str, Any] | None:
        method = payload.get("method", "")
        pid = payload.get("id")
        if pid is None:
            return None  # notification (e.g. notifications/initialized)
        try:
            if method == "initialize":
                result: Any = {"protocolVersion": PROTOCOL_VERSION,
                               "capabilities": {"tools": {}, "resources": {}},
                               "serverInfo": {"name": SERVER_NAME, "version": "1.0.0"}}
            elif method == "ping":
                result = {}
            elif method == "tools/list":
                result = {"tools": tool_catalogue(audience)}
            elif method == "tools/call":
                params = payload.get("params") or {}
                data = call_tool(self.records, str(params.get("name", "")),
                                 params.get("arguments") or {}, audience)
                result = {"content": [{"type": "text", "text": json.dumps(data, indent=1)}],
                          "structuredContent": data, "isError": False}
            elif method == "resources/list":
                result = {"resources": [
                    {"uri": "returns://audiences", "name": "Audience scopes", "mimeType": "application/json"},
                    {"uri": "returns://summary", "name": "Returns summary", "mimeType": "application/json"}]}
            elif method == "resources/read":
                uri = str((payload.get("params") or {}).get("uri", ""))
                data = ({"audiences": {a: list(t) for a, t in AUDIENCE_TOOLS.items()}}
                        if uri == "returns://audiences" else returns_summary(self.records, {}))
                result = {"contents": [{"uri": uri, "mimeType": "application/json",
                                        "text": json.dumps(data, indent=1)}]}
            else:
                return {"jsonrpc": "2.0", "id": pid,
                        "error": {"code": -32601, "message": f"method not found: {method}"}}
        except PermissionError as exc:
            return {"jsonrpc": "2.0", "id": pid, "error": {"code": -32001, "message": str(exc)}}
        except (ValueError, KeyError) as exc:
            return {"jsonrpc": "2.0", "id": pid, "error": {"code": -32602, "message": str(exc)}}
        return {"jsonrpc": "2.0", "id": pid, "result": result}


def serve_stdio(server: ReturnsMcpServer, lines: Any, write: Any) -> None:
    for line in lines:
        line = line.strip()
        if not line:
            continue
        try:
            payload = json.loads(line)
        except json.JSONDecodeError:
            continue
        resp = server.handle(payload)
        if resp is not None:
            write(json.dumps(resp) + "\n")


def serve_http(server: ReturnsMcpServer, host: str = "127.0.0.1", port: int = 8793,
               token: str = "") -> Any:
    """Streamable-HTTP style endpoint: POST /mcp (JSON-RPC), GET /health."""
    from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *a: Any) -> None:  # keep stdout clean for stdio users
            pass

        def _send(self, code: int, body: dict[str, Any]) -> None:
            raw = json.dumps(body).encode()
            self.send_response(code)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(raw)))
            self.end_headers()
            self.wfile.write(raw)

        def do_GET(self) -> None:  # noqa: N802
            if self.path == "/health":
                self._send(200, {"status": "ok", "server": SERVER_NAME,
                                 "audiences": list(AUDIENCES)})
            else:
                self._send(404, {"error": "not found"})

        def do_POST(self) -> None:  # noqa: N802
            if self.path != "/mcp":
                self._send(404, {"error": "not found"})
                return
            if token and self.headers.get("Authorization") != f"Bearer {token}":
                self._send(401, {"error": "missing or invalid bearer token"})
                return
            raw = self.rfile.read(int(self.headers.get("Content-Length") or 0))
            try:
                payload = json.loads(raw or b"{}")
            except json.JSONDecodeError:
                self._send(400, {"error": "invalid JSON"})
                return
            audience = self.headers.get("X-Retailer-MCP-Audience", "retailer")
            resp = server.handle(payload, audience=audience)
            self._send(200, resp or {"jsonrpc": "2.0", "id": payload.get("id"), "result": {}})

    return ThreadingHTTPServer((host, port), Handler)


def main(argv: list[str] | None = None) -> int:
    import argparse
    import os
    import sys

    ap = argparse.ArgumentParser(prog="friday-mcp-returns", description=__doc__)
    ap.add_argument("--http", action="store_true", help="serve HTTP instead of stdio")
    ap.add_argument("--host", default="127.0.0.1")
    ap.add_argument("--port", type=int, default=8793)
    ap.add_argument("--seed", type=int, default=DEFAULT_SEED)
    ap.add_argument("--emit", default="", help="write a standalone poc/mcp package to this folder")
    a = ap.parse_args(argv)
    if a.emit:
        _out = emit_mcp_package(Path(a.emit))
        print(json.dumps({"emitted": _out}, indent=1))
        return 0
    server = ReturnsMcpServer(seed=a.seed)
    if a.http:
        httpd = serve_http(server, a.host, a.port, token=os.environ.get("FRIDAY_MCP_TOKEN", ""))
        print(f"{SERVER_NAME} on http://{a.host}:{a.port}/mcp (health: /health)", file=sys.stderr)
        try:
            httpd.serve_forever()
        except KeyboardInterrupt:
            return 0
        return 0
    serve_stdio(server, sys.stdin, sys.stdout.write)
    return 0


# --------------------------------------------------------------------------- pipeline incorporation
def case_needs_returns_mcp(context: str, a6a: dict[str, Any] | None = None) -> bool:
    """Cue match, mirroring synth.platform.identify_knowledge_assets."""
    blob = f"{context or ''}\n{json.dumps((a6a or {}).get('design') or {}, ensure_ascii=True)}".lower()
    return ("return" in blob and "reverse" in blob) or "reverse logistics" in blob or "mcp" in blob


def design_spec() -> dict[str, Any]:
    """The canonical endpoint spec A6a must return in ``mcp_endpoint`` (REQ-054)."""
    return {
        "name": SERVER_NAME, "protocol": "MCP JSON-RPC 2.0", "protocol_version": PROTOCOL_VERSION,
        "transports": ["stdio", "http POST /mcp"],
        "audiences": {a: list(t) for a, t in AUDIENCE_TOOLS.items()},
        "tools": [{"name": t["name"], "description": t["description"]}
                  for t in tool_catalogue("retailer")],
        "resources": ["returns://audiences", "returns://summary"],
        "privacy": "aggregates only; no PII fields; no row-level tool for any audience",
        "auth": "optional bearer token (FRIDAY_MCP_TOKEN); audience via X-Retailer-MCP-Audience header",
        "data": "synthetic seeded returns set; replace generate_returns with the live feed behind the same tools",
    }


def validate_mcp_design(a6a: dict[str, Any] | None) -> list[str]:
    """Deterministic refusal list for an A6a ``mcp_endpoint`` design. Empty = valid."""
    spec = (a6a or {}).get("mcp_endpoint") or {}
    if not spec:
        return ["mcp_endpoint is missing: a returns/reverse-logistics case must design the MCP endpoint (REQ-054)"]
    problems: list[str] = []
    audiences = spec.get("audiences") or {}
    for audience in AUDIENCES:
        if audience not in audiences:
            problems.append(f"mcp_endpoint.audiences is missing '{audience}'")
            continue
        missing = [t for t in AUDIENCE_TOOLS[audience] if t not in audiences[audience]]
        if missing:
            problems.append(f"mcp_endpoint.audiences.{audience} is missing tools: {', '.join(missing)}")
    tools = {t.get("name") for t in spec.get("tools") or []}
    for name in AUDIENCE_TOOLS["retailer"]:
        if name not in tools:
            problems.append(f"mcp_endpoint.tools is missing '{name}'")
    if "fresh_order_recommendation" not in (audiences.get("retailer") or []):
        problems.append("retailer audience must include fresh_order_recommendation")
    if "aggregate" not in str(spec.get("privacy", "")).lower():
        problems.append("mcp_endpoint.privacy must state aggregates-only sharing")
    return problems


_STANDALONE_FUNCS = (generate_returns, _rate, returns_summary, return_rate_by_dimension,
                     reverse_logistics_pipeline, disposition_economics, insurance_exposure,
                     compliance_report, fresh_order_recommendation, tool_catalogue, call_tool,
                     ReturnsMcpServer, serve_stdio, serve_http, main)


def emit_mcp_package(out_dir: Path) -> list[str]:
    """Write the standalone POC server (poc/mcp/) the A6c build produces.

    The emitted ``server.py`` is assembled from this module's own pure
    functions via ``inspect.getsource``, so the POC can never drift from the
    tested implementation. Standard library only.
    """
    out_dir.mkdir(parents=True, exist_ok=True)
    header = ('# REQ-054\n"""Standalone retailer returns & reverse-logistics MCP server.\n'
              'Generated by friday.mcp_returns.emit_mcp_package. Standard library only.\n'
              'Run: python server.py [--http --port 8793]   (default: stdio MCP)\n"""\n'
              "from __future__ import annotations\n\nimport hashlib\nimport json\n"
              "import math\nimport random\nfrom typing import Any\n\n"
              f"PROTOCOL_VERSION = {PROTOCOL_VERSION!r}\nSERVER_NAME = {SERVER_NAME!r}\n"
              f"DEFAULT_SEED = {DEFAULT_SEED!r}\nAUDIENCES = {AUDIENCES!r}\n"
              f"AUDIENCE_TOOLS = {AUDIENCE_TOOLS!r}\n_CATEGORIES = {_CATEGORIES!r}\n"
              f"_REGIONS = {_REGIONS!r}\n_CHANNELS = {_CHANNELS!r}\n_REASONS = {_REASONS!r}\n"
              f"_DISPOSITIONS = {_DISPOSITIONS!r}\n_STATUSES = {_STATUSES!r}\n"
              f"TOOL_DESCRIPTIONS = {TOOL_DESCRIPTIONS!r}\n")
    body = "\n\n".join(inspect.getsource(f) for f in _STANDALONE_FUNCS)
    # TOOL_FUNCS binds names to functions; emit it after the functions exist.
    _tool_funcs = ("TOOL_FUNCS = {\n" + "".join(
        f"    {name!r}: {name},\n" for name in TOOL_FUNCS) + "}\n\n\n")
    body = body.replace("def tool_catalogue(", _tool_funcs + "def tool_catalogue(", 1)
    server_py = header + "\n\n" + body + "\n\n\nif __name__ == '__main__':\n    raise SystemExit(main())\n"
    # main() references emit_mcp_package in the harness module; strip that path standalone.
    server_py = server_py.replace(
        "    if a.emit:\n        _out = emit_mcp_package(Path(a.emit))\n"
        "        print(json.dumps({\"emitted\": _out}, indent=1))\n        return 0\n", "")
    server_py = server_py.replace('    ap.add_argument("--emit", default="", help="write a standalone poc/mcp package to this folder")\n', "")
    files = {"server.py": server_py,
             "mcp.json": json.dumps({"mcpServers": {SERVER_NAME: {
                 "command": "python", "args": ["server.py"],
                 "http_url": "http://127.0.0.1:8793/mcp",
                 "audiences": {a: list(t) for a, t in AUDIENCE_TOOLS.items()}}}}, indent=1),
             "README.md": _PACKAGE_README}
    written = []
    for name, content in files.items():
        (out_dir / name).write_text(content, encoding="utf-8")
        written.append(name)
    return written


_PACKAGE_README = """# Retailer returns & reverse-logistics MCP endpoint (REQ-054)

One MCP endpoint published by the retailer, consumed by four audiences:

| Audience | Header `X-Retailer-MCP-Audience` | Tools |
|---|---|---|
| Retailer itself | `retailer` | all, incl. `fresh_order_recommendation` |
| Third-party logistics | `third_party_logistics` | summary, rates, reverse-logistics pipeline |
| Insurer | `insurer` | summary, disposition economics, insurance exposure |
| Regulatory authority | `regulator` | summary, rates, aggregate compliance report |

Run (stdio MCP): `python server.py` — or HTTP: `python server.py --http --port 8793`,
then `POST /mcp` with JSON-RPC (`initialize`, `tools/list`, `tools/call`), `GET /health`.
Set `FRIDAY_MCP_TOKEN` to require `Authorization: Bearer <token>` on HTTP.

Privacy: aggregates only, no PII fields, no row-level tool for any audience.
Data is a deterministic synthetic set; replace `generate_returns` with the live
returns feed behind the same tool contracts to go live.
"""


if __name__ == "__main__":
    raise SystemExit(main())
