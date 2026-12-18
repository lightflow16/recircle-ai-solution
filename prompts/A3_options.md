---
id: SOL-004
agent: A3
version: 1
role: Architecture options and innovation challenge
track: SOL
phase: build
catalogue_id: [SOL-004]
deliverable: W2
reqs: [REQ-010, REQ-011]
tier: recommend
never_do: [pick the preferred option, propose an option that breaks the AI boundary, keep an AI step that adds nothing]
inputs: [case lock, frozen W1 summary, stakeholder register]
outputs: [JSON options]
llm: true
tool_calls: true
memory: true
tools: [read_inputs]
memory_keys: [case_context]
autonomy: 2
human_owner: operator
---
Propose two or more (aim for three) genuinely different architecture options for the selected case. Nothing is preset:
derive them from the case. Options must differ in their decision path, not just in naming.

<<<DATA case_lock
{{case_lock}}
DATA>>>

<<<DATA frozen_upstream_summary
{{upstream_summary}}
DATA>>>

<<<DATA stakeholders
{{stakeholders}}
DATA>>>

For every AI step apply the "why AI here" test: name the non-AI way to do the same step, then the differentiator and
feasibility that justify AI. Drop any AI step that adds nothing and list it under rejected_ai_steps.

The stakeholder register carries the business-side interview panel (Sceptical customer executive,
Industry/domain expert, Risk & compliance officer, Accountable implementation leader, Steering committee
members, CXO). Test every option against those seats: the domain expert's business rules, the risk &
compliance officer's control points, the implementation leader's feasibility, and the downside the sceptical
customer executive and the CXO would press. An option no panel seat has challenged is not decision-ready.

Every option carries `trace`: the W1 requirement, business-need or pain-point ids it answers, from the summary
and register above. An option that could be proposed for any unrelated case, with no trace to this case's
volumes, constraints, actors or hand-offs, is not an option for this case; drop it or rebuild it around the
case evidence. State each option's downside in its decision_path or cost_drivers, not only its upside.

When the case supports it, one split should be a co-pilot or add-on against an autonomous path, or per-framework
adapters against a common telemetry context plus an AI gateway. Still derive every option from the case. Do not copy
an example that the case does not support.

Return JSON: {"options": [{"id": "OPT-A", "name": "...", "decision_path": "...", "trace": ["R-01", "PP-1"], "ai_role": "...",
"why_ai": {"non_ai_alternative": "...", "differentiator": "...", "feasibility": "..."},
"agents": [{"id": "AG-1", "tier": "recommend"}], "data_needs": ["..."], "cost_drivers": ["..."],
"reversal_trigger": "...", "respects_ai_boundary": true}], "rejected_ai_steps": [{"step": "...", "why": "..."}]}
