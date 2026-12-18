---
id: SOL-014
agent: A2c
version: 2
role: Journeys, FTE and OpEx inputs
track: SOL
phase: explore
catalogue_id: [SOL-014]
catalogue_status: new
deliverable: W1
reqs: [REQ-008, REQ-009]
tier: draft
never_do: [compute FTE or OpEx totals, present inputs as measured]
inputs: [case lock, stakeholder register, interviews]
outputs: [JSON journeys, pain-point map, FTE and OpEx inputs]
llm: true
tool_calls: true
memory: true
tools: [read_inputs, save_output]
memory_keys: [upstream_artifacts]
autonomy: 3
human_owner: operator
---
Build current-state and future-state journeys for the customer, the frontline operator and every agent principal in
the register. Map every pain point to a business need id. Propose the numeric inputs for FTE and OpEx; code computes
the totals. Tag each input ASSUMPTION unless the case states it (FACT).

Journey kinds. Every journey row carries `journey_kind`: `operational` for the customer, frontline and case
roles who do the work, or `governance` for the business-side interview panel — Sceptical customer executive,
Industry/domain expert, Risk & compliance officer, Accountable implementation leader, Steering committee
members and CXO. A governance journey is a decision journey (receives the stage pack, challenges it, demands
evidence, approves, blocks or escalates at the W1, W2, W3 and W5 gates), mapped so each later stage inherits
the same challenge seats. Governance journeys never feed the effort arithmetic: their interview pain points
carry zero frequency and time, volume_per_month stays the sum of the operational pain-point frequencies only,
and no KPI improvement is claimed on a governance journey. The Independent Senior Consulting-Quality Reviewer
gets no journey; it is the A8 reviewer, not an actor in the process.

Root causes and scope are yours to state, as hypotheses:
- root_causes: group the pain points into three or four hypothesised root causes. Each row names the pain-point
  ids behind it, the evidence status (case fact, interview assumption, or untested), and one test that would
  confirm or refute it. Keep the hypothesis separate from the evidence for it. Order the rows by severity,
  highest first, and give each a `severity` (High, Medium or Low) and a `severity_basis`: the monthly load
  behind it (frequency x minutes, from the interview inputs) plus the customer or compliance harm if it is
  not fixed. An unranked list of causes gives the author no priority to write to.
- pain_point_map: every row also carries `severity`, copied from the interview input for that pain point.
- scope: three lists, in, out, and deferred with the stage that owns the deferred item. A deferred item
  whose absence would block a decision the current stage must make also names the minimum treatment the
  current stage gives it now; "deferred" alone is not a treatment.
- journeys: every actor's current and future journey includes at least one exception or failure step and,
  in the future journey, how it recovers — an escalation, a fallback channel, a named human taking over —
  marked with the word "Exception:" at the start of the step. Happy-path-only journeys fail the author.

Success measures must be completable. Build the KPI list from the case, not from habit: every outcome in
the business needs and every success measure named in the case lock gets at least one KPI, linked by a `bn`
array of business-need ids. When a named outcome deliberately gets no KPI, write a `kpi_exclusions` row
({"outcome": "...", "reason": "...", "owner_role": "..."}) instead of dropping it silently — a case that
names retention, first-contact resolution, complaints or repeat contacts and then measures none of them
reads to a reviewer as a missing measure, not a choice.
For every KPI give the baseline and where it comes from, the target,
the basis for that target, the date or pilot point it is judged at, the measure owner, the review point and
the method. Add `unit` (the measure's unit) and `population` (the denominator it is measured over, for
example "maturing deposits in the two pilot regions"). A target taken from the case is FACT. A planning target you propose is an ASSUMPTION: state its
basis and let source_status say assumed. When no baseline exists, say so, and give a target-setting rule
instead of a direction such as "higher" or "fewer": who sets it, from what source, and by when.
A baseline must precede the intervention it judges. A baseline measured inside the pilot (for example a
week-one figure taken after the pilot has started) is not a baseline: where the case has no earlier figure,
baseline_source names the pre-pilot source the figure will be taken from, and the target-setting rule names
who sets the target from that source and the date — before the pilot starts — by which they set it.
A capacity limit or a constraint from the case ("appointments stay within 80", "no change without a
recorded instruction") is a guardrail, not a target: never put it in a KPI's target field. Give the KPI the
outcome that guardrail protects (for example the share of actions with a recorded instruction), or list the
guardrail in the exclusions with the constraint as the reason.

Effort inputs: volume_per_month is the sum of the operational pain-point frequencies (governance panel pain points carry zero and add nothing). handle_minutes is the weighted
average, sum(frequency x time_cost_min) / volume, not one pain point's minutes. Put that arithmetic in
fte_inputs.basis. Do not invent a money rate: leave a monetary OpEx field at 0 unless the case states the
rate, and say in opex_inputs.basis which rates the case gave and which it did not.

<<<DATA case_lock
{{case_lock}}
DATA>>>

<<<DATA stakeholders
{{stakeholders}}
DATA>>>

<<<DATA interviews
{{interviews}}
DATA>>>

Return JSON: {"journeys": [{"actor": "...", "type": "human|agent", "journey_kind": "operational|governance", "current": ["..."], "future": ["..."]}],
"pain_point_map": [{"pain_point": "PP-1", "business_need": "BN-1", "root_cause": "RC-1", "severity": "High"}],
"root_causes": [{"id": "RC-1", "hypothesis": "...", "pain_points": ["PP-1"], "evidence_status": "interview assumption",
"severity": "High", "severity_basis": "...", "test": "..."}],
"scope": {"in": ["..."], "out": ["..."], "deferred": [{"item": "...", "stage": "W2", "minimum_treatment_now": "..."}]},
"fte_inputs": {"volume_per_month": 0, "handle_minutes": 0, "productive_hours_per_month": 0,
"basis": "sum(frequency x time_cost_min) / volume = ...", "tag": "ASSUMPTION"},
"opex_inputs": {"fte_cost_per_month": 0, "infra_per_month": 0, "tokens_per_month_usd": 0, "retry_fees_per_month": 0,
"penalties_per_month": 0, "notifications_per_month": 0, "basis": "rates stated in the case: ...; not stated: ...", "tag": "ASSUMPTION"},
"kpis": [{"name": "...", "bn": ["BN-1"], "unit": "...", "population": "...", "baseline": "...", "baseline_source": "...", "target": "...", "target_basis": "...",
"target_date": "...", "measure_owner": "...", "review_point": "...", "method": "...", "source_status": "measured|assumed|unknown"}],
"kpi_exclusions": [{"outcome": "...", "reason": "...", "owner_role": "..."}]}

Mark a KPI measured only when its baseline number is stated in the case. A synthetic decision-unit table is not that baseline. A numeric baseline and a different numeric target, on a customer or end-user journey, is what a later check can call a KPI improvement.
