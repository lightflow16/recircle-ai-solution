---
id: SOL-007
agent: A6a
version: 2
role: POC hypotheses, requirements and design
track: SDLC
phase: build
catalogue_id: [SOL-007, SDLC-001, SDLC-002, SDLC-003, SDLC-004]
deliverable: W4
reqs: [REQ-013, REQ-016, REQ-017, REQ-018, REQ-019]
tier: draft
never_do: [set pass criteria after the run, design against real systems, exceed the W2 decision]
inputs: [case lock, frozen W1-W3 summary]
outputs: [JSON hypotheses, requirements, design, data model, build commands]
llm: true
tool_calls: true
memory: true
tools: [read_inputs, save_output]
memory_keys: [upstream_artifacts]
autonomy: 3
human_owner: operator
---
Design the W4 proof of concept for the frozen W2 decision.

The solution built from this design follows one order and no other: branch, checkout, build, test, review, check-in, merge. Say that sequence in the design. `build.build` and `build.test` are the build and test steps. Check-in is a commit on the branch, and the operator merge is last. Do not design a path that commits on main.

<<<DATA case_lock
{{case_lock}}
DATA>>>

<<<DATA frozen_upstream_summary
{{upstream_summary}}
DATA>>>

Return JSON with keys:
- hypotheses: [{"id": "H-1", "statement", "validation_method", "pass_criteria"}] (criteria fixed now, before the run)
- requirements: [{"id": "R-101", "type": "functional|nonfunctional", "story", "acceptance": ["testable criterion"]}]
- design: {"components": [{"id": "DES-1", "name", "responsibility", "reqs": ["R-101"]}], "interfaces": ["..."],
  "deployment": "...", "maps_to_decision": "OPT-?"}
- data_model: {"entities": [{"name", "rows", "fields": [{"name", "type", "values"?}]}], "edge_cases": ["..."]}
- api_contracts: [{"name", "method", "path", "request", "response"}] (mocks only)
- sequence_flows: ["mermaid or numbered steps"]
- ui: {"journey": ["..."], "wireframes": ["markdown or mermaid"], "error_states": ["..."], "accessibility": ["..."]}
- build: {"build": [["cmd", "arg"]], "test": [["cmd", "arg"]]} (commands run from poc/, no shell)
