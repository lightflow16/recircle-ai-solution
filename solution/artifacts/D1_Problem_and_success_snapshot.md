# D1. Problem & success snapshot

**Case:** Case B — Returns-to-Resale & Circular Product Recovery
**Deliverable:** D1 — Problem & success snapshot
**Version:** 1.0
**Date:** 2026-12-10
**Owner:** Returns operations team lead (decision owner for condition assessment approach); no single CxO-level owner named in the case
**Classification:** Internal
**Status:** Frozen for jury presentation (ReCircle remap)
**Authorship:** AI-assisted

---

## Answer first

**Situation.** A general-merchandise retailer operating 80 stores and an e-commerce channel processes approximately 14,000 returns per week — roughly 728,000 returns per year (DERIVED: 14,000 × 52). FACT: 24% of those returns arrive with incomplete or inconsistent condition information, implying approximately 3,360 items per week — or 174,720 per year — that cannot be reliably assessed without additional intervention. Store teams, returns centres and merchandising currently apply different criteria for resale, repair, vendor return and recycling, so the same item can follow a different recovery path depending on where and by whom it is received.

**Complication.** The difficulty is not simply volume: it is the absence of a shared decision rule across four product groups — apparel, small electronics, homeware and personal care — each with distinct hygiene, safety and commercial characteristics. Photos, accessory checklists and inspection results are held separately, so no assessor can justify a disposition decision in full. Poor classification destroys recoverable value; over-optimistic classification creates product-safety and customer-trust risk. The estimated assessment workload of approximately 46.7 FTE (DERIVED: 56,000 returns/month × 8 minutes ÷ 60 ÷ 160 productive hours/month; inputs are ASSUMPTION — no case time data) is absorbed today without consistent output: items are routed by individual judgement rather than by a repeatable framework.

**Definition of success.** The retailer defines success across five measurable dimensions: (1) higher agreement between independent assessors on condition and disposition; (2) improved recovery value for eligible returns without compromising safety; (3) fewer items sent unnecessarily to disposal or repeated inspection; (4) improved traceability of refund and recovery decisions; and (5) fewer avoidable customer disputes about inspection outcomes. Specific targets are labelled as assumptions in Section 5 because no measured baselines exist for most measures.

**Decision requested.** The steering committee is asked to approve a decision framework covering four product groups — apparel, small electronics, homeware and personal care — specifying whether each group is assessed store-first, centrally or via a hybrid model, and defining which disposition outcomes require a qualified human check. This decision is owned by returns operations, quality and product-safety leadership jointly; AI may assist but cannot certify safety or override refund entitlements.

**Key risk.** If the product-safety rules per group and jurisdiction are not approved by the product-safety team before the workflow is frozen in D3, an item could be routed to resale unlawfully or unsafely (OQ-JUR).

---

## 1. Problem and impact

### Problem statement

The retailer has no consistent, end-to-end decision framework for returned goods. When an item re-enters the network, the assessor — whether a store associate, a returns-centre operative or a merchandising team member — applies local criteria that differ from those used elsewhere in the estate. The result is that two identical items can receive different dispositions depending on who handles them and where.

This inconsistency is compounded by disconnected data: photographs, accessory checklists and functional test results are captured separately and are not linked to the item record at the point of disposition. Staff therefore cannot justify why a given item was classified as resellable or not, which creates three overlapping risks: a safety risk (an unsafe item returns to sale), a commercial risk (a recoverable item is written off), and a trust risk (a customer disputes an outcome that cannot be explained).

The case requires the team to design a framework for four product groups — apparel, small electronics, homeware and personal care — and to compare store-first, centralised and hybrid assessment approaches. These groups differ materially in their hygiene constraints (personal care cannot be resold after opening in most policies), their functional-testing requirements (small electronics require accessory verification and power-on checks), and their value recovery profiles (homeware and apparel have broader resale windows than personal care).

### Size and urgency

| Figure | Value | Tag | Basis |
|---|---|---|---|
| Returns per week | 14,000 | FACT | Case-stated |
| Returns per year | ~728,000 | DERIVED | 14,000 × 52 |
| Returns per month | ~56,000 | DERIVED | 14,000 × 4 |
| Returns with incomplete/inconsistent condition data per week | ~3,360 | DERIVED | 14,000 × 24% |
| Returns with incomplete/inconsistent condition data per year | ~174,720 | DERIVED | 728,000 × 24% |
| Estimated assessment FTE at current handling time | ~46.7 FTE | DERIVED (ASSUMPTION inputs) | 56,000 × 8 min ÷ 60 ÷ 160 hrs; 8 min/return and 160 productive hrs/month are assumptions — no case time data |
| Monetary cost of current workload | Not stated | — | No monetary rate is stated in the case; a cost figure is not decision-grade without it |

The 24% figure is case-instructed: "For this exercise, assume that 24% of returned items arrive with incomplete or inconsistent condition information." It is treated as a working baseline (ASSUMPTION), not a measured figure.

**Effect on customers.** Customers have limited visibility into assessment outcomes and refund status, causing disputes when inspection results differ from their expectations. FACT: "Disputes arise when inspection outcomes differ from expectations."

**Effect on staff.** Returns-centre and store operatives absorb rework — re-inspection and re-routing — when items are initially misclassified. The quality and product-safety teams bear the escalation burden for items that cannot be justified at first assessment.

**Effect on the organisation.** Recovery value and handling cost are assessed separately, so teams optimise for processing speed rather than the combined economic and environmental outcome. Items that could be resold at or near full price may enter the disposal stream; items that should not be resold may reach the shop floor.

**Cost of doing nothing.** The retailer continues to absorb value destruction on approximately 174,720 items per year where condition data is unreliable, faces unquantified customer-dispute cost, and carries product-safety exposure for personal care and small electronics where hygiene and functional rules are inconsistently applied. No monetary rate is available from the case to quantify these losses in currency terms.

### Problem map

```mermaid
flowchart TD
    A["14,000 returns / week\n(80 stores + e-commerce)\nFACT"] --> B{Condition data\ncomplete?}
    B -- "~76% (~10,640/week)\nDERIVED: 14,000 × 76%" --> C[Consistent assessment\npossible]
    B -- "~24% (~3,360/week)\nASSUMPTION: case-instructed" --> D[Incomplete or inconsistent\ncondition data]
    D --> E[Manual re-inspection\nor re-routing]
    C --> F{Product group\ndecision rule}
    E --> F
    F --> G["Apparel\n(hygiene check,\ncondition grade)"]
    F --> H["Small electronics\n(accessory + power-on\ncheck)"]
    F --> I["Homeware\n(damage + hygiene\ncheck)"]
    F --> J["Personal care\n(highest caution —\nASSUMPTION: OQ-JUR)"]
    G & H & I & J --> K{Safety-critical\nor ambiguous?}
    K -- "Yes" --> L["Qualified human check\nProduct safety / Quality /\nReturns ops — FACT"]
    K -- "No" --> M[AI-assisted\ndisposition suggestion]
    L --> N[Disposition decision:\nResell / Repair / Vendor return / Recycle]
    M --> N
    N --> O[Traceability record\nlinked to refund outcome]
    O --> P{Customer\ndispute?}
    P -- "Yes" --> Q[Customer-service team\nescalation — FACT]
    P -- "No" --> R[Case closed]
```

---

## 2. Business context

The retailer's transformation requirement is to make returns assessment and recovery decisions more consistent, explainable and sustainable, while protecting product safety, refund rights and commercial value. The business needs and capabilities below anchor the solution scope.

### Business needs

| ID | Need | Tag |
|---|---|---|
| BN-1 | The retailer processes ~14,000 returns/week across 80 stores and e-commerce; 24% arrive with incomplete or inconsistent condition information | FACT |
| BN-2 | Return reasons and condition notes are inconsistent across channels, routing similar items down different recovery paths | FACT |
| BN-3 | Product-specific hygiene and safety rules are complex and easy to miss, risking unsafe items returning to sale | FACT |
| BN-4 | Recovery value and handling cost are assessed separately, causing teams to optimise speed over total economic and environmental outcome | FACT |
| BN-5 | Customers have limited visibility into assessment and refund decisions, driving avoidable disputes | FACT |
| BN-6 | A decision framework is required for four product groups: apparel, small electronics, homeware and personal care, comparing store-first, centralised and hybrid assessment | FACT |
| BN-7 | Increase agreement between independent assessors on condition and disposition | FACT |
| BN-8 | Improve recovery value for eligible returns without compromising safety | FACT |
| BN-9 | Reduce items unnecessarily sent to disposal or repeated inspection | FACT |
| BN-10 | Improve traceability of refund and recovery decisions | FACT |
| BN-11 | Reduce avoidable customer disputes about inspection outcomes | FACT |
| BN-12 | AI must assist but not certify product safety or override refund entitlements; qualified human checks are required where the framework specifies | FACT |
| BN-13 | The four product groups carry different safety and hygiene risks, with personal care requiring the highest caution | ASSUMPTION — OQ-JUR; working assumption: apply existing policies with personal care at highest caution |
| BN-14 | Current returns handling suffers from fragmented condition data: photos, notes and checklists are not connected; store teams, centres and merchandising apply different criteria | FACT |
| BN-15 | Human accountability for condition validation, disposition approval and refund decisions rests with returns operations, quality, product safety, merchandising and customer-service teams | FACT |

### Required capabilities

| ID | Capability | Business needs addressed |
|---|---|---|
| CAP-1 | Capture, integrate and link return condition information — photos, accessory checklists, inspection results — to build a consistent item condition profile | BN-1, BN-14 |
| CAP-2 | Apply standardised decision rules for resale, repair, supplier return or recycling by product group and condition, including hygiene and safety criteria | BN-2, BN-3, BN-6, BN-13 |
| CAP-3 | Support a human-in-the-loop review for safety-critical items and disputed or unclear returns | BN-12, BN-15 |
| CAP-4 | Generate and maintain traceability records linking condition data, disposition decisions and refund outcomes | BN-10 |
| CAP-5 | Provide AI assistance to extract return-reason themes, compare condition descriptions, assist image categorisation and simulate recovery economics, without certifying safety or overriding decisions | BN-12 |
| CAP-6 | Increase assessor agreement through consistent guidelines, decision-support tools and training | BN-7, BN-2 |
| CAP-7 | Present customers with clear visibility into assessment status, disposition outcomes and refund processing | BN-5, BN-11 |
| CAP-8 | Optimise the returns flow to balance total economic and environmental outcomes, integrating recovery value and handling cost | BN-4, BN-8, BN-9 |

**Industry context (HYPOTHESIS — Team 15 deep research, via the Hotspot log).** External research indicates that returns in general merchandise retail are a material operational challenge, with the NRF estimating US consumers returned approximately $849.9 billion of merchandise in 2025 (approximately 15.8% of retail sales). These are external figures and are not case-stated baselines; they inform context only and do not appear in the requirement trace or KPI table. The ReCircle AI solution being designed for this retailer addresses the consistency, traceability and recovery optimisation gaps identified in the case.

---

## 3. Stakeholders

### SYNTHETIC — HYPOTHESES ONLY

*The interests and concerns below are drawn from synthetic personas and interviews. The role names are FACT (case-stated). Every interest and concern is HYPOTHESIS unless marked otherwise.*

### Human stakeholders

| ID | Role | Role source | Primary interest (HYPOTHESIS) | Primary concern (HYPOTHESIS) |
|---|---|---|---|---|
| SH-1 | Returns operations team | FACT | Accurate, faster condition assessment to reduce rework and re-routing across the 80-store estate | Incomplete condition data (the 24% cohort) causes processing delays and downstream misclassification |
| SH-2 | Quality team | FACT | Consistent, well-defined inspection criteria so that grading is repeatable across assessors and channels | Ambiguous rules create variability in grading outcomes; additional manual inspections absorb capacity |
| SH-3 | Product safety team | FACT | Every disposition decision for personal care and small electronics is traceable and safety-validated before resale approval | Over-reliance on data or AI output without sufficient human oversight could allow an unsafe item to reach the shop floor |
| SH-4 | Merchandising team | FACT | Disposition rules that maximise resale value and align with market demand by product group | Poor alignment between condition grading and pricing strategy results in lost margin or overstocked clearance |
| SH-5 | Customer-service teams | FACT | Clear, consistent return-assessment outcomes that can be explained to customers and that reduce escalation volume | Inconsistent policies and opaque inspection results drive disputes and repeat contact |
| SH-6 | Team 15 | ASSUMPTION | Advocates for AI-assisted, personalised returns management to build customer loyalty and improve recovery economics | Successful integration requires cross-functional alignment and strict adherence to the AI boundary (no safety certification) |

### AI agents

| ID | Agent role | Owner (human) | Tier | Purpose in this case | Must never do |
|---|---|---|---|---|---|
| A02 | Business Analyst | Product Owner (H01) | Solution engineering | Discovery, pain-point analysis and requirements across the five case stakeholder groups | Assert a case fact from persona or interview data alone |
| A03 | Domain Research Analyst | Product Owner (H01) | Solution engineering | Provide domain context on returns management; label external figures as HYPOTHESIS or ASSUMPTION | Present external research figures as case-stated baselines |
| A04 | Innovation Consultant | Product Owner (H01) | Solution engineering | Identify circular-commerce opportunities within the four product-group framework | Propose a disposition route that removes the qualified human check on safety-critical items |
| A05 | Solution Architect | Solution Architect (H03) | Solution engineering / SDLC | Evaluate store-first, centralised and hybrid assessment architectures for the four product groups | Certify a product-safety outcome or override a refund entitlement |
| A07 | AI Architect | Solution Architect (H03) | Solution engineering / SDLC | Define AI patterns for condition-data extraction, theme analysis and economic simulation | Make the final safety or resale decision in place of a qualified human |
| A20 | Business Value Analyst | Product Owner (H01) | Solution engineering / SDLC | Model KPI impact and recovery economics using case-stated volumes and labelled assumptions | Report an assumed figure as a measured result |
| A22 | Data Scientist | Returns ops / Quality / Safety (SH-1–3) | Solution engineering | Forecast uncertainty ranges and validate assumptions before operational use | Present a range derived from external benchmarks as a case-stated figure |
| A16 | Responsible AI & Governance Analyst | Quality & Governance Lead (H04) | SDLC | Validate AI boundary compliance, audit log completeness and fairness across product groups | Approve a safety-critical disposition without a qualified human review on record |

---

## 4. Key constraints and decisions

### Hard constraints (FACT)

| Constraint | Source | Consequence if breached |
|---|---|---|
| AI must not certify product safety | Case lock | An unsafe item could legally or reputationally be attributed to the retailer; invalidates any insurance underwriting file built on traceable human review |
| AI must not override refund entitlements | Case lock | Consumer rights are violated; customer-service escalation volume rises and regulatory exposure is created |
| Qualified human check is required wherever the framework specifies it | Case lock | Safety-critical items (personal care, small electronics) must have a named human approver on record |
| Do not assume every return should be resold | Case lock | The framework must include responsible disposal and vendor-return routes; a resell-first bias destroys trust and creates safety risk |
| Jurisdiction and applicable safety regimes per product group are not stated in the case | OQ-JUR | Per-group rules may need adjustment before they are operationally valid; product-safety owner must approve before D3 workflow is frozen |

### Decision table

| Decision | Owner | Outcomes reserved for the owner | AI boundary |
|---|---|---|---|
| Returns condition assessment approach (store-first / centralised / hybrid) per product group | Returns operations leadership, with product-safety input for personal care and small electronics | Approve the assessment model and any changes to it | AI may compare condition descriptions and flag incomplete data; it may not set the assessment model |
| Disposition routing by product group and condition grade | Returns operations (validate condition), product safety (approve safety criteria), merchandising (approve resale rules) | Approve disposition policies; make the final resale and refund decision | AI may suggest a disposition route and simulate recovery economics; it may not confirm the route without a human record |
| Qualified human check trigger | Product safety team and quality team jointly | Define and update the trigger criteria per product group; approve exceptions | AI may flag items that meet trigger criteria; it may not remove an item from the human-check queue |
| Customer communication and refund transparency | Customer-service teams and returns operations | Approve communication templates and escalation rules | AI may draft inspection summaries and triage low-risk inquiries; it may not close a dispute or issue a refund without human authorisation |

---

## 5. Success measures

| Success measure | Baseline & source | Target or target-setting rule | Date | Measure owner | Method | Source status |
|---|---|---|---|---|---|---|
| Share of returns with complete and consistent condition data | 76% (DERIVED: 100% − 24%; the 24% is case-instructed ASSUMPTION, not a measured figure) | 90% — ASSUMPTION; basis: AI-assisted data capture and process standardisation expected to close most of the 24% gap; range 85–95% plausible; must be validated against pilot data | 2027-12-31 | Returns operations team lead | Sample audits of return condition data completeness and consistency; quarterly review | Assumed |
| Agreement between independent assessors on condition and disposition (consistency score) | Unknown — no measured baseline in the case | 80 on a 0–100 inter-rater reliability index — ASSUMPTION; basis: a score of 80 represents strong agreement in standard inter-rater frameworks; actual threshold to be set by quality team manager from first audit before pilot close | 2027-09-30 | Quality team manager | Inter-rater reliability audits with AI-calibrated criteria; monthly quality reviews | Unknown — baseline must be measured at pilot start |
| Recovery value for eligible returns (resale revenue uplift) | No quantitative baseline in the case | 10% uplift on resale margin — ASSUMPTION; basis: AI condition grading and market-demand integration expected to move a portion of the 24% unclear cohort into valid resale routes; range 5–15% depending on category mix; must be validated against disposition data at pilot close | 2028-03-31 | Merchandising director | Before-and-after margin and revenue comparison by product group; quarterly sales analysis | Unknown — baseline to be measured at pilot start |
| Share of returns unnecessarily sent to disposal or repeated inspection | Unknown — no measured baseline in the case | Direction: reduce; numerical target to be set by returns operations team lead from first 90 days of pilot data, using disposal-route and re-inspection logs as the baseline | To be set at pilot close, estimated 2027-06-30 | Returns operations team lead | Disposal-route and re-inspection log analysis; monthly operational review | Unknown |
| Traceability: share of disposition decisions with a full linked record (condition data + disposition decision + refund outcome) | Unknown — no measured baseline in the case | Direction: increase toward 100%; numerical target to be set by quality and governance lead once audit tooling is in place | To be set at D3 delivery, estimated 2027-09-30 | Quality & Governance Lead | Audit of disposition records for completeness; quarterly traceability report | Unknown |
| Avoidable customer disputes about inspection outcomes | Unknown — no measured baseline in the case | Direction: reduce; numerical target to be set by customer-service team lead from first 90 days of pilot data, using dispute-escalation logs as the baseline | To be set at pilot close, estimated 2027-06-30 | Customer-service team lead | Dispute-escalation log analysis and customer-satisfaction survey post-return; monthly CSAT reports | Unknown |
| Safety-related incidents from returned products | Unknown — no baseline provided in the case | Direction: reduce; a 50% reduction from pre-implementation period is a working hypothesis (HYPOTHESIS — Team 15 input); actual target to be set by product safety team lead once a baseline incident count is established | 2028-06-30 | Product safety team lead | Incident tracking and safety audits; biannual safety report | Unknown |

**KPI exclusions.** Two success dimensions cannot yet carry a numeric target:

- *Return rate reduction*: no baseline return rate by category is stated in the case; this is tracked by Product Owner once pilot data is available.
- *Refund dispute resolution time*: no baseline volumes or resolution times are stated; Customer-service team lead to set target from pilot data.

---

## 6. Pain points and root causes

### Pain points mapped to business needs

| ID | Pain point | Linked business need | Evidence source | Severity |
|---|---|---|---|---|
| PP-1 | Incomplete or inconsistent condition information causes items to be misclassified and rerouted, absorbing staff time and destroying recoverable value | BN-1, BN-14 | Case: "24% of returned items arrive with incomplete or inconsistent condition information"; ASSUMPTION — frequency per month not measured | High |
| PP-2 | Ambiguous or undefined inspection criteria produce inconsistent grading across returns-centre and store assessors | BN-2 | Case: "Return reasons and condition notes are inconsistent across channels … Similar items are sent down different recovery paths"; ASSUMPTION — severity basis from interview | Medium |
| PP-3 | Product-specific hygiene and safety rules are easy to miss, creating risk of an unsafe item returning to sale in personal care or small electronics | BN-3 | Case: "Product-specific hygiene and safety rules are easy to miss … An unsafe item could mistakenly return to sale"; ASSUMPTION — incident frequency not measured | High |
| PP-4 | Disposition decisions are not connected to market-demand signals, leading to items entering clearance rather than being resold at or near full price | BN-4 | Case: "Recovery value and handling cost are assessed separately … Teams optimise speed rather than total economic and environmental outcome"; ASSUMPTION — margin impact not quantified in the case | Medium |
| PP-5 | Customers cannot see assessment outcomes or refund status, increasing disputes when inspection results differ from their expectations | BN-5 | Case: "Customers have limited visibility into return assessment and refunds … Disputes arise when inspection outcomes differ from expectations"; ASSUMPTION — dispute rate not measured | High |

### Root-cause hypotheses

| ID | Root-cause hypothesis | Linked pain points | Evidence status | Test |
|---|---|---|---|---|
| RC-1 | Absence of shared condition-capture standards across 80 stores and the e-commerce channel means each assessor records information in a different format, making downstream classification unreliable | PP-1 | ASSUMPTION — derived from case statement; not measured | Measure the redirect and misclassification rate before and after implementing standardised condition-data capture and AI-assisted extraction; validate reduction in the 24% cohort |
| RC-2 | Inspection criteria are not defined at the product-group level, so quality-team members fill the gap with individual judgement, producing variable grading outcomes | PP-2

## Workforce RACI and coverage (computed by code)

Coverage cap: enough.

KPI improvement: demonstrated.

Interviews: 5 (every named catalogue and case stakeholder; no interview cap). Catalogue seats stay on the RACI. AI personas join the status update as execution support.

Decision-unit table: 100 synthetic rows. A measured KPI baseline has to be a figure the case stated. This table is not that baseline.

Independent review: H04 is the accountable reviewer and is not the producer.

| Role | Teams | Selection |
|---|---|---|
| H01 Product Owner | solution_engineering, sdlc | core |
| H02 Engineering Manager | sdlc | core |
| H03 Solution Architect | solution_engineering, sdlc | core |
| H04 Quality & Governance Lead | sdlc | core |
| H13 End User Representative | business | conditional |
| A02 Business Analyst | solution_engineering, sdlc | activated |
| A04 Innovation Consultant | solution_engineering | activated |
| A05 Solution Architect | solution_engineering, sdlc | activated |
| A03 Domain Research Analyst | solution_engineering | activated |
| A08 UX/UI Designer | solution_engineering, sdlc | activated |
| A13 Quality Engineer | solution_engineering, sdlc | activated |
| A20 Business Value Analyst | solution_engineering, sdlc | activated |
| A23 Business Simulation Engineer | solution_engineering | activated |
| A01 Engineering Supervisor | sdlc | activated |
| A17 DevOps Engineer | sdlc | activated |
| A18 LLMOps & Reliability Engineer | sdlc | activated |
| A19 Technical Writer | sdlc | activated |
| A06 Technical Architect | solution_engineering, sdlc | activated |
| A07 AI Architect | solution_engineering, sdlc | activated |
| A21 Operations Research & Optimization Engineer | solution_engineering | activated |
| A14 AI Evaluation Engineer | sdlc | activated |
| A15 Security Engineer | sdlc | activated |
| A16 Responsible AI & Governance Analyst | sdlc | activated |
| A22 Data Scientist | solution_engineering | activated |
| SH-1 Returns operations team | business | case |
| SH-2 Quality team | business | case |
| SH-3 Product safety team | business | case |
| SH-4 Merchandising team | business | case |
| SH-5 Customer-service teams | business | case |
| SH-6 Team 15 | business | case |
| SH-7 Sceptical customer executive | business | case |
| SH-8 Industry/domain expert | business | case |
| SH-9 Risk & compliance officer | business | case |
| SH-10 Accountable implementation leader | business | case |
| SH-11 Steering committee members | business | case |
| SH-12 CXO | business | case |

| Person | Paired agents |
|---|---|
| H01 Product Owner | A02 Business Analyst, A04 Innovation Consultant, A05 Solution Architect, A20 Business Value Analyst, A23 Business Simulation Engineer |
| H02 Engineering Manager | A01 Engineering Supervisor, A17 DevOps Engineer, A18 LLMOps & Reliability Engineer, A19 Technical Writer |
| H03 Solution Architect | A05 Solution Architect, A06 Technical Architect, A07 AI Architect, A21 Operations Research & Optimization Engineer |
| H04 Quality & Governance Lead | A13 Quality Engineer, A14 AI Evaluation Engineer, A15 Security Engineer, A16 Responsible AI & Governance Analyst |
| H13 End User Representative | A08 UX/UI Designer, A13 Quality Engineer |
| SH-1 Returns operations team | A02 Business Analyst, A03 Domain Research Analyst, A22 Data Scientist Evidence support: substantiates case-cited numbers with case-stated data. |
| SH-2 Quality team | A02 Business Analyst, A03 Domain Research Analyst, A22 Data Scientist Evidence support: substantiates case-cited numbers with case-stated data. |
| SH-3 Product safety team | A02 Business Analyst, A03 Domain Research Analyst, A22 Data Scientist Evidence support: substantiates case-cited numbers with case-stated data. |
| SH-4 Merchandising team | A02 Business Analyst, A03 Domain Research Analyst, A22 Data Scientist Evidence support: substantiates case-cited numbers with case-stated data. |
| SH-5 Customer-service teams | A02 Business Analyst, A03 Domain Research Analyst, A22 Data Scientist Evidence support: substantiates case-cited numbers with case-stated data. |
| SH-6 Team 15 | A02 Business Analyst, A03 Domain Research Analyst, A22 Data Scientist Evidence support: substantiates case-cited numbers with case-stated data. |
| SH-7 Sceptical customer executive | A02 Business Analyst, A03 Domain Research Analyst, A22 Data Scientist Evidence support: substantiates case-cited numbers with case-stated data. |
| SH-8 Industry/domain expert | A02 Business Analyst, A03 Domain Research Analyst, A22 Data Scientist Evidence support: substantiates case-cited numbers with case-stated data. |
| SH-9 Risk & compliance officer | A02 Business Analyst, A03 Domain Research Analyst, A22 Data Scientist Evidence support: substantiates case-cited numbers with case-stated data. |
| SH-10 Accountable implementation leader | A02 Business Analyst, A03 Domain Research Analyst, A22 Data Scientist Evidence support: substantiates case-cited numbers with case-stated data. |
| SH-11 Steering committee members | A02 Business Analyst, A03 Domain Research Analyst, A22 Data Scientist Evidence support: substantiates case-cited numbers with case-stated data. |
| SH-12 CXO | A02 Business Analyst, A03 Domain Research Analyst, A22 Data Scientist Evidence support: substantiates case-cited numbers with case-stated data. |

| Activity | Accountable | Responsible | Consulted |
|---|---|---|---|
| Initiation: Problem selection | H01 | A02 Business Analyst, A04 Innovation Consultant, A05 Solution Architect | — |
| Solution Engineering: Business discovery | H01 | A02 Business Analyst, A03 Domain Research Analyst | — |
| Solution Engineering: Innovation and ideation | H01 | A04 Innovation Consultant, A07 AI Architect | — |
| Solution Engineering: Architecture decision | H03 | A05 Solution Architect, A06 Technical Architect, A07 AI Architect | — |
| Solution Engineering: Future-state design | H03 | A02 Business Analyst, A05 Solution Architect, A08 UX/UI Designer | — |
| Solution Engineering: POC strategy | H03 | A05 Solution Architect, A13 Quality Engineer, A20 Business Value Analyst | — |
| SDLC: Engineering planning | H02 | A01 Engineering Supervisor | H13 End User Representative |
| SDLC: Requirements engineering | H01 | A02 Business Analyst | — |
| SDLC: Detailed design | H03 | A06 Technical Architect, A07 AI Architect, A10 | — |
| SDLC: UX and UI engineering | H01 | A08 UX/UI Designer | — |
| SDLC: Development | H02 | A09, A11, A12 | H13 End User Representative |
| SDLC: Continuous integration | H02 | A17 DevOps Engineer, A09 | H13 End User Representative |
| SDLC: Quality engineering | H04 | A13 Quality Engineer, A14 AI Evaluation Engineer | — |
| SDLC: Security and governance | H04 | A15 Security Engineer, A16 Responsible AI & Governance Analyst | — |
| SDLC: Deployment and operations | H02 | A17 DevOps Engineer, A18 LLMOps & Reliability Engineer | H13 End User Representative |
| Validation and closure: Business validation | H01 | A13 Quality Engineer, A20 Business Value Analyst | — |
| Validation and closure: Delivery and risk planning | H02 | A01 Engineering Supervisor, A05 Solution Architect, A16 Responsible AI & Governance Analyst | H13 End User Representative |
| Validation and closure: Engineering closure | H02 | A19 Technical Writer, A01 Engineering Supervisor | H13 End User Representative |
| Case role: Returns operations team | H01 | A02 Business Analyst | SH-1 Returns operations team |
| Case role: Quality team | H01 | A02 Business Analyst | SH-2 Quality team |
| Case role: Product safety team | H01 | A02 Business Analyst | SH-3 Product safety team |
| Case role: Merchandising team | H01 | A02 Business Analyst | SH-4 Merchandising team |
| Case role: Customer-service teams | H01 | A02 Business Analyst | SH-5 Customer-service teams |
| Case role: Team 15 | H01 | A02 Business Analyst | SH-6 Team 15 |
| Case role: Sceptical customer executive | H01 | A02 Business Analyst | SH-7 Sceptical customer executive |
| Case role: Industry/domain expert | H01 | A02 Business Analyst | SH-8 Industry/domain expert |
| Case role: Risk & compliance officer | H01 | A02 Business Analyst | SH-9 Risk & compliance officer |
| Case role: Accountable implementation leader | H01 | A02 Business Analyst | SH-10 Accountable implementation leader |
| Case role: Steering committee members | H01 | A02 Business Analyst | SH-11 Steering committee members |
| Case role: CXO | H01 | A02 Business Analyst | SH-12 CXO |

| Discovery question | Status | Evidence |
|---|---|---|
| Who owns outcomes? | case | leader |
| Who owns each process? | case | process |
| Who performs actions? | case | staff |
| Who approves or overrides? | case | approv |
| What specialist knowledge is needed? | case | sme |
| Who authorizes data use? | interview | data |
| Who owns adverse outcomes? | case | risk |
| Which qualified authority is required? | interview | regulat |
| Who handles escalations? | interview | exception |
| Who accepts outcomes? | case | success |
| Who interacts with solution? | case | customer |
| What skills are needed? | interview | system |
