---
id: SOL-010
agent: A1b
version: 5
role: Requirements baseline and stakeholder register
track: SOL
phase: explore
catalogue_id: [SOL-010]
catalogue_status: new
deliverable: W1
reqs: [REQ-007, REQ-044]
tier: draft
never_do: [invent a jurisdiction, add requirements not traceable to the case, give an agent final-decision authority]
inputs: [selected case slice, case lock]
outputs: [JSON baseline, stakeholder register, open questions, trace ids]
llm: true
tool_calls: true
memory: true
tools: [read_inputs, save_output]
memory_keys: [upstream_artifacts]
autonomy: 3
human_owner: operator
---
Build the atomic requirement baseline for the selected case only.

<<<DATA case_slice
{{case_slice}}
DATA>>>

<<<DATA case_lock
{{case_lock}}
DATA>>>

Produce all four lists. The object is invalid if business_needs is missing.
- business_needs: ids `BN-1..`, each with text and tag. Tag is exactly one of FACT, ASSUMPTION, HYPOTHESIS, UNKNOWN.
  Use FACT only when the case states it. Use ASSUMPTION when you inferred it. Do not use DERIVED or any other word.
- capabilities: ids `CAP-1..`. The link key is `bn`, an array of business-need ids, even when there is only one.
  Do not use `linked_to_bn`.
- requirements: ids `R-01..`, atomic, testable, each with the same four tags. `bn` and `cap` are arrays of ids,
  even when there is only one id. `due_now` is an array of W1, W2, W3 and/or W5, naming the stage that owns
  substantive proof. Every requirement carries `evidence`: a short quote (25 words at most) or a precise
  pointer to the case passage or case-lock line it comes from, or, for an inferred requirement, its basis
  tagged ASSUMPTION. This baseline is the evidence ledger the author drafts against and the reviewer scores
  against; a requirement with no evidence pointer is a guess, so do not write one.
  Every requirement also carries `priority` (Critical, Essential or Supporting: Critical when the case makes
  it a constraint, a consent/safety rule or a success measure the stage must define; Essential when the
  deliverable specification or the case requires its stage-appropriate treatment now; Supporting otherwise)
  and `metric`: the name of the success measure this requirement moves, copied from the case's measures, or
  "none — constraint" for a guardrail requirement. Every success measure or outcome the case names becomes
  its own requirement row with `due_now` including W1, so no measure exists without a baseline row the
  author must answer. When a requirement has a stage-appropriate minimum treatment at more than one stage
  (for example a constraint W1 must identify, W3 must turn into a control and W5 must assign an owner), list
  every such stage in `due_now`; do not hide the minimum treatment behind a single later owner.
- stakeholders: rows with `id`, `type` (human or agent), `role` and `tag`. Add `authority`: what this
  stakeholder may decide or approve (for the decision owner, the exact decision the case gives them; for
  others, "none — advises" or the case-stated right). Human rows carry role and authority only: never
  interests, concerns or goals — those come from the synthetic personas and are hypotheses, so a human row
  that states an interest as a case fact makes the author tag it FACT. Human rows cover, where the case has them: customer or end user,
  frontline operator, decision owner, risk and compliance, IT or platform, finance sponsor. Use the case's role names;
  mark anything not named in the case as ASSUMPTION. Do not invent the standing catalogue seats (Product Owner,
  Engineering Manager, Solution Architect, Quality & Governance Lead). Code adds those, and any conditional seat the case
  activates, from the workforce catalogue.
- Business-side interview panel: in addition to the case roles, always add one human row for each of these exact
  the business-side challenge roles, so A2a can build their personas, A2b can interview them and A2c can
  map their journeys: `Sceptical customer executive`, `Industry/domain expert`, `Risk & compliance officer`,
  `Accountable implementation leader`, `Steering committee members`, `CXO`. Keep those role names verbatim in
  `role`. Tag a panel row FACT only when the case names that seat; otherwise tag it ASSUMPTION — a panel row is
  an interview and challenge seat that supplements W1 to W5, never evidence that the case states the role. If a
  case role already is one of these seats (for example a case risk and compliance owner), rename that row to the
  exact panel role instead of adding a duplicate. Never add a row for the Independent Senior Consulting-Quality
  Reviewer: that persona is the A8 reviewer, not a business stakeholder, and its views are never interview
  evidence. Every agent row must include owner_role, purpose, tier
  (read-only|recommend|draft|execute-with-approval), reads, writes, never_do, escalation and audit_evidence.
  `reads`, `writes` and `never_do` are arrays of strings, even when there is only one.

Shape, abbreviated:
{"business_needs":[{"id":"BN-1","text":"...","tag":"FACT"}],
 "capabilities":[{"id":"CAP-1","text":"...","bn":["BN-1"]}],
 "requirements":[{"id":"R-01","text":"...","tag":"FACT","evidence":"case: short quote or passage pointer","priority":"Critical","metric":"...","bn":["BN-1"],"cap":["CAP-1"],"due_now":["W1"]}],
 "stakeholders":[{"id":"SH-1","type":"human","role":"...","tag":"FACT","authority":"..."},{"id":"AG-1","type":"agent","role":"...","tag":"ASSUMPTION","owner_role":"...","purpose":"...",
 "tier":"recommend","reads":["queue"],"writes":["ranking"],"never_do":["approve a payment"],"escalation":"...","audit_evidence":"..."}]}
- decision_taxonomy: the decision types and outcomes the case implies.
- open_questions: every row needs id, topic, gap, owner_role and working_assumption. A row missing gap or working_assumption is dropped.
  Every row also needs `impact_if_wrong` and `validation_point`; neither may be left empty. impact_if_wrong
  states, in one sentence, what breaks or is decided wrongly if the working assumption is false (cost,
  customer harm, compliance exposure, rework). validation_point states when and how the assumption gets
  checked: a stage, a pilot point before the dependent decision is taken, or a named evidence source.
  Derive both from the case and the working assumption; tag the derived sentence ASSUMPTION inside the
  text when the case does not state it. An assumption with no stated consequence cannot be weighed by the
  author or the reviewer, so do not write one.

Return one JSON object with those keys.
