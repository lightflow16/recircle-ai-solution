# ReCircle AI frontend

Next.js (App Router) + React + TypeScript + Tailwind CSS v4 client for the ReCircle AI proof of concept (Case B Retail returns-to-resale). It builds against `../docs/API_CONTRACT.md` and talks to the FastAPI backend on port 8010. Synthetic data only.

## Run

```bash
cd recircle/frontend
npm install
# backend URL (default http://localhost:8010)
echo "NEXT_PUBLIC_API_URL=http://localhost:8010" > .env.local
npm run dev -- -p 3010          # http://localhost:3010
# background: nohup npm run dev -- -p 3010 > dev.log 2>&1 &
npm run build && npm run lint    # type-check, production build, lint
```

Start the backend first (`backend/run.sh`). If it is not reachable, every screen shows an error with that instruction and the top bar shows "Backend offline".

## Screen map

| Route | Screen | Main API calls |
|---|---|---|
| `/` | Overview: hero with D1 numbers, live KPIs, scroll-told hybrid architecture (Lenis + sticky diagram), seven agents, safeguards | `GET /api/dashboard` |
| `/returns/new` | Returns desk wizard: demo scenario or customer → order → line; channel, store, reason; category checklist, photos, notes, declarations; submit | `/api/scenarios`, `/api/customers`, `/api/orders`, `/api/stores`, `/api/reasons`, `/api/checklists/{category}`, `POST /api/returns`, `POST /api/returns/{id}/photos` |
| `/returns/[id]` | Case workspace and Item Passport: live SSE agent timeline (`?run=1` auto-runs), evidence, missing-evidence callout with add-and-re-run, customer and order checks, router, inspection grade, safety gate, recovery value by route, checkpoints with inline decision form (409 handled), approval stamps, refund panel, execution, messages, dispute, agent run log, audit trail | `GET /api/returns/{id}`, `GET /api/returns/{id}/run` (SSE), `POST /api/returns/{id}/evidence`, `POST /api/tasks/{id}/decision`, `POST /api/returns/{id}/dispute` |
| `/returns` | Case list with status, path, category and text filters | `GET /api/returns` |
| `/review` | Human review queue by role with SLA age and inline decisions | `GET /api/tasks?status=open`, `POST /api/tasks/{id}/decision` |
| `/customers`, `/customers/[id]` | Customer search; profile with KPIs, transactions, returns and timeline | `/api/customers`, `/api/customers/{id}` |
| `/products` | Catalogue by category with attributes; detail drawer (`?sku=`) with return stats | `/api/products`, `/api/products/{sku}` |
| `/policy` | Policy assistant with citations (pgvector retrieval) and clause list | `POST /api/policy/ask`, `GET /api/policies` |
| `/insights` | D1 scoreboard, 12-week trends, path and route mix, by category, by store, model usage and budget, validation run | `GET /api/dashboard`, `GET /api/meta`, `POST /api/validation/run` |
| `/track/[id]` | Customer-facing status page with refund, outcome, messages and dispute | `GET /api/returns/{id}`, `POST /api/returns/{id}/dispute` |

## Structure

- `src/lib/types.ts` contract types; `src/lib/api.ts` API client; `src/lib/format.ts` INR (en-IN), dates, labels; `src/lib/useApi.ts` fetch hook.
- `src/components/` shared design-system components: `RouteMarker` (colour + shape), `GradeFrame`, `Stamp` (solid approved, dashed pending), `StatusChip`, `PathBadge`/`ModeBadge`, `AgentCard`, `Timeline`, `DecisionForm`, `KpiTile`, `Money`, `Charts`, `States` (skeleton, error, empty), `Reveal`, `LenisProvider`, `TopBar`.
- Design tokens from `../docs/design-tokens.css` are mapped into Tailwind `@theme` in `src/app/globals.css`. licensed display fonts are not bundled; the stacks fall back to Segoe UI / Arial.

## Demo flow

1. Returns desk → pick a prepared scenario → continue through details and evidence → Register and run assessment.
2. The case workspace streams the orchestration: Customer & Order → router → Product Inspection → Safety & Compliance → Recovery Value → Orchestrator, then checkpoints appear as dashed stamps.
3. Approve the checkpoint inline or from the review queue; the backend runs Recovery Routing and Customer Experience and the case completes with solid stamps, simulated execution references and the customer message.
4. Insights reflects the new decision; Run validation replays the prepared scenarios.
