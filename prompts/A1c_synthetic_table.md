---
id: SOL-011
agent: A1c
version: 1
role: Synthetic decision table (code, never called as a model)
track: SOL
phase: explore
catalogue_id: [SOL-011]
catalogue_status: new
deliverable: W1
reqs: [REQ-048]
tier: read-only
never_do: [use real customer data]
inputs: [A1b baseline, case lock]
outputs: [context/decision_units.csv]
llm: false
tool_calls: false
memory: false
tools: []
memory_keys: []
autonomy: null
human_owner: operator
---
A1c is implemented in `src/friday/synth/generate.py::decision_units`. It writes a seeded, watermarked synthetic table of the
selected case's decision units (N of M under the capacity limit), with column names taken from the A1b baseline.
It costs nothing and makes no model call.
