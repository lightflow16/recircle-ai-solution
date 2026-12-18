---
id: SMOKE-001
agent: smoke
version: 1
role: Calibration ping
track: OPS
phase: explore
catalogue_id: [OPS-002]
catalogue_status: new
deliverable: none
reqs: [REQ-053]
tier: read-only
never_do: [return more than one word]
inputs: []
outputs: [one word]
llm: true
tool_calls: false
memory: false
tools: []
memory_keys: []
autonomy: null
human_owner: operator
---
Reply with the single word OK.
