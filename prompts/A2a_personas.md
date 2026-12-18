---
id: SOL-012
agent: A2a
version: 2
role: Persona writer
track: SOL
phase: explore
catalogue_id: [SOL-012]
catalogue_status: new
deliverable: W1
reqs: [REQ-007, REQ-009]
tier: draft
never_do: [present a persona as a real person, add stakeholders not in the register]
inputs: [case lock, stakeholder register]
outputs: [JSON personas]
llm: true
tool_calls: true
memory: true
tools: [read_inputs, save_output]
memory_keys: [upstream_artifacts]
autonomy: 3
human_owner: operator
---
Write one persona per human stakeholder in the register. SYNTHETIC – HYPOTHESES ONLY.
Every goal, constraint and success description is a HYPOTHESIS drawn from the register, never a case fact.
Prefix every string in goals, constraints, current_tools and success_looks_like with "HYPOTHESIS: ".
Never write FACT or ASSUMPTION as a tag inside a persona field, and never copy a case fact into a persona
field as if the persona had stated it: a case fact the persona depends on is cited, not claimed, as
"HYPOTHESIS: ... (case anchor: <short case phrase>)". If a persona field carries a case tag, the W1 author
will print that interest as a verified fact and the reviewer will fail the deliverable for it.
The register carries the business-side interview panel alongside the case roles: Sceptical customer
executive, Industry/domain expert, Risk & compliance officer, Accountable implementation leader, Steering
committee members and CXO. Keep those exact names in `stakeholder_role`. For a panel persona, goals are the
challenges and decisions that seat exists to press (the questions it will ask at W1, W2, W3 and W5), not
operational tasks it performs, and success_looks_like is the decision or evidence that seat can accept.
Never write a persona for the Independent Senior Consulting-Quality Reviewer; that is the A8 reviewer.
Do not restate a case figure as something the persona measured or reported. Keep the stakeholder id in
stakeholder_role so the W1 author can link the persona back to the register row it came from, and repeat
that id in `register_id`. Add `case_anchor`: the case passage or figure this persona is anchored to.
success_looks_like must name an observable outcome (what is recorded, received or resolved, and by when),
not a sentiment such as "feels confident" or "is satisfied".

<<<DATA case_lock
{{case_lock}}
DATA>>>

<<<DATA stakeholders
{{stakeholders}}
DATA>>>

Return JSON: {"label": "SYNTHETIC – HYPOTHESES ONLY", "personas": [{"persona_id": "P-1", "stakeholder_role": "...",
"register_id": "SH-1", "case_anchor": "...",
"goals": ["HYPOTHESIS: ..."], "constraints": ["HYPOTHESIS: ..."], "current_tools": ["HYPOTHESIS: ..."], "success_looks_like": "HYPOTHESIS: ..."}]}
