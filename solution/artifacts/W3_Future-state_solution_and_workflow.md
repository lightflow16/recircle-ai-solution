# D3 Future-state solution & workflow (SYNTHETIC dry-run case)

## 1. How the new process works

The chosen option is OPT-B. Exceptions flow into one ranked queue; people decide and approve.

## 2. Swimlane

| Step | Customer | Exceptions analyst | AG-1 Triage recommender | AG-2 Contact drafter | Billing operations manager |
|---|---|---|---|---|---|
| 1 | Reports issue | | | | |
| 2 | | | AG-1 ranks the queue; the analyst reviews and checks every ranking | | |
| 3 | | Works the top 40 | | | |
| 4 | | | | AG-2 drafts a note; the analyst checks and approves it before sending | |
| 5 | | | | | Approves every bill adjustment (FACT) |

## 3. Exceptions and safeguards

If AG-1 is unavailable the analyst uses the rules-only order (OPT-A). AG-2 drafts are never sent without approval.

## 4. RBAC

| Actor | Tier | May do |
|---|---|---|
| AG-1 | recommend | Rank; reviewed by analyst |
| AG-2 | draft | Draft; approved by analyst |
| Billing operations manager | human | Approve adjustments |
