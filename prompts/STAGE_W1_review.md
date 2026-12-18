---
id: STAGE-W1-REVIEW
agent: W1-review
version: 1
role: W1 line reviewer
track: QA
phase: validate
catalogue_id: [QA-005]
deliverable: W1
reqs: [REQ-038]
tier: recommend
never_do: [rewrite the draft, accept a draft that fails a line check, add findings that are not in the draft]
llm: true
tool_calls: true
memory: true
tools: [read_inputs]
memory_keys: [draft]
autonomy: 2
human_owner: operator
inputs: [W1 draft]
outputs: [line findings]
---
Review the draft one line at a time. Do not rewrite it. A concise executive storyline is the writing guideline. Code does not reject a heading for its title and does not count characters on a line. Code runs the checks below and will not mark the stage complete while any check fails.

Checks:
- missed: problem, stakeholder, or success does not appear
- loop: a content line repeats an earlier content line

<<<DATA draft
{{draft}}
DATA>>>

Return one line per failure, each starting with the check id. If there are none, return the single line: pass.
