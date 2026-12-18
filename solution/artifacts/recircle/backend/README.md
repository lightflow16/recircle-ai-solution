# ReCircle AI backend (POC)

FastAPI + Postgres 16 / pgvector backend for the Case B returns-to-resale proof of concept. It implements `../docs/API_CONTRACT.md`. All data is synthetic.

## Setup and run

```bash
cd backend
pip3 install -r requirements.txt
cp .env.example .env              # leave LLM_API_KEY empty for deterministic fallback mode
python3 -m app.seed               # drops and recreates schema, seeds data (seed 42), ~8 s
./run.sh                          # uvicorn on :8010 with --reload; logs: nohup ./run.sh > server.log 2>&1 &
./smoke.sh                        # end-to-end smoke test against the running server
```

Database: docker container `recircle-db` (`../docker-compose.yml`), host port **5435** (`postgresql://recircle:recircle@localhost:5435/recircle`). Port 5433 is taken on this machine by another Postgres installation, so the compose mapping was changed.

## Environment

| Variable | Default | Purpose |
|---|---|---|
| `DATABASE_URL` | `postgresql://recircle:recircle@localhost:5435/recircle` | Postgres + pgvector |
| `LLM_BASE_URL` | OpenAI | Any OpenAI-compatible gateway |
| `LLM_API_KEY` | empty | Empty = every agent runs its deterministic fallback (`mode: "fallback"`) |
| `LLM_MODEL` / `LLM_VISION_MODEL` / `EMBED_MODEL` | `gpt-4o-mini` / `gpt-4o` / `text-embedding-3-small` | Text agents / uploaded photo findings / policy embeddings (384 dims) |
| `SSE_STEP_DELAY` | `0.5` | Pause between agent steps on the SSE stream in fallback mode |

Live mode: JSON-mode chat completions, 20 s timeout, no retries; any error, timeout or malformed output falls back to the deterministic output and the run is labelled `fallback` (the error is written to the audit log). Tokens, latency and approximate cost (USD) are stored on each `agent_runs` row and summed in `/api/meta` and the dashboard. Embeddings use the local 384-dim hashed bag-of-words unless a key is present at seed time; re-run the seed after adding a key to switch the policy index to remote embeddings.

## Architecture map

| D3 component | Kind | File | Prompt |
|---|---|---|---|
| Returns Orchestrator Agent | agent | `app/agents/orchestrator.py` | `app/agents/prompts/orchestrator.md` |
| Customer & Order Agent | agent | `app/agents/customer_order.py` | `prompts/customer_order.md` |
| Product Inspection Agent | agent | `app/agents/product_inspection.py` | `prompts/product_inspection.md` |
| Safety & Compliance Agent | agent | `app/agents/safety_compliance.py` | `prompts/safety_compliance.md` |
| Recovery Value Agent | agent | `app/agents/recovery_value.py` | `prompts/recovery_value.md` |
| Recovery Routing Agent | agent | `app/agents/recovery_routing.py` | `prompts/recovery_routing.md` |
| Customer Experience Agent | agent | `app/agents/customer_experience.py` | `prompts/customer_experience.md` |
| Policy assistant (RAG) | LLM + pgvector | `app/rag.py` | `prompts/policy_assistant.md` |
| Product / return router (D2) | deterministic, rule ids `RR-xx` | `app/services/router.py` | none |
| Safety gate, rule table v2.3 (`SG-xx`) | deterministic | `app/services/safety_gate.py` | none |
| Recovery economics calculator | deterministic | `app/services/valuation.py` | none |
| Refund policy service | deterministic | `app/services/refund_policy.py` | none |
| WMS / ERP / supplier / recycler / repair / CRM adapters | simulated | `app/services/adapters.py` | none |
| Append-only audit | service | `app/services/audit.py` | none |

Other modules: `app/workflow.py` (the orchestrated run as a generator, shared by SSE `/run` and `/assess`), `app/actions.py` (intake, evidence versioning, dispute, human decisions), `app/cases.py` (read models), `app/dashboard.py` (KPIs), `app/scenarios.py` (7 demo cases), `app/media.py` (SVG illustrations and evidence photos), `app/llm.py` (gateway, fallback, cost, embeddings), `app/reference.py` (reasons, checklists, 31 policy clauses), `app/schema.sql`, `app/seed.py`.

Agent pattern (`app/agents/base.py`): each agent computes a deterministic fallback, asks the model to refine it in live mode, then passes the model output through a guard that re-imposes every field owned by a deterministic service. The model can explain, re-word, make a grade more conservative or pick another eligible route on a non-standard path. It cannot unblock a route, change a number, certify safety or touch the refund.

## Controls implemented

- Router precedence: dispute, recall, hygiene/safety restriction → specialist; unknown reason → hold; missing mandatory evidence → awaiting evidence (no disposition proposed); standard only with verified eligibility; otherwise agentic.
- Checkpoints: HC-CONDITION (confidence < 0.80 or conflict), HC-SAFETY (any required check), HC-DISPOSITION (non-standard path, disposal of positive-value item, price > INR 5,000), HC-DISPUTE. Standard path auto-approval under DA-01 only when all contract conditions hold.
- `POST /api/tasks/{id}/decision` returns 409 for a blocked route, for a task bound to an older case version, or for a task already decided. A failed specialist test blocks resale and repair and re-ranks the remaining routes.
- New evidence increments `case_version`, invalidates open approvals and tasks and resets status to `registered`.
- Every agent run, gate evaluation, human decision, refund evaluation and simulated system action writes `audit_events`.
- Validation (`POST /api/validation/run`) creates the 7 scenarios as flagged validation cases, runs them, scores them, then deletes them. `POST /api/demo/reset` deletes all non-seed cases.

## Known limitations

- Synthetic data only. Historical returns were processed through the real workflow in fallback mode, with simulated human decisions.
- Fallback inspection relies on checklist answers, notes and photo `findings` metadata; synthetic SVG photos are not analysed visually. Uploaded PNG/JPEG/WebP photos are analysed by the vision model in live mode only.
- Hashed embeddings are lexical, so policy retrieval is approximate in fallback mode.
- No authentication or RBAC: `approver` and `role` are taken from the request body.
