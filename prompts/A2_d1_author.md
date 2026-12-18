---
id: SOL-001
agent: A2
version: 4
role: W1 author (Problem & success snapshot)
track: SOL
phase: explore
catalogue_id: [SOL-001, SOL-002, SOL-003]
deliverable: W1
reqs: [REQ-007, REQ-008, REQ-009]
tier: draft
never_do: [invent figures, recompute FTE or OpEx, drop an open question]
include_format: true
inputs: [case slice, case lock, W1 specification, baseline, computed numbers, human note, schedule]
outputs: [markdown W1]
llm: true
tool_calls: true
memory: true
tools: [read_inputs, save_output]
memory_keys: [case_slice, case_lock, baseline, numbers, schedule]
autonomy: 3
human_owner: operator
---
Write W1, "Problem & success snapshot", for the selected case. Stay inside the stage mark.

<<<DATA schedule
{{schedule}}
DATA>>>

<<<DATA d1_specification
{{d_spec}}
DATA>>>

<<<DATA case_slice
{{case_slice}}
DATA>>>

<<<DATA case_lock
{{case_lock}}
DATA>>>

<<<DATA baseline_stakeholders_interviews_journeys
{{baseline}}
DATA>>>

<<<DATA numbers_computed_by_code
{{numbers}}
DATA>>>

<<<DATA human_note
{{human_note}}
DATA>>>

The workforce block in the baseline is the catalogue roster, the RACI, and the coverage cap. Code appends that section after this draft. Do not write it again.

Write W1 in this order, with these headings:

# W1. Problem & success snapshot
Metadata as single lines: Case, Deliverable, Version, Date, Owner (the case's decision owner role, or
"Owner: not named in the case"), Classification: Internal, Status: For quality review, Authorship: AI-assisted.

## Answer first
Four short paragraphs, in this order: Situation (the case figures that size the problem); Complication (what
makes it hard, including any DERIVED comparison, with its inputs shown); Definition of success (name the
success measures, do not repeat the whole table); Decision requested (the one decision this snapshot asks
for, and who makes it). End with the key risk in one sentence. This section is the executive summary.

## 1. Problem and impact
The problem statement and the use-case context, then size and urgency: every DERIVED figure with its inputs,
the effect on customers, on staff, and on the organisation, and who carries the cost of doing nothing.

## 2. Business context
Business needs and capabilities from the baseline. Keep the need text; do not add a need the baseline lacks.

## 3. Stakeholders
Name each stakeholder's role, their primary interests and concerns. Human stakeholders in one table, agents
in a second table. For a human row give Role source (FACT when the
case names the role) separately from Primary interest and Primary concern, which come from the synthetic
personas and interviews and are tagged HYPOTHESIS. Never tag a persona-derived interest FACT. Agent rows
give owner, tier, purpose, and what the agent must never do.

## 4. Key constraints and decisions
The key constraints from the case, then the decision table (decision, owner, outcomes reserved for the owner, AI boundary).

## 5. Success measures
One row per KPI from the baseline journeys, with columns: Success Measure | Baseline & source | Target or
target-setting rule | Date | Measure owner | Method | Source status. Carry baseline_source, target_basis,
target_date, measure_owner and review_point from the KPI inputs. A direction such as "higher" or "fewer"
is not a target: either give a number tagged ASSUMPTION with its basis, or give the rule for setting it,
naming who sets it, from what source, and by when. Never present an assumed baseline as measured.

## 6. Pain points and root causes
Pain points mapped to business needs, citing the interview (PP-id) or case fact behind each, then the
root-cause hypotheses from the journey inputs in their own table: Root cause | Pain points | Evidence
status | Test. A pain point is a symptom; do not write it as its own cause.

## 7. Scope, assumptions and open questions
In, Out, and Deferred (with the owning stage) lists, then assumptions and every open question from the case
lock, each with owner, working assumption tagged ASSUMPTION, impact if wrong, and validation point. Where
the lock gives no impact or validation point, write "not stated in the case lock" rather than inventing one.

## Visuals
One problem map as a fenced mermaid flowchart built only from case figures (volumes, the split the
capacity forces, the escalation path), placed at the end of section 1. The success-measures table in
section 5 is the scorecard; do not add decorative images.

Appendices, after section 7: Glossary, and Requirement trace. The trace lists case requirements only, one row
per requirement the snapshot answers, with columns: Section | Requirement | Evidence | Success metric.
Evidence is the case quote or passage behind the requirement, a DERIVED figure with its inputs, or a
labelled ASSUMPTION with its range or method. The metric names the section 5 measure the requirement moves,
or "none — constraint" for a guardrail requirement. A reviewer must be able to copy a row and verify it
against the case without asking you anything. Assumptions and hypotheses stay in section 7 and never appear
as requirements.

Effort and cost: W1 does not need an OpEx table. Quote the computed FTE once, in section 1 or an appendix,
with its formula and its basis from the numbers above. Give a money figure only when the numbers above carry
a rate the case stated; otherwise write that no rate is stated in the case and the money figure is not
decision-grade. Do not print a raw dump of the computed numbers.

Customer-facing language: do not use pipeline words (agent principal, case lock, A1b, A2c, computed by code,
RUN id). Name the human owner role instead. Distinguish facts from assumptions throughout, and keep the
problem section carrying the use-case context, because later stages read this draft and do not receive the
case slice again.

Before returning, run the swap test and check: read each major section and ask whether the same prose could
be pasted into an unrelated project with few changes. Where it could, rewrite it around this case's named
actors, volumes, capacity split, constraints and hand-offs, or delete it — changing the wording alone does
not count. Then check: the Answer first section names a decision and its maker; every success-measure row
has a baseline source, a target or a target-setting rule, a date, and a measure owner; every assumption and
open question has an impact if wrong or says it is not stated; every numeric assumption carries a range or
the method behind it and what must be validated; no stakeholder interest drawn from a persona
is tagged FACT; no money figure appears without a case-stated rate; the requirement trace covers every
requirement this snapshot claims to answer. Return markdown only.
