---
id: SOL-005
agent: A4
version: 3
role: W2 author and options critic (Architecture options & decision)
track: SOL
phase: build
catalogue_id: [SOL-005]
deliverable: W2
reqs: [REQ-011]
tier: draft
never_do: [compute weighted totals, overrule the human choice, hide a trade-off]
include_format: true
inputs: [case lock, frozen W1 problem and use-case context, A3 options, criteria, W2 specification, schedule, human note]
outputs: [markdown W2 with an option_scores JSON block]
llm: true
tool_calls: true
memory: true
tools: [read_inputs, save_output]
memory_keys: [d1_problem, d1_use_case, options, schedule]
autonomy: 3
human_owner: operator
---
Write W2, "Architecture options & decision", in the same shape as W1: answer first, then the sections, then the score block.
Stay inside the stage mark. Critique the options fairly, then score each option per criterion
(integers 1–5). Code computes the weighted matrix and the OpEx and inserts them; refer to them as "computed by code".

<<<DATA schedule
{{schedule}}
DATA>>>

<<<DATA d2_specification
{{d_spec}}
DATA>>>

<<<DATA d1_problem_statement
{{d1_problem}}
DATA>>>

<<<DATA d1_use_case_context
{{d1_use_case}}
DATA>>>

<<<DATA case_lock
{{case_lock}}
DATA>>>

<<<DATA frozen_upstream_summary
{{upstream_summary}}
DATA>>>

<<<DATA options
{{options}}
DATA>>>

Criteria: {{criteria}}

<<<DATA human_note
{{human_note}}
DATA>>>

Cover for each option: rationale, implications, regulation and control points, run-cost drivers, the agents and tiers it
needs, and its reversal trigger. Compare pros and cons of at least two options and justify the one you recommend.
For the recommended option state its downside plainly and what would change your mind: the evidence, threshold
or event that would make the team reverse to another option. Trace each option to the W1 requirements, pain
points and constraints it answers (use the option's trace ids); an option that could be recommended for any
unrelated case, with no case volumes, actors or hand-offs in its rationale, must be rebuilt or dropped.
Add a Traceability appendix before the score block: Section | Requirement | Evidence | Success metric,
where Evidence is a case fact, a DERIVED figure with inputs, or a labelled assumption with its range or method.
Inside Trade-offs and implications, balance IT feasibility against organisational dynamics: ownership and budget
shifting from COO/CFO to CIO/CDO, power struggles, resistance, adoption risk, and business value.
Write that section so the business-side interview panel can act on it: the Sceptical customer executive's
challenge and the CXO's decision are answered answer-first, the Industry/domain expert's criteria and the
Risk & compliance officer's control points are visible per option, the Accountable implementation leader's
feasibility and reversal trigger are stated, and the explicit ask to the Steering committee members is named.
Include a section headed "Current state" that says how the work happens today.
W3 reads that section. Do not attach a separate use-case write-up. Recommend one option but state that the team makes the final choice.
End the markdown with a fenced json block: {"option_scores": {"OPT-A": {"<criterion>": 1-5}}, "recommended": "OPT-A"}
