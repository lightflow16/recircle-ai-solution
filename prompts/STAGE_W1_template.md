---
id: STAGE-W1-TEMPLATE
agent: W1-template
version: 1
role: W1 template author
track: SOL
phase: explore
catalogue_id: [SOL-001]
deliverable: W1
reqs: [REQ-007]
tier: recommend
never_do: [fill the sections with facts, invent a schedule, add a section that is not listed]
llm: true
tool_calls: true
memory: true
tools: [read_inputs]
memory_keys: [d_spec, schedule]
autonomy: 2
human_owner: operator
inputs: [W1 specification, schedule, case title]
outputs: [markdown skeleton]
---
Create the W1 section skeleton for this case and this session. Do not fill the sections.

<<<DATA schedule
{{schedule}}
DATA>>>

<<<DATA d1_specification
{{d_spec}}
DATA>>>

Case title: {{case_title}}

Use these headings, in this order: Answer first, Problem and context, Stakeholders, Success measures, Open questions.
Problem and context holds the problem statement and the business context. Stakeholders holds roles, primary interests, and concerns. Further sections may carry constraints, effort, assumptions, or a glossary when the storyline needs them.
The Problem and context section is where the use-case context lives. Later stages read that section. They do not receive the case again.
Return the skeleton only.
