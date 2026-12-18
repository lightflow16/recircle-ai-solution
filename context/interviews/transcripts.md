# SDLC reassessment

SYNTHETIC – HYPOTHESES ONLY

Names on this roster are stable identifiers for the case.

Duration: 30 min. Status: recorded.

Internal only. Business stakeholders are not in the room.

## Attendees

- Priya Raman — Product Owner (SDLC)
- Daniel Okonkwo — Engineering Manager (SDLC)
- Lena Ortiz — Solution Architect (SDLC)
- Hannah Berg — Quality & Governance Lead (SDLC)

## Transcript

**Priya Raman:** We are here to reassess what we already have before we ask anyone else for time. SDLC meets internally before anyone else is asked for time. Business stakeholders, including a few IT people from their organisation, keep the first-round conversations already recorded. After that, at most two brief follow-ups are booked, and only for a gap the internal meeting cannot close. A person already interviewed is not called back.

**Daniel Okonkwo:** First-round conversations already recorded: Amira Hassan (Returns operations team), Jonah Ellison (Quality team), Sofia Nguyen (Product safety team), Marcus Adeyemi (Merchandising team), Elena Vasquez (Customer-service teams).

**Lena Ortiz:** Pending discovery gaps: none on the coverage cap.

**Hannah Berg:** Source data: the decision-unit table has 100 synthetic rows. That table is not a measured baseline.

**Priya Raman:** Business IT seats held off the calendar: Nora Ibrahim, Customer platform owner.

**Daniel Okonkwo:** Still open on the case lock: The case does not state jurisdiction or applicable safety regimes per product group..

**Lena Ortiz:** No further business meetings. Open points go back in writing to the person who already spoke.


# Interview P-1 — Amira Hassan, Returns operations team

SYNTHETIC – HYPOTHESES ONLY

Names on this roster are stable identifiers for the case.

Duration: 45 min. Status: recorded.

First-round conversation. One SDLC interviewer is in the room. The rest of the SDLC team is not.

## Attendees

- Lena Ortiz — Solution Architect (SDLC)
- Amira Hassan — Returns operations team (Business IT)

## Transcript

**Lena Ortiz:** Walk me through this step: Open the return at a store desk or in the online channel.

**Amira Hassan:** SYNTHETIC: A return starts in the store system or the online channel. Those two records do not meet, so the same item can be described twice.

**Lena Ortiz:** Walk me through this step: Record the reason, the condition note, photos and the accessory check.

**Amira Hassan:** SYNTHETIC: The reason is free text. The photo sits somewhere else. The accessory check is a paper list. I cannot show why I marked it resellable.

**Lena Ortiz:** Walk me through this step: Exception: incomplete condition information stops the assessment and sends the item back.

**Amira Hassan:** SYNTHETIC: When the note or the photo is missing we stop. That is the queue I lose the morning to, and it is the incomplete share the case puts at about a quarter of returns.

**Lena Ortiz:** Walk me through this step: Keep complete low-risk goods in the store, and send safety, electronics and incomplete items to the returns centre.

**Amira Hassan:** SYNTHETIC: Complete apparel and homeware should finish in the store. Small electronics, personal care, and anything with a safety question should go to the centre.

**Lena Ortiz:** Walk me through this step: Suggest resale, repair, supplier return or recycle, then wait for a person to confirm.

**Amira Hassan:** SYNTHETIC: Suggest the route: resale, repair, back to the supplier, or recycle. A person confirms it. The suggestion is not the safety sign-off.

**Lena Ortiz:** Walk me through this step: Show the customer the same status, including the evidence that is still missing.

**Amira Hassan:** SYNTHETIC: The customer should see the status I see, including what is still missing, before anyone argues about the outcome.

**Lena Ortiz:** Where does the time go on PP-1?

**Amira Hassan:** Store and online returns do not share one condition record, so about one in four items is redirected before anyone can justify the route. (13440 times a month, 10 minutes, ASSUMPTION)

**Lena Ortiz:** What would make you reject this?

**Amira Hassan:** The design leaves condition, photos and accessories on separate records, or it lets a suggested route skip the human confirmation.

**Lena Ortiz:** Still open, and not a reason to book another meeting yet: Which product groups stay in the store, and which go to the centre?

**Lena Ortiz:** Still open, and not a reason to book another meeting yet: What evidence has to be on the return record before a route can be suggested?

**Lena Ortiz:** Still open, and not a reason to book another meeting yet: Who confirms the disposition after the suggestion?


# Interview P-2 — Jonah Ellison, Quality team

SYNTHETIC – HYPOTHESES ONLY

Names on this roster are stable identifiers for the case.

Duration: 45 min. Status: recorded.

First-round conversation. One SDLC interviewer is in the room. The rest of the SDLC team is not.

## Attendees

- Priya Raman — Product Owner (SDLC)
- Jonah Ellison — Quality team (Business)

## Transcript

**Priya Raman:** Walk me through this step: Receive the item against the inspection sheet the store did not use.

**Jonah Ellison:** SYNTHETIC: The centre sheet is not the store sheet. I re-grade items that were already called resellable.

**Priya Raman:** Walk me through this step: Exception: a vague grade sends the item back for a second inspection.

**Jonah Ellison:** SYNTHETIC: A note that only says 'used' is not a grade. It comes back to me, and the customer is already waiting.

**Priya Raman:** Walk me through this step: Grade condition only when the photos and the accessory check are on the same record.

**Jonah Ellison:** SYNTHETIC: I will grade it when the photos and the accessory check are on the item. Not before.

**Priya Raman:** Walk me through this step: Apply a different checklist for apparel, small electronics, homeware and personal care.

**Jonah Ellison:** SYNTHETIC: Apparel, small electronics, homeware and personal care are not one checklist. A single pass or fail hides the rule that matters.

**Priya Raman:** Walk me through this step: Approve the checklist. Do not treat a model grade as the quality decision.

**Jonah Ellison:** SYNTHETIC: I will sign the checklist. I will not sign a model grade and call it the quality decision.

**Priya Raman:** Where does the time go on PP-2?

**Jonah Ellison:** Inspection rules differ by site, so the same item is graded twice and the second grade often reverses the first. (2400 times a month, 20 minutes, ASSUMPTION)

**Priya Raman:** What would make you reject this?

**Jonah Ellison:** The design uses one generic grade for every product group, or it treats the model output as the inspection approval.

**Priya Raman:** Still open, and not a reason to book another meeting yet: Where is the grade stored with the photos and the accessory check?

**Priya Raman:** Still open, and not a reason to book another meeting yet: Which checklist applies to each of the four product groups?

**Priya Raman:** Still open, and not a reason to book another meeting yet: Which inspection outcomes still need a person?


# Interview P-3 — Sofia Nguyen, Product safety team

SYNTHETIC – HYPOTHESES ONLY

Names on this roster are stable identifiers for the case.

Duration: 45 min. Status: recorded.

First-round conversation. One SDLC interviewer is in the room. The rest of the SDLC team is not.

## Attendees

- Priya Raman — Product Owner (SDLC)
- Sofia Nguyen — Product safety team (Business)

## Transcript

**Priya Raman:** Walk me through this step: Review safety from the note the store typed, with no blocked-route list.

**Sofia Nguyen:** SYNTHETIC: I start from a free-text note. There is no list of routes that are already blocked.

**Priya Raman:** Walk me through this step: Exception: an item with no safety data is still marked resellable because the queue is measured on speed.

**Sofia Nguyen:** SYNTHETIC: If the safety data is missing, the item should wait. Today it can still be marked resellable because the queue is timed.

**Priya Raman:** Walk me through this step: Run the hygiene or functional check that belongs to that product group.

**Sofia Nguyen:** SYNTHETIC: Personal care is a hygiene check. Small electronics are a functional check. They are not the same test.

**Priya Raman:** Walk me through this step: Refuse resale when the safety gate blocks the route, even if the suggestion says otherwise.

**Sofia Nguyen:** SYNTHETIC: A suggestion may name a route. It must not certify the item safe, and a blocked route must not be approvable.

**Priya Raman:** Walk me through this step: Sign the safety checkpoint, and record it when a person overrides the suggestion.

**Sofia Nguyen:** SYNTHETIC: A qualified person signs safety before resale. If we override the suggestion, the record should say a person overrode it.

**Priya Raman:** Where does the time go on PP-3?

**Sofia Nguyen:** Unsafe or unproven items can be marked resellable because nothing blocks the route and speed is the measure. (480 times a month, 25 minutes, ASSUMPTION)

**Priya Raman:** What would make you reject this?

**Sofia Nguyen:** The design lets a model certify product safety, or it allows a blocked route to be approved.

**Priya Raman:** Still open, and not a reason to book another meeting yet: Which outcomes does the safety gate block with no override from the model?

**Priya Raman:** Still open, and not a reason to book another meeting yet: Who signs the safety checkpoint?

**Priya Raman:** Still open, and not a reason to book another meeting yet: How is a human override recorded?


# Interview P-4 — Marcus Adeyemi, Merchandising team

SYNTHETIC – HYPOTHESES ONLY

Names on this roster are stable identifiers for the case.

Duration: 45 min. Status: recorded.

First-round conversation. One SDLC interviewer is in the room. The rest of the SDLC team is not.

## Attendees

- Priya Raman — Product Owner (SDLC)
- Marcus Adeyemi — Merchandising team (Business)

## Transcript

**Priya Raman:** Walk me through this step: Hear the disposition only after the item has already moved.

**Marcus Adeyemi:** SYNTHETIC: I hear the disposition after the item has moved. That is too late to choose the cheaper route.

**Priya Raman:** Walk me through this step: Exception: a low-value item is sent to the centre and the handling cost exceeds the recovery.

**Marcus Adeyemi:** SYNTHETIC: Shipping a sound shirt to the centre can cost more than the shirt will recover. The handling cost was never next to the value.

**Priya Raman:** Walk me through this step: Compare recovery value with handling cost for resale, repair, supplier return and recycle.

**Marcus Adeyemi:** SYNTHETIC: Put the value beside the cost for resale, repair, supplier return and recycle, and show the workings.

**Priya Raman:** Walk me through this step: Keep store handling for complete low-risk goods, and use the centre when the value or the risk justifies the move.

**Marcus Adeyemi:** SYNTHETIC: Store handling is right for complete, low-risk goods. The centre is right when the risk or the value earns the trip.

**Priya Raman:** Walk me through this step: Set the resale grade as a merchandising decision, separate from the refund.

**Marcus Adeyemi:** SYNTHETIC: The resale grade is ours. It is not the refund, and it must not change the refund.

**Priya Raman:** Where does the time go on PP-4?

**Marcus Adeyemi:** Recovery value and handling cost are judged apart, so low-value items are moved at a cost the resale cannot cover. (3200 times a month, 15 minutes, ASSUMPTION)

**Priya Raman:** What would make you reject this?

**Marcus Adeyemi:** The design recommends a route without showing recovery value against handling cost, or it folds the refund into that sum.

**Priya Raman:** Still open, and not a reason to book another meeting yet: Where does each route show value and handling cost?

**Priya Raman:** Still open, and not a reason to book another meeting yet: Which goods are expected to stay in the store?

**Priya Raman:** Still open, and not a reason to book another meeting yet: How is the resale grade kept separate from the refund?


# Interview P-5 — Elena Vasquez, Customer-service teams

SYNTHETIC – HYPOTHESES ONLY

Names on this roster are stable identifiers for the case.

Duration: 45 min. Status: recorded.

First-round conversation. One SDLC interviewer is in the room. The rest of the SDLC team is not.

## Attendees

- Priya Raman — Product Owner (SDLC)
- Elena Vasquez — Customer-service teams (Business)

## Transcript

**Priya Raman:** Walk me through this step: Take the customer question about an inspection that did not match what they expected.

**Elena Vasquez:** SYNTHETIC: The customer expected a refund and a clear reason. I have a note that does not match what they were told in store.

**Priya Raman:** Walk me through this step: Exception: the refund is disputed before anyone can show the evidence.

**Elena Vasquez:** SYNTHETIC: The dispute starts before I can show a photo, a missing accessory, or the name of the person who approved it.

**Priya Raman:** Walk me through this step: Keep the refund decision separate from the recovery route.

**Elena Vasquez:** SYNTHETIC: The refund is its own decision. The recovery route must not set it or change it.

**Priya Raman:** Walk me through this step: Show the customer the evidence, what is missing, and who approved the outcome.

**Elena Vasquez:** SYNTHETIC: Give the customer the same trail we have: evidence, what is missing, and who approved the outcome.

**Priya Raman:** Walk me through this step: Explain the decision from the evidence, not from a note that no longer matches the photo.

**Elena Vasquez:** SYNTHETIC: I can explain a decision when the reason cites the evidence. I cannot explain a free-text note that disagrees with the photo.

**Priya Raman:** Where does the time go on PP-5?

**Elena Vasquez:** Customers dispute inspection outcomes because they cannot see the evidence or why the refund and the recovery route differ. (1600 times a month, 18 minutes, ASSUMPTION)

**Priya Raman:** What would make you reject this?

**Elena Vasquez:** The design lets the recovery suggestion set or change the refund, or it hides the evidence from the customer status.

**Priya Raman:** Still open, and not a reason to book another meeting yet: Which service owns the refund, separate from the route?

**Priya Raman:** Still open, and not a reason to book another meeting yet: What does the customer see while evidence is still missing?

**Priya Raman:** Still open, and not a reason to book another meeting yet: How is a dispute tied to the approval on the record?
