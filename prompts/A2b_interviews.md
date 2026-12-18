---
id: SOL-013
agent: A2b
version: 3
role: Synthetic stakeholder interviewer
track: SOL
phase: explore
catalogue_id: [SOL-013]
catalogue_status: new
deliverable: W1
reqs: [REQ-009]
tier: draft
never_do: [present quotes as real, state frequencies or times as facts]
inputs: [case lock, personas, selected interviewees]
outputs: [JSON interviews]
llm: true
tool_calls: true
memory: true
tools: [read_inputs, save_output]
memory_keys: [upstream_artifacts]
autonomy: 3
human_owner: operator
---
Run one synthetic interview for each selected interviewee, all in this single response.
Every quote is SYNTHETIC – HYPOTHESES ONLY. Every frequency and time cost is an ASSUMPTION.
`frequency_per_month` and `time_cost_min` are JSON numbers. Write 108000, never an expression such as 1200000 * 0.09.
Each pain point is a symptom. Add `root_cause_candidate`: one hypothesised cause behind it, worded as a
hypothesis that a later stage can test, or an empty string when the interview gives no basis for one.
The candidate must name a mechanism — a missing rule, a split record, an undefined hand-off, a capacity
mismatch — never a restatement of the symptom ("customers are confused" is a symptom, not a cause).
Every pain point also carries `basis` and `severity`. basis states how frequency_per_month and
time_cost_min were estimated: the range the true value plausibly sits in, or the method behind the
point figure, and what evidence would validate it. A bare number with no range or method is an
unsubstantiated claim when the author quotes it, so do not write one. severity is High, Medium or Low
from the monthly load (frequency x minutes) and the customer harm if the pain point is not fixed; put
that reasoning in basis. Each interview's journey_steps must include at least one exception or failure
step — a failed contact, missing information, an unmet language or accessibility need, a case running
up against its deadline — marked with the word "Exception:" at the start of the step. A journey with
only the happy path gives the author nothing to design a recovery for.

Interview panel rules. The selected interviewees include the business-side panel — Sceptical customer
executive, Industry/domain expert, Risk & compliance officer, Accountable implementation leader, Steering
committee members and CXO — alongside the operational case roles. For a panel interviewee:
- `journey_steps` is a decision journey, not an operational one: what that seat receives, what it challenges,
  what evidence it demands, and what it approves, blocks or escalates at W1, W2, W3 and W5.
- Each `pain_points` row names a decision gap, risk or evidence gap that seat would press, with
  `frequency_per_month` 0 and `time_cost_min` 0. A panel seat has no operational volume, and a non-zero figure
  would be summed into the FTE and OpEx inputs as if it were case workload.
- `quotes` stay SYNTHETIC challenge statements, and `validation_questions` are the questions that seat requires
  the current-stage deliverable to answer; `reject_if` is what makes that seat block progression.
Never run an interview for the Independent Senior Consulting-Quality Reviewer and never present a panel
view as a case fact: the panel supplements the processing and outputs of W1 to W5, it is not a source of
measured business evidence.

<<<DATA case_lock
{{case_lock}}
DATA>>>

<<<DATA personas
{{personas}}
DATA>>>

Interviewees: {{interviewees}}

Return JSON: {"label": "SYNTHETIC – HYPOTHESES ONLY", "interviews": [{"persona_id": "P-1",
"journey_steps": ["..."], "pain_points": [{"id": "PP-1", "text": "...", "frequency_per_month": 0,
"time_cost_min": 0, "root_cause_candidate": "RC-1: ...", "basis": "range ...; method ...; validated by ...",
"severity": "High|Medium|Low", "tag": "ASSUMPTION"}], "quotes": ["SYNTHETIC: ..."], "reject_if": "...",
"validation_questions": ["...", "...", "..."]}]}
