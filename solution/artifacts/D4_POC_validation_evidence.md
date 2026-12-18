# D4. POC / validation evidence

**Case:** Case B — ReCircle AI
**Deliverable:** D4 — POC / validation evidence
**Version:** 1.0
**Date:** 2026-12-11
**Status:** Accepted for jury demonstration (not formally scored)
**Authorship:** Remap of colleague ReCircle working PoC

---

## What was built

Working proof of concept implementing D2 Option 3 and the D3 workflow:

# ReCircle AI

Working proof of concept for Case B (Retail): returns-to-resale and circular product recovery.

It implements the selected D2 architecture, Option 3 (Product- and Return-Aware Hybrid AI), and the D3 future-state workflow. Each return is checked, routed to a standard, agentic or specialist path, and assessed by the Returns Orchestrator Agent and six specialist agents. Qualified people approve every safety-relevant, uncertain, disputed or exceptional outcome.

## What it proves

| Deliverable claim | Where it is shown in the app |
|---|---|
| One record per return, with connected evidence (D1: 24% incomplete information) | Case workspace: evidence, missing-evidence request, audit trail |
| Product/return router chooses standard, agentic or specialist path (D2 Option 3) | Live orchestration timeline, router rule ID |
| Seven agents coordinate the work (D3) | Agent cards in the timeline; prompts in `backend/app/agents/prompts/` |
| AI does not certify safety | Deterministic safety gate; blocked routes cannot be approved (HTTP 409); HC-SAFETY task |
| AI does not set or change refunds | Separate refund policy service and refund panel |
| Humans make final decisions and can overrule AI | Review queue, approval stamps, "Human overrode AI" marker |
| Recovery value compared with handling cost | Route valuation with workings for resale, repair, supplier return and recycle |
| Success measures (D1) | Insights dashboard; validation run over prepared scenarios |

## Architecture

| Layer | Technology |
|---|---|
| Frontend | Next.js (App Router), React, TypeScript, Tailwind CSS, Lenis smooth scroll |
| API | FastAPI (Python 3.12), server-sent events for the live agent run |
| Data | PostgreSQL 16 with pgvector: customers, stores, products, orders (transactions), order lines, returns, evidence, policies, agent runs, approvals, refunds, messages, audit events |
| Retrieval | pgvector cosine search over approved policy clauses and product descriptions |
| Models | Any OpenAI-compatible gateway. Without a key, each agent runs its deterministic fallback and is labelled "fallback" |

The API contract is in `docs/API_CONTRACT.md`. Source deliverables are in `docs/`.

## Run locally

```bash
# 1. Database (Postgres 16 + pgvector on port 5435)
docker compose up -d

# 2. Backend on http://localhost:8010
cd backend && ./run.sh

# 3. Frontend on http://localhost:3010
cd frontend && npm install && npm run dev -- -p 3010
```

To use live models, copy `backend/.env.example` to `backend/.env` and set `LLM_BASE_URL`, `LLM_API_KEY` and the model names. Never commit `.env`.

## Data

All customers, orders, products, policies and photos are synthetic, generated with a fixed seed. Enterprise actions (inventory, ERP, supplier portal, recycler booking, customer messaging) are simulated and labelled as such. No real refunds or inventory changes are made.


## Stack

| Layer | Technology |
|---|---|
| Frontend | Next.js App Router, React, TypeScript, Tailwind |
| API | FastAPI, SSE for live agent runs |
| Data | PostgreSQL 16 + pgvector |
| Models | OpenAI-compatible gateway; deterministic fallbacks without a key |

## What the PoC proves

| Claim | Where shown |
|---|---|
| One record per return with connected evidence | Case workspace + audit trail |
| Router chooses standard / agentic / specialist path | Live orchestration timeline |
| Seven agents coordinate | Agent cards + prompts under `backend/app/agents/prompts/` |
| AI does not certify safety | Deterministic safety gate; HTTP 409 on blocked approve |
| AI does not set refunds | Separate refund policy service |
| Humans can overrule AI | Review queue + override marker |
| Recovery value vs handling cost | Route valuation workings |

## API contract (excerpt)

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

Seed (synthetic only, deterministic seed 42): 12 stores (10 stores across Indian cities, 1 central returns centre `RC-CHN`, 1 e-commerce `ECOM`), 120 customers, 8 suppliers, 80 products (20 per category, INR prices), ~900 orders with ~1,400 lines over the last 180 days, ~140 historical returns already decided (for dashboard history), ~30

## Validation approach

- Synthetic seeded customers, orders, products, policies and photos.
- Prepared scenarios exercised through the case workspace and insights dashboard.
- Enterprise actions (ERP, supplier portal, recycler) are simulated and labelled as such.

## Lessons

1. Deterministic gates must sit **outside** the LLM path or blocked routes reappear under model drift.
2. Missing-evidence loops are the highest-leverage UX for the 24% incomplete cohort.
3. Separating refund from disposition prevents AI from appearing to “deny” customer rights.
