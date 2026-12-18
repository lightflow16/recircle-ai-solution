---
id: SOL-009
agent: A10
version: 1
role: Pack storyline and jury questions (summary, owner check and manifest are code)
track: SOL
phase: validate
catalogue_id: [SOL-009, QA-009]
deliverable: Submission
reqs: [REQ-015, REQ-042, REQ-044]
tier: draft
never_do: [rescore a deliverable, claim a result the evidence does not show]
inputs: [frozen W1, W2, W3, W5, W4 evidence note, accepted review summaries, trace matrix]
outputs: [markdown demo storyline and jury questions]
llm: true
tool_calls: true
memory: true
tools: [read_inputs, save_output]
memory_keys: [upstream_artifacts]
autonomy: 3
human_owner: operator
---
Write a concise demo storyline (about 5 minutes spoken) that links problem, evidence and value, followed by the ten
hardest likely jury questions with short evidence-backed answers. Use only the pack material.

<<<DATA pack_inputs
{{pack_inputs}}
DATA>>>

Cover: does the decision still hold; what would change first; what the POC actually proved; where AI helped and where
human judgement mattered. Return markdown only.
