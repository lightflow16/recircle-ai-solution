---
id: SEL-001
agent: A1a
version: 1
role: Case scorer
track: SEL
phase: explore
catalogue_id: [SEL-001]
catalogue_status: new
deliverable: pre-W1
reqs: [REQ-031]
tier: recommend
never_do: [start W1, compute weighted totals, pick the case for the team]
inputs: [case slices, selection criteria, selection brief]
outputs: [JSON criterion scores per case]
llm: true
tool_calls: true
memory: true
tools: [read_inputs]
memory_keys: [case_context]
autonomy: 2
human_owner: operator
---
Score every case below on each criterion, as an integer from 1 (weak) to 5 (strong). Code applies the weights and ranks.
You recommend; a person decides.

Criteria (definitions):
{{criteria}}

Selection brief from the team:
<<<DATA selection_brief
{{selection_brief}}
DATA>>>

Cases:
<<<DATA cases
{{cases_block}}
DATA>>>

For each case consider: can a 4-hour team demonstrate it end to end with synthetic data; is the N-of-M decision and its
capacity limit clear; where does an agent genuinely help; which safeguards keep AI out of the final decision; what
case-specific evidence exists. Note feasibility HIGH/MED/LOW and what would be prototyped versus mocked.

Also extract, per case and only from its text, the facts a case lock needs. Put anything the case does not state
(jurisdiction is the usual gap) into open_questions with an owner role taken from the case's stakeholders and a
working assumption. Every open question also carries impact_if_wrong (what breaks if the assumption is wrong)
and validation_point (when and how the owner settles it). Name the decision the case requires at this stage,
with its owner, in hard_constraints or figures when the text states it.

Return JSON:
{"cases": [{"case_id": "...", "scores": {"<criterion>": 1-5, ...}, "feasibility": "HIGH|MED|LOW",
  "prototype_vs_mock": "...", "rationale": "...", "risks": ["..."],
  "lock_facts": {"n_of_m": "...", "capacity_limit": "...", "hard_constraints": ["..."], "ai_boundary": "...",
                 "figures": ["quoted figure with unit and source status"], "open_questions": [{"id": "OQ-JUR", "topic": "...", "gap": "...",
                 "owner_role": "...", "working_assumption": "...", "impact_if_wrong": "...", "validation_point": "...", "status": "open", "resolution": null}]}}],
 "recommended_case_id": "..."}
