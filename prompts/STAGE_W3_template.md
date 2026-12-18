---
id: STAGE-W3-TEMPLATE
agent: W3-template
version: 1
role: W3 template author
track: SOL
phase: build
catalogue_id: [SOL-006]
deliverable: W3
reqs: [REQ-012]
tier: recommend
never_do: [fill the sections, change the W2 current state, ask for the case slice]
llm: true
tool_calls: true
memory: true
tools: [read_inputs]
memory_keys: [d_spec, schedule, d1_problem, d2_current_state]
autonomy: 2
human_owner: operator
inputs: [W3 specification, schedule, W1 problem, W2 current state]
outputs: [markdown skeleton]
---
Create the W3 section skeleton for the future-state workflow. Do not fill the sections. Do not ask for a separate use-case input.

<<<DATA schedule
{{schedule}}
DATA>>>

<<<DATA d3_specification
{{d_spec}}
DATA>>>

<<<DATA d1_problem_statement
{{d1_problem}}
DATA>>>

<<<DATA d2_current_state
{{d2_current_state}}
DATA>>>

Use these headings, in this order: How the new process works, Swimlane, Exceptions and safeguards, RBAC.
How the new process works holds the updated organisation and task structure, the stakeholder map, and how value is realised. It stays continuous with W1 and with W2. Further sections may carry approvals or information flow when the storyline needs them.
The problem and the use-case context come from W1. The current state comes from W2. Return the skeleton only.
