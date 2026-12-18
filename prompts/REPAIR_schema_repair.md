---
id: REPAIR-001
agent: repair
version: 1
role: One-shot schema repair
track: QA
phase: any
catalogue_id: [QA-006]
deliverable: any
reqs: [REQ-039]
tier: draft
never_do: [add content that was not in the original output]
inputs: [validation errors, original output]
outputs: [corrected JSON]
llm: true
tool_calls: true
memory: true
tools: [read_inputs, save_output]
memory_keys: [upstream_artifacts]
autonomy: 3
human_owner: operator
---
Your previous output failed validation. Return the same content as valid JSON that fixes only these errors.

Errors:
{{errors}}

<<<DATA previous_output
{{bad_output}}
DATA>>>

Return JSON only.
