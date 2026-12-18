# D2. Architecture options & decision

**Case:** Case B — Returns-to-Resale & Circular Product Recovery (ReCircle AI)
**Deliverable:** D2 — Architecture options & decision
**Version:** 1.0
**Date:** 2026-12-11
**Owner:** Solution architecture (Team 15 / colleague ReCircle build)
**Classification:** Internal
**Status:** Frozen for jury presentation
**Authorship:** AI-assisted remap of colleague architecture

---

## Answer first

**RECOMMENDATION:** Select **Option 3 — Product- and Return-Aware Hybrid AI** (colleague score ≈ 4.35/5). Deterministic safety and refund services bound eight AI agents; qualified humans approve safety-relevant, high-value, low-confidence and disputed outcomes.

**FACT:** Scale is 80 stores + e-commerce and 14,000 returns/week; **ASSUMPTION (case):** 24% arrive with incomplete condition information (~3,360/week).

**Decision:** Hybrid assessment — store for low-risk grade A where rules allow; central returns centre for electronics, uncertain grades and repair; AI proposes, people decide.

---

## 1. Options compared

| Option | Pattern | Pros | Cons |
|---|---|---|---|
| O1 Store-first | Assessment mostly at store desk | Fast for apparel/homeware; local ownership | Inconsistent grades; weak electronics testing; hard to share evidence |
| O2 Centralised | Ship most returns to a centre | Consistent testing; specialist staff | Freight cost/time; store idle knowledge; customer wait |
| **O3 Hybrid (selected)** | Router chooses standard / agentic / specialist path by product + return reason | Matches risk to effort; one Item Passport; deterministic gates | Needs clear routing rules and approval policy |

## 2. Target architecture (from colleague build)

Returns-to-Resale: Agentic Solution Architecture Returns-to-Resale: Agentic Solution Architecture Case B (Retail). Supporting document for deliverables D1 to D5. Document version 0.1 Status Draft for team review Date 11 December 2026 Owner Team [name] Classification Internal. Illustrative case; synthetic data only. Executive summary Problem 14,000 returns per week are assessed inconsistently across 80 stores and returns centres. 24% arrive with incomplete condition information. Value is lost to unnecessary disposal, unsafe items risk returning to sale, and customers dispute outcomes they cannot see. Approach A hybrid, AI-triaged returns process. Eight AI agents capture evidence, grade condition, value each recovery route, propose a disposition and execute the paperwork. Deterministic controls enforce safety and refund rights. Qualified staff approve every safety-relevant or uncertain outcome. Decision Option O3, hybrid agentic assessment (weighted score 4.35 of 5), selected over store-first, centralised and fully autonomous AI options (Section 8). Outcome Consistent, evidenced decisions recorded per item; higher recovery value with zero unsafe resale; fewer disputes. Targets in Section 9. 1. Purpose, scope and baseline This document defines the target solution for assessing returned products and routing them to resale, repair, return to supplier or recycling. It covers four product groups: apparel, small electronics, homeware and personal care. Out of scope: changes to the retailer's published refund policy, warehouse management system replacement, and reverse-logistics carrier contracts. Baseline fact (case brief) Value Derived figure Stores, plus one e-commerce channel 80 Two return entry points: store desk and online portal Returns per week 14,000 Approximately 2,000 per day; 175 per store per week if evenly spread (AS-01) Returns with incomplete or inconsistent condition information 24% Approximately 3,360 items per week 2. Architecture principles ID Principle Implication P-01 Refund rights are independent of disposition Refund entitlement is determined by the existing refund policy (SV-02). Where condition affects entitlement, a customer-service colleague decides. No agent can reduce or deny a refund. P-02 Safety rules override value Hygiene, recall and electrical safety rules are deterministic (SV-01). A blocked route cannot be selected by any agent, regardless of recovery value. P-03 AI proposes; qualified people approve material risk Agents may suggest a route. Safety certification, high-value and low-confidence decisions require a named approver. P-04 Evidence before decision Each product group has a minimum evidence set (photos, checklist, test result). No disposition is proposed until it is complete. P-05 One record per item The Item Passport (SV-03) links reason, evidence, grade, rules applied, valuation, decision and approver. P-06 Optimise total outcome Routes are compared on net financial value and environmental impact, not processing speed alone. 3. Logical architecture Return channels Intake and assessment Decision Control Execution Online returns portal E-commerce returns Store returns desk 80 stores, tablet app Customer Photos, guided chat Reference data Catalogue, terms, recalls AG-01 Intake Reason, photos, checklist AG-02 Condition grading Vision and notes, grade A-D AG-03 Policy advisor Cited rules per group SV-01 Safety gate Hygiene, recall, electrical AG-04 Recovery valuation Net value per allowed route AG-05 Orchestrator Disposition and routing SV-02 Refund entitlement Existing policy, independent AG-08 Quality assurance Sampling, agreement, drift Human review queue Qualified checks, approvals SV-03 Item Passport Single record per item: Return reason Photos and checklist Condition grade Safety rules applied Route valuation Decision and approver Refund status Read and written by all agents and services Store resale Grade A, low-risk items Central returns centre Test, refurbish, repair AG-07 Partner recovery Supplier, repair, recycler AG-06 Customer care Status, evidence, disputes AI agent Deterministic service or record Human control Operational location Channel or source Figure 1. Logical architecture. Low-risk, high-confidence decisions pass from AG-05 directly to execution; all other decisions go through the human review queue (Section 7). Component catalogue ID Component Responsibility Cannot Model tier AG-01 Intake agent Guides the customer or store colleague through a structured return reason, product-group evidence checklist and photo capture. Normalises free-text reasons into a standard taxonomy. Flags missing evidence before the item is accepted. Refuse a return; decide refund. Small AG-02 Condition grading agent Analyses photos, checklist and colleague notes. Proposes condition grade A to D with evidence and a confidence score. Highlights conflicts between the customer's description and the inspection. Certify safety or functional fitness. Multimodal AG-03 Policy advisor agent Answers colleague and agent questions on disposition rules, hygiene rules and vendor terms, with citations to the approved policy version. Create or change policy. Small, with retrieval SV-01 Safety gate Deterministic rules per product group: hygiene seal, recall list, battery and electrical faults, expiry. Outputs permitted and blocked routes. Not AI; cannot be overridden by agents. None AG-04 Recovery valuation agent Calls a deterministic valuation tool for each permitted route (resale price by grade, handling, repair, freight, supplier credit, recycling cost, carbon estimate) and explains the result. Alter cost inputs. Small AG-05 Orchestrator agent Combines evidence, grade, permitted routes and valuation. Proposes disposition and location (store or central). Applies the approval policy: auto-route or send to human review. Select a blocked route; approve its own exceptions. Reasoning SV-02 Refund entitlement Existing refund policy engine. Uses purchase data and return reason. Runs independently of disposition. Not AI. None AG-06 Customer care agent Keeps the customer informed of assessment status, outcome and refund status, with the evidence used. Prepares an evidence pack when a customer disputes an outcome. Change refund or decision; resolve a dispute. Small AG-07 Partner recovery agent Drafts return-to-vendor claims against supplier terms, repair work orders and recycler bookings. Tracks supplier credits. Submit claims above an approval limit wit

## 3. Agentic overlay

Baggage Journey Transparency: Solution Architecture Baggage Journey Transparency: Solution Architecture Case C (Air Travel). Supporting document for deliverables D2 and D3. Document version 0.1 Status Draft for team review Date 11 December 2026 Owner Architecture and decision lead Classification Internal. Illustrative case; synthetic data only. 1. Purpose and scope This document defines the target logical architecture for passenger-facing baggage status and recovery communication. It covers the customer status model, exception handling, recovery case coordination, passenger communication and claims guidance. Out of scope: physical baggage handling and sortation systems, compensation decisioning, and changes to ground-handling partner contracts. Baseline from the case brief: approximately 55,000 checked bags per day across five airports; 1.8% of journeys with at least one missing or delayed scan (approximately 990 per day, see A-06); approximately 1,250 baggage status enquiries per week. 2. Architecture principles ID Principle Rationale Implication P-01 Customer status is based on verified facts only The case requires a clear distinction between verified facts and predictions. The Status Engine reads only verified ledger records. Inferred hypotheses are never shown to passengers. P-02 Deterministic core, AI at the edges Status must be consistent and repeatable across channels. Status is computed by rules. AI is used for interpretation, drafting and coordination. P-03 People own commitments Delivery promises and compensation carry operational and financial liability. Case ownership, delivery times and compensation require approval by a named role. P-04 Least privilege for agents Limits the impact of incorrect model output. Agents have read-only or draft-only tools. No agent writes verified records or sends non-template messages without review. P-05 Traceable by default Supports audit, dispute handling and the success measures. Each passenger message references the ledger event IDs it relies on. Each agent run is logged. P-06 Data minimisation Reduces privacy exposure when using AI services. Models receive bag tag, itinerary segment and event data only; no passenger profile or contact details. 3. Logical architecture Event sources Data and rules platform Agent services Control layer Consumers and accountable owners Bag scan messages Load, transfer, arrival Ground handlers Scans, handling notes Flight operations Delays, connections Courier partners Pickup, delivery proof Passenger reports App, airport desk C-02 Ingestion Validate, dedupe, order C-03 Bag Journey Ledger Append-only, per bag tag C-05 Status Engine Rules, status, exceptions C-04 Reconciliation sweep Missing-scan detection C-06 Agent orchestrator Classifies exceptions, dispatches specialist agents, tracks open items C-07 Reconciliation Gap analysis (inferred) C-08 Recovery coordinator Case draft, SLA tracking C-09 Passenger comms Template-based drafts C-10 Claims guidance Policy retrieval, citations C-11 Output guardrails Evidence check, restricted-data filter, commitment block C-12 Human review queue Approvals, write-back C-13 Audit and evaluation Logs from all components Passenger channels App, web, SMS, email Contact centre Console with evidence trail Baggage ops and stations Case owners Claims team Compensation decisions Deterministic service AI agent Control Consumer or accountable owner External source Figure 1. Logical architecture. Facts approved in C

## 4. Colleague decision narrative (source)

D2 · ReCircle AI | Architecture Options & Decision
✦
D2 · RECIRCLE AI · ARCHITECTURE OPTIONS & DECISION
Expand all (12)
Collapse all
Print / PDF
CASE B · 11 DEC 2026
ReCircle AI · Architecture Options & Decision
Retail returns-to-resale and circular product recovery · Three architecture options · Hybrid recommended conditionally · D1 approval acknowledged
Selected: Option 3 · Product- & Return-Aware Hybrid AI
14,000 Returns / Week · 80 Stores + E-Commerce
Deterministic Gates + Human-in-the-Loop
12-Section Accordion Architecture
01 · Executive Decision B…
02 · Business Context
03 · Architecture Drivers
04 · Credible Architectur…
05 · Comparative Capability
06 · Decision Criteria
07 · Evidence Confidence
08 · Business Value
09 · Recommended Target B…
10 · Decision Implications
11 · Architecture Decisio…
12 · Analytical Evidence
01
D2 / 01 OF 12
Executive Decision Brief
Use the return reason and product category to choose the right intelligence path; govern every route centrally.
RECOMMENDATION
Option 3
Product- and Return-Aware Hybrid AI
CASE SCALE
14,000/week
80 stores + e-commerce
EVIDENCE GAP
24%
3,360 returns/week, derived
Option
Design-level range /100
Decision
1 — Store-first
59.2–68.8
Credible baseline
2 — Central agentic
64.6–74.2
Alternative
3 — Hybrid
67.0–76.6
Conditional recommendation
Option 3 combines local qualified physical inspection, centralized policy and enterprise visibility, with conventional AI-assisted workflows for standard returns, bounded multi-agent coordination for recovery opportunities, and specialist-led processing for restricted or disputed cases. Apparel is the flagship POC; the enterprise design covers all four case categories.
Human direction: user endorsed the product/return-aware hybrid approach. Formal D2 quality evaluation and approved D1 artifact reconciliation remain pending. Scores are provisional design judgments; ranges overlap and do not prove superiority.
D2 · ARCHITECTURE OPTIONS & DECISION
01 / 12
02
D2 / 02 OF 12
Business Context & Prioritized Pain Points
The operating problem is fragmented evidence and inconsistent disposition—not simply slow returns.
Current-state ecosystem (case-derived conceptual view)
Current-state ecosystem (case-derived conceptual view)
01
Customer channels
Store returns
Online returns / collection
02
Fragmented
assessment
Store teams
Returns centres
Merchandising
03
Evidence gaps
Unlinked photos / checklists
Variable condition notes
Missing safety checks
04
Outcome
fragmentation
Resale / repair decisions
Supplier / recycling routes
Refund status and disputes
Conceptual as-is based on Case B; existing applications, process timing and site-level volumes have not been discovered.
ID
Pain / case evidence
Business consequence
Priority hypothesis
P1
Inconsistent return reasons and notes
Similar items get different routes
High
P2
Photos, checklists and inspections disconnected
Decisions difficult to justify
High
P3
Safety and hygiene rules missed
Unsafe resale risk
Critical
P4
Recovery value separated from costs
Local speed can destroy net value
High
P5
Limited refund and assessment visibility
Customer disputes
High
Success measures
Measure
Definition / measurement approach
Assessor agreement
Pairs agreeing on condition and disposition ÷ independently assessed pairs; report by category
Net recovery
Realized proceeds / credits less inspection, repair, handling and transport costs per eligible item
Unnecessary disposal / reinspection
Adjudicated avoi

## 5. Implications

- **AI may:** capture evidence, grade with confidence, cite policy, value routes, orchestrate, prepare customer updates and partner paperwork, sample for QA.
- **AI must not:** certify safety, change refund entitlement, override blocked routes, publish policy.
- **People:** approve H-01…H-06 checkpoints; own product-safety and refund outcomes.

## Open questions

- OQ-JUR: jurisdiction-specific hygiene/electrical rules — owner Product safety (ASSUMPTION: apply existing retailer policies with personal-care highest caution).
