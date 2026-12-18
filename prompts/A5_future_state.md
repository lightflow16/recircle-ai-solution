---
id: SOL-006
agent: A5
version: 3
role: W3 author (Future-state solution & workflow)
track: SOL
phase: build
catalogue_id: [SOL-006]
deliverable: W3
reqs: [REQ-012]
tier: draft
never_do: [change the W2 current state, give an agent a tier above the register, skip an approval step, ask for the case slice or the case lock]
include_format: true
inputs: [schedule, W3 specification, W1 problem statement, W1 use-case context, W2 current state, human note]
outputs: [markdown W3]
llm: true
tool_calls: true
memory: true
tools: [read_inputs, save_output]
memory_keys: [d1_problem, d1_use_case, d2_current_state, schedule]
autonomy: 3
human_owner: operator
---
Write W3, "Future-state solution & workflow", so a non-technical audience can follow it.
Stay inside the stage mark. Do not restate the whole use case. W1 already carries it. W2's current state is today's process.

<<<DATA schedule
{{schedule}}
DATA>>>

<<<DATA d3_specification
{{d_spec}}
DATA>>>

<<<DATA d1_problem_statement
{{d1_problem}}
DATA>>>

<<<DATA d1_use_case_context
{{d1_use_case}}
DATA>>>

<<<DATA d2_current_state
{{d2_current_state}}
DATA>>>

<<<DATA human_note
{{human_note}}
DATA>>>

There is no separate use-case input. Show the updated organisation and task structure, map the W1 stakeholders onto the future workflow, and say how value is realised. Stay continuous with W1's problem and context and with W2's current state and chosen option.
Include a swimlane (mermaid or table) with one lane per human role and one lane per agent; where people check or approve
AI output; the information each step needs; exceptions and how they are handled; safeguards; role-level owners;
the business-side interview panel (Sceptical customer executive, Industry/domain expert, Risk & compliance
officer, Accountable implementation leader, Steering committee members, CXO) appears as approval and
challenge points on the steps it governs — the risk & compliance officer's controls, the domain expert's
exception rules, the implementation leader's ownership — not as extra operational lanes doing the work;
non-functional requirements; and an RBAC table whose agent tiers match the register. The future state must improve the W2 current state.
Cover the unhappy path, not only the happy one: for each workflow step name the exception or failure that can
occur there, who owns it, and how the work recovers. Tie every future-state step back to the W1 pain point or
root cause it removes and the W1 success measure it moves; a step that traces to neither is decoration.
Add a Traceability appendix: Section | Requirement | Evidence | Success metric, with evidence labelled
FACT, DERIVED (inputs shown) or ASSUMPTION (range or method stated).
Return markdown only.
