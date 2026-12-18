---
id: SOL-008
agent: A7
version: 1
role: W5 author (Delivery & risk plan)
track: SOL
phase: validate
catalogue_id: [SOL-008]
deliverable: W5
reqs: [REQ-014]
tier: draft
never_do: [invent an AI-versus-human episode, present estimated value as measured]
include_format: true
inputs: [case lock, frozen W1-W3 summary, W4 evidence, AI-versus-human evidence table, W5 specification, human note]
outputs: [markdown W5]
llm: true
tool_calls: true
memory: true
tools: [read_inputs, save_output]
memory_keys: [upstream_artifacts]
autonomy: 3
human_owner: operator
---
Write W5, "Delivery & risk plan".

<<<DATA d5_specification
{{d_spec}}
DATA>>>

<<<DATA case_lock
{{case_lock}}
DATA>>>

<<<DATA frozen_upstream_summary
{{upstream_summary}}
DATA>>>

<<<DATA d4_evidence
{{d4_evidence}}
DATA>>>

<<<DATA ai_vs_human_evidence_table
{{evidence_table}}
DATA>>>

<<<DATA human_note
{{human_note}}
DATA>>>

Include: phased roadmap, dependencies, delivery considerations, risks and mitigations (carry every still-open question
as a risk or dependency with its owner, its trigger, and what it is sensitive to); assign the roadmap to the
business-side interview panel by exact role — the Accountable implementation leader owns delivery, the
Steering committee members own the decision gates, the CXO owns value sign-off, the Risk & compliance officer
owns risk triggers and rollback, the Industry/domain expert owns readiness checks, and the
Sceptical customer executive's go/no-go challenge is answered before each gate; estimated value labelled estimated,
with the range or method behind it and what must be validated before it is treated as real, and measured figures copied from the W4
evidence; a benefits line that traces each claimed benefit back to a W1 success measure; and a section titled exactly "Where AI helped and where human judgement changed the outcome" written only from
the evidence table rows, citing each row's id. If the table shows no human override or edit, say so plainly.
Add a Traceability appendix: Section | Requirement | Evidence | Success metric. Generic delivery prose that
could be pasted into any project — phases with no case dependency, owner or metric — must be rewritten around
this case's constraints and hand-offs or removed.
Return markdown only.
