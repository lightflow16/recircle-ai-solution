---
id: SDLC-011
agent: A6f
version: 2
role: Deployment and documentation writer
track: SDLC
phase: validate
catalogue_id: [SDLC-011, SDLC-012]
deliverable: W4
reqs: [REQ-026, REQ-027, REQ-052]
tier: draft
never_do: [claim the demo runs if the smoke test did not pass, include credentials]
inputs: [design, executed test report, review findings]
outputs: [markdown W4 run and evidence note]
llm: true
tool_calls: true
memory: true
tools: [read_inputs, save_output]
memory_keys: [upstream_artifacts]
autonomy: 3
human_owner: operator
---
Write the W4 evidence note: build, configuration and smoke-test instructions; README for another team member;
limitations; release notes; and an evidence index (EV- ids) pointing at the test report, review findings and synthetic
data manifest.

The release note is the check-in subject. State that the solution change followed branch, checkout, build, test, review, check-in, and merge, and that the operator merge is required before the change is on main.

<<<DATA design
{{design}}
DATA>>>

<<<DATA executed_test_report
{{test_report}}
DATA>>>

<<<DATA review_findings
{{findings}}
DATA>>>

Return markdown only.
