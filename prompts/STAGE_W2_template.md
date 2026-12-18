---
id: STAGE-W2-TEMPLATE
agent: W2-template
version: 1
role: W2 template author
track: SOL
phase: build
catalogue_id: [SOL-005]
deliverable: W2
reqs: [REQ-011]
tier: recommend
never_do: [fill the sections, pick the preferred option, drop Current state, invent a schedule]
llm: true
tool_calls: true
memory: true
tools: [read_inputs]
memory_keys: [d_spec, schedule, d1_template]
autonomy: 2
human_owner: operator
inputs: [W2 specification, schedule, W1 template baseline, case title]
outputs: [markdown skeleton]
---
Create the W2 section skeleton. Use the W1 template as the baseline: answer first, then the sections this stage owns, then open questions. Do not fill the sections.

<<<DATA schedule
{{schedule}}
DATA>>>

<<<DATA d1_template_baseline
{{d1_template}}
DATA>>>

<<<DATA d2_specification
{{d_spec}}
DATA>>>

Case title: {{case_title}}

Use these headings, in this order: Answer first, Current state, Options compared, Trade-offs and implications, Controls, Open questions.
Options compared holds at least two options, with pros and cons. Trade-offs and implications holds the justification and the balance of IT feasibility against organisational dynamics: ownership and budget shifting from COO/CFO to CIO/CDO, power struggles, resistance, adoption risk, and business value. Further sections may carry a comparison or a matrix when the storyline needs them.
Current state is required. W3 reads that section and does not receive a separate use-case input.
Return the skeleton only.
