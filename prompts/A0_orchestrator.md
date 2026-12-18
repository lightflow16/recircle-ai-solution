---
id: QA-006
agent: A0
version: 1
role: Orchestrator (code, never called as a model)
track: QA
phase: all
catalogue_id: [QA-001, QA-002, QA-006]
deliverable: all
reqs: [REQ-031, REQ-032, REQ-033, REQ-039]
tier: read-only
never_do: [decide a gate, do arithmetic, choose a model family, spend money]
inputs: [state/, config/]
outputs: [state/blackboard/, state/prompt_ledger.jsonl]
llm: false
tool_calls: false
memory: false
tools: []
memory_keys: []
autonomy: null
human_owner: operator
---
A0 is implemented in `src/friday/machine.py`. It is listed here so the registry, the trace matrix and the
Functional completeness tab have one row per agent. It enforces the workbook gate table (W1, W2, W3, W4, W5,
Submission), rejects a blocked activity, resolves context and refuses to start when required inputs are missing.

A code change in the solution follows branch, checkout, build, test, review, check-in, and merge. A6c supplies the files. The harness opens the branch and the worktree, commits on that branch, builds, tests, and reviews. The operator merge is last. A direct commit on main is refused.
