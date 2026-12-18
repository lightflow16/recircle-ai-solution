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
