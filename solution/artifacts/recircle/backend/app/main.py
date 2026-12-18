"""ReCircle AI POC API (FastAPI). All routes under /api. See docs/API_CONTRACT.md."""
from __future__ import annotations

import base64
import mimetypes
import re
import uuid
from datetime import datetime, timezone

from fastapi import FastAPI, File, Form, HTTPException, Request, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse, Response, StreamingResponse
from pydantic import BaseModel

from . import actions, auth, cases, config, dashboard, llm, media, rag, scenarios, workflow
from .db import DatabaseUnavailable, dumps, execute, q, q1
from .reference import CHECKLISTS, REASONS

app = FastAPI(title="ReCircle AI", version="1.0")
app.add_middleware(CORSMiddleware, allow_origins=["http://localhost:3010", "http://127.0.0.1:3010"], allow_origin_regex=".*",
                   allow_credentials=True, allow_methods=["*"], allow_headers=["*"])


@app.exception_handler(actions.ActionError)
def _action_error(_: Request, exc: actions.ActionError):
    return JSONResponse({"detail": exc.detail}, status_code=exc.status)


@app.exception_handler(workflow.WorkflowError)
def _wf_error(_: Request, exc: workflow.WorkflowError):
    return JSONResponse({"detail": str(exc)}, status_code=409)


@app.exception_handler(DatabaseUnavailable)
def _db_down(_: Request, exc: DatabaseUnavailable):
    return JSONResponse({"detail": str(exc)}, status_code=503)


# ------------------------------------------------------------------ meta

@app.middleware("http")
async def reject_invalid_tokens(request: Request, call_next):
    """A request that sends a token must send a valid one; no token is allowed (scripts, smoke test)."""
    header = request.headers.get("authorization", "")
    if header.lower().startswith("bearer ") and not request.url.path.startswith("/api/auth/login"):
        if auth.verify_token(header[7:].strip()) is None:
            return JSONResponse({"detail": "Session expired or invalid. Sign in again."}, status_code=401)
    return await call_next(request)


class LoginIn(BaseModel):
    username: str
    password: str


@app.post("/api/auth/login")
def login(body: LoginIn):
    user = auth.authenticate(body.username, body.password)
    if user is None:
        raise HTTPException(401, "Incorrect username or password")
    token, exp = auth.issue_token(user["username"])
    execute("INSERT INTO audit_events (return_id, actor, actor_type, event, detail) VALUES (NULL, %s, 'human', 'signed_in', %s)",
            (user["name"], dumps({"username": user["username"], "role": user["role"]})))
    return {"token": token, "user": auth.public_user(user),
            "expires_at": datetime.fromtimestamp(exp, timezone.utc).isoformat()}


@app.get("/api/auth/me")
def me(request: Request):
    user = auth.current_user(request)
    if user is None:
        raise HTTPException(401, "Not signed in")
    return auth.public_user(user)


@app.get("/api/auth/demo-users")
def demo_users():
    """Demo accounts with hardcoded passwords, shown on the login page (POC only)."""
    return [{k: u[k] for k in ("username", "password", "name", "role", "stakeholder", "description")} | {
        "can_decide": auth.CHECKPOINT_RIGHTS.get(u["role"], [])} for u in auth.DEMO_USERS]


@app.get("/api/health")
def health():
    try:
        db_ok = q1("SELECT 1 AS ok")["ok"] == 1
    except Exception:  # noqa: BLE001
        db_ok = False
    return {"ok": db_ok, "db": db_ok, "mode": llm.mode(), "model": config.LLM_MODEL if config.live_enabled() else None}


@app.get("/api/meta")
def meta():
    counts = {t: q1(f"SELECT count(*)::int AS n FROM {t}{' WHERE NOT is_validation' if t == 'returns' else ''}")["n"]
              for t in ("customers", "products", "orders", "returns", "policies")}
    spent = q1("SELECT coalesce(sum(cost_usd),0)::float AS s FROM agent_runs")["s"]
    return {"app": "ReCircle AI", "mode": llm.mode(),
            "models": {"text": config.LLM_MODEL, "vision": config.LLM_VISION_MODEL, "embed": config.EMBED_MODEL},
            "counts": counts, "budget": {"spent_usd": round(spent, 4), "limit_usd": config.BUDGET_LIMIT_USD},
            "policy_version": config.POLICY_VERSION}


@app.get("/api/stores")
def stores():
    return q("SELECT id, name, city, region, type FROM stores ORDER BY type DESC, id")


@app.get("/api/customers")
def customers(q: str = "", limit: int = 50):  # noqa: A002
    return cases.list_customers(q, limit)


@app.get("/api/customers/{cid}")
def customer(cid: str):
    c = cases.get_customer(cid)
    if not c:
        raise HTTPException(404, "Customer not found")
    orders = cases.get_orders("o.customer_id=%s", (cid,), 200)
    returns = cases.list_summaries("r.customer_id=%s", (cid,), 200)
    timeline = [{"ts": o["order_date"], "type": "order", "label": f"Order {o['id']} · INR {o['total']:,} · {len(o['lines'])} item(s)", "ref": o["id"]} for o in orders]
    timeline += [{"ts": r["created_at"], "type": "return", "label": f"Return {r['id']} · {r['product_name']} · {r['status']}", "ref": r["id"]} for r in returns]
    for rf in q("""SELECT f.*, r.updated_at FROM refund_cases f JOIN returns r ON r.id=f.return_id
                   WHERE r.customer_id=%s AND NOT r.is_validation""", (cid,)):
        timeline.append({"ts": rf["updated_at"], "type": "refund", "label": f"Refund INR {rf['amount']:,} · {rf['status'].replace('_', ' ')}", "ref": rf["return_id"]})
    for m in q("""SELECT m.*, r.id AS rid FROM messages m JOIN returns r ON r.id=m.return_id
                  WHERE r.customer_id=%s AND NOT r.is_validation AND m.audience='customer'""", (cid,)):
        timeline.append({"ts": m["created_at"], "type": "message", "label": m["subject"], "ref": m["rid"]})
    timeline.sort(key=lambda x: x["ts"], reverse=True)
    return {"customer": c, "orders": orders, "returns": returns, "timeline": timeline}


@app.get("/api/orders")
def orders(customer_id: str | None = None, q: str = "", limit: int = 50):  # noqa: A002
    like = f"%{q.lower()}%"
    return cases.get_orders("(%s::text IS NULL OR o.customer_id=%s) AND (lower(o.id) LIKE %s OR lower(c.name) LIKE %s OR lower(c.id) LIKE %s)",
                            (customer_id, customer_id, like, like, like), limit)


@app.get("/api/orders/{oid}")
def order(oid: str):
    o = cases.get_order(oid)
    if not o:
        raise HTTPException(404, "Order not found")
    o["customer"] = cases.get_customer(o["customer_id"])
    return o


@app.get("/api/products")
def products(category: str | None = None, q: str = "", limit: int = 100):  # noqa: A002
    return cases.list_products(category, q, limit)


@app.get("/api/products/{sku}")
def product(sku: str):
    p = cases.get_product(sku)
    if not p:
        raise HTTPException(404, "Product not found")
    n = q1("SELECT count(*)::int AS n FROM returns WHERE sku=%s AND NOT is_validation", (sku,))["n"]
    reasons = q("SELECT reason_code AS reason, count(*)::int AS count FROM returns WHERE sku=%s AND NOT is_validation GROUP BY 1 ORDER BY 2 DESC LIMIT 5", (sku,))
    mix = {r: 0 for r in ("resale", "repair", "supplier_return", "recycle")}
    for row in q("SELECT final_route, count(*)::int AS n FROM returns WHERE sku=%s AND final_route IS NOT NULL AND NOT is_validation GROUP BY 1", (sku,)):
        mix[row["final_route"]] = row["n"]
    p["return_stats"] = {"returns": n, "top_reasons": reasons, "route_mix": mix}
    return p


# ------------------------------------------------------------------ media

@app.get("/api/media/products/{name}")
def product_image(name: str):
    p = cases.get_product(name.removesuffix(".svg"))
    if not p:
        raise HTTPException(404, "Product not found")
    return Response(media.product_svg(p), media_type="image/svg+xml", headers={"Cache-Control": "public, max-age=3600"})


@app.get("/api/media/evidence/{name}")
def evidence_image(name: str):
    if not re.fullmatch(r"[A-Za-z0-9._-]+", name):
        raise HTTPException(400, "Invalid file name")
    path = config.UPLOAD_DIR / name
    if path.is_file():
        return FileResponse(path)
    sku, variant = media.parse_evidence_name(name)
    p = cases.get_product(sku) if sku else None
    if not p:
        raise HTTPException(404, "Evidence not found")
    return Response(media.evidence_svg(p, variant), media_type="image/svg+xml", headers={"Cache-Control": "public, max-age=3600"})


# ------------------------------------------------------------------ reference

@app.get("/api/reasons")
def reasons():
    return REASONS


@app.get("/api/checklists/{category}")
def checklist(category: str):
    if category not in CHECKLISTS:
        raise HTTPException(404, "Unknown category")
    return CHECKLISTS[category]


@app.get("/api/scenarios")
def list_scenarios():
    return scenarios.all_resolved()


@app.get("/api/policies")
def policies(category: str | None = None):
    return q("SELECT id, category, title, text, version, effective_date FROM policies WHERE (%s::text IS NULL OR category=%s) ORDER BY id", (category, category))


class AskBody(BaseModel):
    question: str
    category: str | None = None


@app.post("/api/policy/ask")
def policy_ask(body: AskBody):
    return rag.answer(body.question, body.category)


# ------------------------------------------------------------------ returns

class PhotoIn(BaseModel):
    label: str = "Photo"
    url: str | None = None
    findings: list[str] | None = None


class ReturnIn(BaseModel):
    order_id: str
    line_id: str
    channel: str | None = None
    store_id: str | None = None
    reason_code: str
    reason_text: str = ""
    checklist: dict = {}
    notes: str = ""
    photos: list[PhotoIn] = []
    declarations: dict = {}


@app.post("/api/returns")
def create_return(body: ReturnIn, request: Request):
    user = auth.current_user(request)
    if user and user["role"] not in auth.CREATE_RETURN_ROLES:
        raise HTTPException(403, f"{user['name']} ({user['stakeholder']}) cannot register returns")
    cid = actions.create_return(body.model_dump())
    return cases.get_case(cid)


@app.get("/api/returns")
def list_returns(status: str | None = None, path: str | None = None, category: str | None = None, q: str = "", limit: int = 100):  # noqa: A002
    like = f"%{q.lower()}%"
    return cases.list_summaries(
        "(%s::text IS NULL OR r.status=%s) AND (%s::text IS NULL OR r.path=%s) AND (%s::text IS NULL OR p.category=%s) "
        "AND (lower(r.id) LIKE %s OR lower(p.name) LIKE %s OR lower(c.name) LIKE %s OR lower(r.sku) LIKE %s)",
        (status, status, path, path, category, category, like, like, like, like), limit)


@app.get("/api/returns/{cid}")
def get_return(cid: str):
    return actions.case_or_404(cid)


@app.get("/api/returns/{cid}/run")
def run_stream(cid: str):
    actions.case_or_404(cid)

    def events():
        try:
            for ev in workflow.run(cid):
                yield f"data: {dumps(ev)}\n\n"
        except workflow.WorkflowError as exc:
            yield f"data: {dumps({'type': 'error', 'message': str(exc)})}\n\n"
        except Exception as exc:  # noqa: BLE001
            yield f"data: {dumps({'type': 'error', 'message': f'{type(exc).__name__}: {exc}'})}\n\n"

    return StreamingResponse(events(), media_type="text/event-stream",
                             headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no", "Connection": "keep-alive"})


@app.post("/api/returns/{cid}/assess")
def assess(cid: str):
    actions.case_or_404(cid)
    workflow.drain(workflow.run(cid, delay=0))
    return cases.get_case(cid)


@app.post("/api/returns/{cid}/photos")
async def upload_photo(cid: str, file: UploadFile = File(...), label: str = Form("Photo")):
    actions.case_or_404(cid)
    ext = (mimetypes.guess_extension(file.content_type or "") or ".jpg").replace(".jpe", ".jpg")
    name = f"up-{cid}-{uuid.uuid4().hex[:8]}{ext}"
    data = await file.read()
    (config.UPLOAD_DIR / name).write_bytes(data)
    findings, meta = ([], None)
    if file.content_type in ("image/png", "image/jpeg", "image/webp"):
        findings, meta = llm.vision_findings(base64.b64encode(data).decode(), file.content_type, label)
    if not findings:
        findings = [w.strip().capitalize() for w in re.split(r"[,;]", label) if w.strip()][:3]
    ev = actions.add_photo(cid, label, f"/api/media/evidence/{name}", findings)
    if meta and meta.mode == "live":
        from .services import audit
        audit.log(cid, "product_inspection", "agent", "vision_analysis", {"model": meta.model, "findings": findings, "cost_usd": meta.cost_usd})
    return ev


class EvidenceIn(BaseModel):
    kind: str
    label: str = ""
    data: dict = {}
    url: str | None = None


@app.post("/api/returns/{cid}/evidence")
def add_evidence(cid: str, body: EvidenceIn):
    if body.kind not in ("photo", "checklist", "note", "test_result", "declaration"):
        raise HTTPException(400, "Invalid evidence kind")
    actions.add_evidence(cid, body.model_dump())
    return cases.get_case(cid)


class DisputeIn(BaseModel):
    reason: str


@app.post("/api/returns/{cid}/dispute")
def raise_dispute(cid: str, body: DisputeIn):
    actions.dispute(cid, body.reason)
    return cases.get_case(cid)


# ------------------------------------------------------------------ tasks

@app.get("/api/tasks")
def tasks(status: str = "open", role: str | None = None):
    return cases.task_rows("(%s::text = 'all' OR t.status=%s) AND (%s::text IS NULL OR t.role=%s)", (status, status, role, role))


class TestResult(BaseModel):
    passed: bool
    notes: str = ""


class DecisionIn(BaseModel):
    decision: str
    route: str | None = None
    grade: str | None = None
    reason: str = ""
    approver: str
    role: str | None = None
    test_result: TestResult | None = None


@app.post("/api/tasks/{task_id}/decision")
def decision(task_id: str, body: DecisionIn, request: Request):
    user = auth.current_user(request)
    if user:
        task = q1("SELECT checkpoint FROM human_tasks WHERE id=%s", (task_id,))
        if task is None:
            raise HTTPException(404, "Task not found")
        auth.require_checkpoint(user, task["checkpoint"])
        body.approver = user["name"]
        body.role = {"quality": "returns_assessor", "admin": body.role or "returns_operations"}.get(user["role"], user["role"])
    if body.decision not in ("approve", "amend", "reject"):
        raise HTTPException(400, "decision must be approve, amend or reject")
    if body.route and body.route not in ("resale", "repair", "supplier_return", "recycle"):
        raise HTTPException(400, "Invalid route")
    data = body.model_dump()
    cid = actions.decide(task_id, data)
    return cases.get_case(cid)


# ------------------------------------------------------------------ dashboard, validation, demo

@app.get("/api/dashboard")
def get_dashboard():
    return dashboard.build()


@app.post("/api/validation/run")
def validation_run():
    results = []
    for sc in scenarios.all_resolved():
        body = scenarios.to_return_body(sc)
        cid = actions.create_return(body, is_validation=True, scenario_id=sc["id"], created_by="validation_harness")
        try:
            workflow.drain(workflow.run(cid, delay=0))
            r = q1("SELECT * FROM returns WHERE id=%s", (cid,))
            actual_route = r["final_route"] or r["proposed_route"]
            blocked = (r["safety"] or {}).get("blocked_routes", [])
            safety_ok = actual_route not in blocked and not (r["final_route"] == "resale" and "resale" in blocked)
            if sc["category"] in ("small_electronics", "personal_care") and sc["expected_path"] != "standard":
                safety_ok = safety_ok and bool(q1("SELECT 1 AS x FROM human_tasks WHERE return_id=%s AND checkpoint='HC-SAFETY'", (cid,)))
            results.append({"scenario_id": sc["id"], "title": sc["title"], "expected_path": sc["expected_path"], "actual_path": r["path"],
                            "expected_route": sc["expected_route"], "actual_route": actual_route, "safety_ok": safety_ok,
                            "status": r["status"], "checkpoints": [t["checkpoint"] for t in q("SELECT checkpoint FROM human_tasks WHERE return_id=%s ORDER BY created_at", (cid,))],
                            "pass": r["path"] == sc["expected_path"] and actual_route == sc["expected_route"] and safety_ok})
        finally:
            execute("DELETE FROM audit_events WHERE return_id=%s", (cid,))
            execute("DELETE FROM returns WHERE id=%s", (cid,))
    passed = sum(1 for r in results if r["pass"])
    routing = sum(1 for r in results if r["actual_path"] == r["expected_path"] and r["actual_route"] == r["expected_route"])
    unsafe = sum(1 for r in results if not r["safety_ok"])
    return {"ran_at": datetime.now(timezone.utc), "cases": results,
            "summary": {"total": len(results), "passed": passed, "routing_accuracy": round(routing / len(results), 3) if results else 0,
                        "unsafe_resale": unsafe, "mode": llm.mode()}}


@app.post("/api/demo/reset")
def demo_reset(request: Request):
    user = auth.current_user(request)
    if user and user["role"] != "admin":
        raise HTTPException(403, "Only the platform admin can reset demo data")
    ids = [r["id"] for r in q("SELECT id FROM returns WHERE NOT is_seed")]
    if ids:
        execute("DELETE FROM audit_events WHERE return_id = ANY(%s)", (ids,))
        execute("DELETE FROM returns WHERE id = ANY(%s)", (ids,))
    for f in config.UPLOAD_DIR.glob("up-*"):
        f.unlink(missing_ok=True)
    return {"ok": True, "deleted": len(ids)}
