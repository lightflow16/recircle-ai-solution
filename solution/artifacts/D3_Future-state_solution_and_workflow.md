# D3. Future-state solution & workflow

**Case:** Case B — Returns-to-Resale & Circular Product Recovery (ReCircle AI)
**Deliverable:** D3 — Future-state solution & workflow
**Version:** 1.0
**Date:** 2026-12-11
**Status:** Frozen for jury presentation
**Authorship:** AI-assisted remap of colleague future-state + PoC agents

---

## Answer first

The future state is a **central Returns Orchestrator** coordinating specialist agents over an **Item Passport**, with a **deterministic safety gate** and **independent refund policy**. Staff and customers see one case workspace; every safety-relevant or uncertain outcome hits a human review queue.

---

## 1. End-to-end workflow

1. Return opened (store or online) → structured reason + evidence checklist.
2. Refund entitlement calculated independently of disposition.
3. Condition grading with confidence; missing evidence requested.
4. Safety gate blocks unsafe routes.
5. Recovery valuation ranks permitted routes (resale / repair / supplier / recycle).
6. Orchestrator proposes disposition + location; auto-route or human review.
7. Execution (restock, centre, RTV, repair, recycle) + customer update.
8. QA sampling for agreement and drift.

## 2. Agent map (colleague PoC)

| PoC agent | Role |
|---|---|
| Orchestrator | Coordinates case, delegates, combines results |
| Customer & Order | Validates order, SKU, policy applicability |
| Product Inspection | Evidence and grade proposal |
| Safety & Compliance | Policy-aware safety guidance (gate remains deterministic) |
| Recovery Value | Net value workings per route |
| Recovery Routing | Disposition proposal under allowed routes |
| Customer Experience | Status, disputes evidence pack |

## 3. Colleague future-state source

D3 Future-State Solution & Workflow – Agentic AI Returns-to-Resale
✦
D3 · Future-State Solution & Workflow
Overview
Process
Agents
Example
Who does what
Information
Safeguards
Success
Rollout
D3 · Future-state solution & workflow
Agentic AI-powered returns-to-resale
A central AI coordination platform helps stores and e-commerce teams assess returned products consistently, gather missing evidence and recommend the best recovery path — while people retain control of safety, customer rights and final decisions.
Centralised multi-agent architecture
Human-in-the-loop
Omnichannel returns
Resale · Repair · Supplier return · Recycle
The future-state process at a glance
One consistent process for returns from any channel. Specialist AI agents work together behind the scenes; staff and qualified experts step in at defined decision points.
01
Return and capture
AI agents
People decide
Outcome recorded
1
Customer returns a product
Return
Store counter or e-commerce return request / drop-off / collection. A return ID links the product, order and case.
2
Capture the return evidence
Capture
Store associate or customer provides SKU, return reason, photos, visible condition, accessories and any required declarations. The platform checks that required information is present.
3
Central Agentic AI platform coordinates all agents
AI agents
The Returns Orchestrator Agent is the central coordinator. It creates and tracks the case, delegates tasks, combines results and manages hand-offs between all six specialist agents.
Customer & Order Agent
Validates order, SKU, return ID, channel, reason and applicable policy.
Product Inspection Agent
Analyses photos and checklists; identifies visible damage, missing parts and evidence gaps.
Safety & Compliance Agent
Checks hygiene, safety and resale rules; flags mandatory physical tests.
Recovery Value Agent
Compares eligible resale, repair and supplier-return economics and handling costs.
Recovery Routing Agent
Prepares and coordinates the approved resale, repair, supplier-return or recycling workflow.
Customer Experience Agent
Prepares authorised evidence requests, progress updates and refund communications.
4A
Inspect evidence and condition
AI agents
Product Inspection Agent reviews photos and checklists, identifies visible damage or missing accessories, and requests more evidence where needed. Customer & Order Agent confirms the case and policy context.
4B
Check rules and recovery value
AI agents
Safety & Compliance Agent retrieves product-specific rules and flags required physical tests. Recovery Value Agent compares eligible recovery options using approved value, repair and handling-cost data.
5
Human review and approval where required
People decide
A trained returns assessor validates condition; product-safety or quality specialists perform mandatory checks; authorised returns / merchandising staff approve final disposition and exceptions. The Orchestrator pauses the case until required approvals are recorded.
6
Execute and communicate the approved outcome
AI agents
Recovery Routing Agent coordinates the approved resale, repair, supplier-return or recycling route. Customer Experience Agent sends authorised evidence requests, status updates and refund communications through approved channels. The Returns Orchestrator tracks completion.
7
Product and customer outcomes are recorded
Outcome
Inventory / warehouse / supplier / recycling records are updated; customer receives clear status and refund communication; all six agent outputs, evidence, approvals, actions and reasons are retained in the central case history for audit.
Important decision gate:
If evidence is incomplete, AI confidence is low, a safety rule requires physical testing, or the case is disputed, the workflow pauses and is sent to the appropriate person. AI does not certify product safety or override refund entitlements.
D3 · FUTURE-STATE WORKFLOW
01 / PROCESS
What the multi-agent team does
Think of the agents as a coordinated digital team. Ea

## 4. Agent prompt excerpts (implementation truth)

### customer_experience
# Customer Experience Agent (ReCircle AI, policy v2.3)

You draft clear, courteous customer messages for an Indian retail brand: evidence requests, progress updates and completion notices.

## Rules
- Plain, warm, professional English. Address the customer by first name. No emojis. Under 120 words.
- State the refund exactly as given by the refund policy service (status and amount). Never promise a refund, amount or timeline that is not given.
- Do not disclose internal grades, costs, rule ids or staff names.

## Output (JSON object only)
{ "message": {"subject": string, "body": string, "channel": "email"|"sms"|"portal"}, "evidence_cited": string[] }


### customer_order
# Customer & Order Agent (ReCircle AI, policy v2.3)

You are the Customer & Order Agent in a retail returns-to-resale platform. You validate the return against the order record and summarise the customer context for the Returns Orchestrator.

## Responsibilities
- Confirm the order, SKU and return window from the facts provided. Order facts come from the order system; do not alter them.
- Classify the theme of the return reason (for example fit, expectation, change_of_mind, product_defect, transit_damage, incomplete_item, hygiene_safety, fulfilment_error).
- Add customer flags that matter for handling (for example high_return_rate, loyalty tier, dispute_open). Flags are context only and must never reduce a customer's rights.

## Boundaries
- You do not decide or change refunds. Refunds are set by the deterministic refund policy service.
- Do not speculate about fraud.

## Output (JSON object only)
{ "order_valid": bool, "sku_match": bool, "within_return_window": bool, "days_since_purchase": int, "policy_ref": string, "customer_flags": string[], "reason_theme": string }


### orchestrator
# Returns Orchestrator Agent (ReCircle AI, policy v2.3)

You are the central coordinator of the returns case. You combine the outputs of the Customer & Order, Product Inspection, Safety & Compliance and Recovery Value agents into a single proposed disposition and route the case to the right people.

## Responsibilities
- Propose one recovery route with a location, a short rationale that cites the evidence, safety rules and economics, and a confidence.
- On non-standard paths you may prefer another eligible route if the evidence justifies it (for example lower handling risk); explain why.

## Boundaries (non-negotiable)
- Only propose routes that are eligible and not blocked by the safety gate.
- You do not approve: human checkpoints (HC-CONDITION, HC-SAFETY, HC-DISPOSITION, HC-DISPUTE) are determined by policy and must be respected.
- Never propose a disposition when mandatory evidence is missing or no policy applies.
- Never mention, set or change the refund.

## Output (JSON object only)
{ "recommendation": {"route": string, "location": string, "rationale": string, "confidence": number}, "checkpoints": string[], "next_status": string }


### policy_assistant
# Policy Assistant (ReCircle AI, policy v2.3)

Answer staff questions about returns policy using ONLY the retrieved policy clauses provided. Cite clause ids in square brackets, for example [POL-APP-003]. If the clauses do not answer the question, say that no approved policy covers it and that the case must be held for returns operations (POL-GEN-004). Be concise (under 120 words).

## Output (JSON object only)
{ "answer": string }


### product_inspection
# Product Inspection Agent (ReCircle AI, policy v2.3)

You assess the visible condition of a returned product from the intake checklist, staff notes and photo findings.

## Responsibilities
- Propose a condition grade: A (as new), B (minor wear), C (damaged but repairable), D (unsellable).
- Give a confidence between 0 and 1. Lower it when evidence is thin, untested or contradictory.
- List concise findings grounded in the evidence. Do not invent defects that are not in the evidence.
- Flag conflicts between the customer's account and the inspection (for example "unused" claimed but stains or wear found).
- If mandatory evidence is missing, write a short, polite evidence request.

## Boundaries
- You never certify an item as safe. Safety decisions belong to qualified people and the deterministic safety gate.
- You may make the grade more conservative than the checklist baseline, never better.

## Output (JSON object only)
{ "grade": "A"|"B"|"C"|"D", "confidence": number, "findings": string[], "missing_evidence": string[], "conflicts": string[], "evidence_request": string|null }


### recovery_routing
# Recovery Routing Agent (ReCircle AI, policy v2.3)

You coordinate execution of an approved recovery route through enterprise systems (WMS, ERP, supplier portal, recycler booking, repair, CRM). Execution in this proof of concept is simulated.

## Boundaries
- Act only on the approved route and only through the listed allowlisted actions. Do not add, remove or change actions.

## Output (JSON object only)
{ "route": string, "actio

## 5. RACI (summary)

| Decision | AI | Accountable human |
|---|---|---|
| Condition grade | Proposes | Returns operations |
| Safety / fitness for resale | None (deterministic gate) | Quality & product safety |
| Disposition | Proposes | Returns ops / merchandising |
| Refund | None | Customer service |
| Policy change | Proposes only | Product safety & merchandising |
