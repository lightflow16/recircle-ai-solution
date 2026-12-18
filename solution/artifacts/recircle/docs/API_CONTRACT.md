# ReCircle AI: POC API contract (v1)

This contract is binding for the backend (FastAPI, `backend/`) and the frontend (Next.js, `frontend/`). Both sides build against it in parallel. Do not rename fields. Additive fields are allowed.

Source deliverables: `docs/D1-problem-and-success.txt`, `docs/D2-architecture-options.txt`, `docs/D3-future-state.txt`.

## Runtime

| Item | Value |
|---|---|
| Postgres 16 + pgvector | `postgresql://recircle:recircle@localhost:5435/recircle` (docker container `recircle-db`, already running) |
| Backend | FastAPI on `http://localhost:8010`, all routes under `/api` |
| Frontend | Next.js on `http://localhost:3010`, reads `NEXT_PUBLIC_API_URL` (default `http://localhost:8010`) |
| CORS | Backend allows `http://localhost:3010` and `http://127.0.0.1:3010` |
| LLM | OpenAI-compatible. Env: `LLM_BASE_URL`, `LLM_API_KEY`, `LLM_MODEL` (default `gpt-4o-mini`), `LLM_VISION_MODEL` (default `gpt-4o`), `EMBED_MODEL` (default `text-embedding-3-small`, requested with `dimensions=384`). If `LLM_API_KEY` is empty or a call fails or times out (20 s), the agent uses its deterministic fallback and the run is labelled `mode: "fallback"`. Embeddings fall back to a local 384-dim hashed bag-of-words embedding. |

## Domain vocabulary (exact string values)

- `category`: `apparel` | `small_electronics` | `homeware` | `personal_care`
- `channel`: `store` | `ecommerce`
- `path` (D2 product/return router): `standard` | `agentic` | `specialist`
- `route`: `resale` | `repair` | `supplier_return` | `recycle`
- `grade`: `A` | `B` | `C` | `D` (A as new, B minor wear, C damaged/repairable, D unsellable)
- Case `status`: `registered` → `evaluating` → `awaiting_evidence` | `awaiting_approval` | `on_hold` → `approved` → `executing` → `completed`
- `refund_status` (independent of disposition, never changed by an agent): `pending_policy_check` | `eligible` | `issued` | `referred_to_customer_service`
- Agent ids (D3): `orchestrator`, `customer_order`, `product_inspection`, `safety_compliance`, `recovery_value`, `recovery_routing`, `customer_experience`. Plus deterministic components: `router` (product/return router), `safety_gate` (rule engine), `refund_policy` (refund service).
- Human checkpoints (`checkpoint`):
  - `HC-CONDITION` trained returns assessor validates condition (low confidence < 0.80, or evidence conflict)
  - `HC-SAFETY` product safety / quality specialist performs mandatory physical/functional/hygiene check
  - `HC-DISPOSITION` returns operations / merchandising approves final route (non-standard path, or disposal of positive-value item, or value > 5,000 INR)
  - `HC-DISPUTE` customer service handles disputed case
- Roles: `returns_assessor`, `product_safety`, `merchandising`, `returns_operations`, `customer_service`

## Data model (Postgres; backend owns DDL)

`stores`, `customers`, `suppliers`, `products` (with `embedding vector(384)`), `orders` (= transactions), `order_lines`, `returns` (cases), `evidence`, `policies` (with `embedding vector(384)`, RAG source), `recalls`, `agent_runs`, `route_valuations`, `human_tasks`, `approvals`, `refund_cases`, `messages`, `audit_events` (append-only).

Seed (synthetic only, deterministic seed 42): 12 stores (10 stores across Indian cities, 1 central returns centre `RC-CHN`, 1 e-commerce `ECOM`), 120 customers, 8 suppliers, 80 products (20 per category, INR prices), ~900 orders with ~1,400 lines over the last 180 days, ~140 historical returns already decided (for dashboard history), ~30 policy clauses, 3 recall batches. Money is INR, integer rupees.

## JSON shapes

```ts
type Money = number; // INR, integer

interface Store { id: string; name: string; city: string; region: string; type: "store"|"returns_centre"|"ecommerce" }

interface Customer {
  id: string;            // "CUS-00017"
  name: string; email: string; phone: string; city: string;
  loyalty_tier: "Blue"|"Silver"|"Gold"|"Platinum";
  joined_at: string;     // ISO date
  orders_count: number; returns_count: number; return_rate: number; // 0..1
  lifetime_value: Money;
}

interface Product {
  sku: string;           // "APP-JKT-0042"
  name: string; category: Category; subcategory: string; brand: string;
  price: Money; unit_cost: Money;
  supplier_id: string; supplier_name: string;
  is_premium: boolean; hygiene_sensitive: boolean; requires_functional_test: boolean;
  has_battery: boolean; warranty_months: number;
  image: string;         // URL path served by backend, e.g. "/api/media/products/APP-JKT-0042.svg"
  description: string;
}

interface OrderLine { id: string; sku: string; product_name: string; category: Category; qty: number; unit_price: Money; returnable: boolean; return_id: string|null }
interface Order {
  id: string;            // "ORD-2026-004812"
  customer_id: string; store_id: string; store_name: string; channel: Channel;
  order_date: string; total: Money; payment_method: "UPI"|"Card"|"Cash"|"Wallet"; status: "completed"|"partially_returned"|"returned";
  lines: OrderLine[];
}

interface Evidence {
  id: string; kind: "photo"|"checklist"|"note"|"test_result"|"declaration";
  label: string; url?: string; data: Record<string, any>; version: number;
  created_by: string; created_at: string;
}

interface AgentRun {
  id: string; agent: AgentId; step: number;
  title: string;          // human label e.g. "Product Inspection Agent"
  summary: string;        // one-line finding shown in the timeline
  output: Record<string, any>;  // structured JSON output (schema per agent below)
  mode: "live"|"fallback"|"deterministic";
  model: string|null; tokens_in: number; tokens_out: number; latency_ms: number; cost_usd: number;
  started_at: string;
}

interface RouteValuation {
  route: Route; eligible: boolean; blocked_reason: string|null;
  gross_value: Money; repair_cost: Money; handling_cost: Money; logistics_cost: Money;
  supplier_credit: Money; net_value: Money; carbon_saved_kg: number;
  workings: string;       // "3,000 × 85% − 350 − 250 = 1,950"
  rank: number|null;
}

interface HumanTask {
  id: string; return_id: string; checkpoint: Checkpoint; role: Role;
  title: string; reason: string; status: "open"|"done";
  created_at: string; due_at: string;
  // convenience for queue rendering
  product_name: string; category: Category; path: Path; proposed_route: Route|null; grade: Grade|null; confidence: number|null;
}

interface Approval {
  id: string; task_id: string; checkpoint: Checkpoint; role: Role; approver: string;
  decision: "approve"|"amend"|"reject"; route: Route|null; grade: Grade|null; reason: string;
  ai_proposed_route: Route|null; overrode_ai: boolean; case_version: number; created_at: string;
}

interface RefundCase { id: string; amount: Money; status: RefundStatus; policy_ref: string; decided_by: string; note: string }

interface Message { id: string; audience: "customer"|"supplier"|"internal"; channel: "email"|"sms"|"portal"; subject: string; body: string; status: "draft"|"sent"; created_at: string }

interface AuditEvent { id: number; ts: string; actor: string; actor_type: "agent"|"human"|"system"; event: string; detail: Record<string, any> }

interface ReturnCaseSummary {
  id: string;             // "RC-2026-000231"
  created_at: string; updated_at: string;
  status: CaseStatus; path: Path|null; channel: Channel;
  customer_id: string; customer_name: string;
  sku: string; product_name: string; category: Category; price: Money;
  store_id: string; store_name: string;
  reason_code: string; reason_text: string;
  grade: Grade|null; confidence: number|null;
  proposed_route: Route|null; final_route: Route|null;
  refund_status: RefundStatus; open_tasks: number; case_version: number;
}

interface ReturnCase extends ReturnCaseSummary {
  customer: Customer; order: Order; product: Product; store: Store;
  evidence: Evidence[];
  evidence_complete: boolean; missing_evidence: string[];
  router: { path: Path; rule_id: string; reasons: string[] } | null;
  safety: { blocked_routes: Route[]; required_checks: string[]; rules_applied: {id: string; text: string; version: string}[]; quarantine: boolean } | null;
  valuations: RouteValuation[];
  recommendation: { route: Route; location: string; rationale: string; confidence: number } | null;
  agent_runs: AgentRun[];
  tasks: HumanTask[]; approvals: Approval[];
  refund: RefundCase;
  messages: Message[];
  execution: { route: Route; actions: {system: string; action: string; reference: string; status: "simulated"}[] } | null;
  audit: AuditEvent[];
}
```

### Agent output schemas (`AgentRun.output`)

- `customer_order`: `{ order_valid: bool, sku_match: bool, within_return_window: bool, days_since_purchase: int, policy_ref: string, customer_flags: string[], reason_theme: string }`
- `router` (deterministic, mode `deterministic`): `{ path, rule_id, reasons: string[] }`
- `product_inspection`: `{ grade, confidence: 0..1, findings: string[], missing_evidence: string[], conflicts: string[], evidence_request: string|null }`
- `safety_compliance`: `{ blocked_routes: Route[], required_checks: string[], rules_applied: [{id,text,version}], quarantine: bool }` (rules come from the deterministic `safety_gate`; the agent retrieves and explains them, it cannot unblock)
- `recovery_value`: `{ valuations: RouteValuation[], best_route: Route, explanation: string }` (numbers from deterministic calculator)
- `orchestrator`: `{ recommendation: {route, location, rationale, confidence}, checkpoints: Checkpoint[], next_status: CaseStatus }`
- `recovery_routing`: `{ route, actions: [{system, action, reference, status:"simulated"}] }`
- `customer_experience`: `{ message: {subject, body, channel}, evidence_cited: string[] }`

## Endpoints

All responses JSON. Errors: `{ "detail": string }` with 4xx.

| Method | Path | Body / query | Returns |
|---|---|---|---|
| GET | `/api/health` | | `{ ok: true, db: true, mode: "live"\|"fallback", model: string\|null }` |
| GET | `/api/meta` | | `{ app: "ReCircle AI", mode, models: {text, vision, embed}, counts: {customers, products, orders, returns, policies}, budget: {spent_usd, limit_usd: 50} }` |
| GET | `/api/stores` | | `Store[]` |
| GET | `/api/customers` | `?q=&limit=50` | `Customer[]` |
| GET | `/api/customers/{id}` | | `{ customer: Customer, orders: Order[], returns: ReturnCaseSummary[], timeline: {ts, type: "order"\|"return"\|"refund"\|"message", label, ref}[] }` |
| GET | `/api/orders` | `?customer_id=&q=&limit=50` | `Order[]` |
| GET | `/api/orders/{id}` | | `Order & { customer: Customer }` |
| GET | `/api/products` | `?category=&q=&limit=100` | `Product[]` |
| GET | `/api/products/{sku}` | | `Product & { return_stats: {returns: int, top_reasons: {reason, count}[], route_mix: Record<Route,int>} }` |
| GET | `/api/media/products/{sku}.svg` | | synthetic product illustration (SVG) |
| GET | `/api/media/evidence/{file}` | | uploaded or synthetic evidence image |
| GET | `/api/reasons` | | `{ code, label, categories: Category[] }[]` (reason taxonomy) |
| GET | `/api/checklists/{category}` | | `{ id, label, required: bool, kind: "bool"\|"select"\|"text", options?: string[] }[]` |
| GET | `/api/scenarios` | | `{ id, title, description, category, expected_path, expected_route, order_id, line_id, reason_code, reason_text, checklist: Record<string,any>, notes, photos: {label, url, findings: string[]}[] }[]` (prepared demo cases: apparel standard, apparel repair jacket, apparel hygiene, apparel disputed, electronics functional test, personal care opened, homeware missing part) |
| POST | `/api/returns` | `{ order_id, line_id, channel, store_id, reason_code, reason_text, checklist: Record<string,any>, notes: string, photos: {label, url, findings?: string[]}[], declarations: Record<string,bool> }` | `ReturnCase` (status `registered`) |
| POST | `/api/returns/{id}/photos` | multipart `file`, `label` | `Evidence` |
| GET | `/api/returns/{id}/run` | **SSE** (`text/event-stream`) | runs the orchestrated workflow; see events below |
| POST | `/api/returns/{id}/assess` | | same workflow, non-streaming; returns `ReturnCase` |
| GET | `/api/returns` | `?status=&path=&category=&q=&limit=100` | `ReturnCaseSummary[]` newest first |
| GET | `/api/returns/{id}` | | `ReturnCase` |
| POST | `/api/returns/{id}/evidence` | `{ kind, label, data, url? }` | `ReturnCase` (case_version +1, open approvals invalidated, status back to `registered`; client re-runs) |
| POST | `/api/returns/{id}/dispute` | `{ reason }` | `ReturnCase` (path `specialist`, `HC-DISPUTE` task created, refund `referred_to_customer_service`) |
| GET | `/api/tasks` | `?status=open&role=` | `HumanTask[]` |
| POST | `/api/tasks/{task_id}/decision` | `{ decision, route?, grade?, reason, approver, role, test_result?: {passed: bool, notes: string} }` | `ReturnCase`. 409 if `route` is in `safety.blocked_routes`. When the last open task closes, backend runs `recovery_routing` + `customer_experience`, sets status `completed`, sets `final_route`. |
| POST | `/api/policy/ask` | `{ question, category? }` | `{ answer, citations: {id, title, version, excerpt, score}[], mode }` (pgvector similarity search, top 4) |
| GET | `/api/policies` | `?category=` | `{ id, category, title, text, version, effective_date }[]` |
| GET | `/api/dashboard` | | see below |
| POST | `/api/validation/run` | | `{ ran_at, cases: {scenario_id, title, expected_path, actual_path, expected_route, actual_route, safety_ok, pass}[], summary: {total, passed, routing_accuracy, unsafe_resale: 0, mode} }` |
| POST | `/api/demo/reset` | | `{ ok: true }` (drops live cases created during demo, keeps seed) |

### SSE events (`GET /api/returns/{id}/run`)

Each event is `data: <json>\n\n`. Pause ~400–700 ms between agent steps in fallback mode so the UI can animate.

```json
{"type":"start","case_id":"RC-2026-000231","case_version":1}
{"type":"agent_start","agent":"customer_order","title":"Customer & Order Agent","step":1}
{"type":"agent_done","agent":"customer_order","run":<AgentRun>}
... router, product_inspection, safety_compliance, recovery_value, orchestrator ...
{"type":"checkpoint","task":<HumanTask>}          // zero or more
{"type":"status","status":"awaiting_approval"}
{"type":"complete","case":<ReturnCase>}
{"type":"error","message":"..."}
```

Step order: 1 `customer_order`, 2 `router`, 3 `product_inspection`, 4 `safety_compliance`, 5 `recovery_value` (skipped when path is `specialist` and quarantine is true), 6 `orchestrator`. On the `standard` path with complete evidence, confidence ≥ 0.80, no required checks and route `resale`, the orchestrator auto-approves under delegated authority (`approver: "Delegated authority rule DA-01"`), then 7 `recovery_routing` and 8 `customer_experience` run in the same stream and status ends `completed`.

### Dashboard (`GET /api/dashboard`)

```ts
{
  kpis: {
    returns_week: number;                 // scaled, synthetic
    evidence_complete_rate: number;       // KPI: complete evidence at intake (baseline 0.76)
    assessor_agreement: number;           // agreement AI proposal vs human decision
    recovery_value_inr: Money;            // sum net value of final routes
    recovery_uplift_pct: number;          // vs baseline "speed-first" routing
    unnecessary_disposal_rate: number;    // recycled with positive best net value
    repeat_inspection_rate: number;
    disputes_per_1000: number;
    traceability_rate: number;            // decisions with evidence + rule + approver
    unsafe_resale: number;                // must be 0
    avg_cycle_hours: number;
    ai_override_rate: number;             // humans overruling AI
  };
  by_path: Record<Path, number>;
  by_route: Record<Route, number>;
  by_category: {category: Category, returns: number, recovery_value: Money, agreement: number}[];
  trend: {week: string, returns: number, recovery_value: Money, agreement: number}[];   // 12 weeks
  by_store: {store_id: string, store_name: string, returns: number, agreement: number, evidence_complete_rate: number}[];
  model_usage: {calls: number, tokens: number, cost_usd: number, live_calls: number, fallback_calls: number};
  queue: {open_tasks: number, by_role: Record<Role, number>, oldest_hours: number};
}
```

## Non-negotiable rules (from D1–D3)

1. No agent can mark an item safe for resale. `HC-SAFETY` is required for every `small_electronics` resale/repair and every `personal_care` item with a broken seal or opened state; hygiene-sensitive apparel (swimwear, innerwear) with seal/liner removed is blocked from resale.
2. No agent sets, changes or withholds a refund. Refund is computed by the deterministic `refund_policy` service from order data and return window only.
3. Safety gate output (`blocked_routes`) is deterministic; the decision endpoint rejects a blocked route with 409.
4. Every agent output, human decision and system action writes an `audit_events` row. Approvals bind to `case_version`; new evidence invalidates open approvals.
5. Unknown policy or missing mandatory evidence → `on_hold` / `awaiting_evidence`, never a guessed disposition.
6. Execution is simulated (WMS, ERP, supplier portal, recycler booking, CRM); references look like `WMS-TRF-58213`, status `simulated`.

## Authentication (demo login, v1.1)

Demo-only login for the stakeholders in D1. Passwords are hardcoded in `backend/app/auth.py` and listed in `docs/DEMO_LOGINS.md`. Not for production: no lockout, no password reset, no SSO.

| Method | Path | Body | Returns |
|---|---|---|---|
| POST | `/api/auth/login` | `{ username, password }` | `{ token, user: User, expires_at }` or 401 `{detail: "Incorrect username or password"}` |
| GET | `/api/auth/me` | header `Authorization: Bearer <token>` | `User` or 401 |
| GET | `/api/auth/demo-users` | | `{ username, password, name, role, stakeholder, description }[]` (demo mode only) |

```ts
interface User {
  username: string; name: string;
  role: "leadership"|"returns_operations"|"store_associate"|"returns_assessor"|"quality"|"product_safety"|"merchandising"|"customer_service"|"customer"|"supplier"|"admin";
  stakeholder: string;              // D1 stakeholder group label
  can_decide: Checkpoint[];         // checkpoints this user may decide
  can_create_returns: boolean;
  home: string;                     // landing route after login, e.g. "/review"
  customer_id: string|null;         // set for role "customer"
  store_id: string|null;
}
```

Token: HMAC-SHA256 signed, 8-hour expiry. Frontend stores it in `localStorage` (`recircle.session`) and sends `Authorization: Bearer <token>` on every API call.

Enforcement in the POC:
- `POST /api/tasks/{id}/decision`: when a token is sent, `approver` and `role` are taken from the token (body values ignored), and the user must be allowed to decide that checkpoint (else 403 `"<Name> (<role>) is not authorised to decide <checkpoint>"`). Checkpoint permissions: HC-CONDITION → returns_assessor, quality, returns_operations; HC-SAFETY → product_safety; HC-DISPOSITION → merchandising, returns_operations; HC-DISPUTE → customer_service; admin → all.
- `POST /api/returns`: token roles allowed: store_associate, returns_operations, returns_assessor, customer, admin (403 otherwise).
- `POST /api/demo/reset`: admin only when a token is sent.
- Requests without a token keep working (backward compatible for scripts and the smoke test); the frontend always requires sign-in.
