# D2 Architecture options & decision (SYNTHETIC dry-run case)

## 1. Recommendation

Recommend OPT-B, the ranked queue with a drafting assistant. The team makes the final choice.

## Options compared

| Option | Decision path | Agents and tiers | Run-cost drivers | Reversal trigger |
|---|---|---|---|---|
| OPT-A | Rules order the queue; analyst decides | none | analyst time | urgent misses above 5% |
| OPT-B | AG-1 ranks with reasons; analyst reviews; AG-2 drafts; manager approves | AG-1 recommend, AG-2 draft | tokens, analyst time | overrides above 30% |
| OPT-C | Status page; FIFO with manual urgent flag | AG-2 draft | portal | low portal use |

Every option keeps the person as the decision maker for adjustments.

## 3. Trade-offs and implications

OPT-B needs synthetic notes and adds token cost (ASSUMPTION: under 50 USD per month). Reversal trigger: analysts
override more than 30% of rankings.

## 4. Controls

A person approves every adjustment (FACT). AG-1 output is reviewed by the analyst; AG-2 drafts are approved.

## Current state

FACT: exceptions arrive in three systems and analysts re-key them before anyone can rank the queue. The chosen option has to improve that path. A person still approves every adjustment.

### Weighted decision matrix (computed by code)

| Option | business_outcome (25%) | feasibility_in_poc (20%) | control_and_safety (20%) | run_cost (15%) | reversibility (10%) | time_to_value (10%) | Weighted /100 |
|---|---|---|---|---|---|---|---|
| OPT-B | 5 | 4 | 4 | 4 | 4 | 4 | 85.0 |
| OPT-A | 2 | 5 | 5 | 5 | 5 | 4 | 83.0 |
| OPT-C | 3 | 3 | 4 | 3 | 4 | 2 | 64.0 |

Baseline OpEx per month (computed by code from D1 inputs, ASSUMPTION): 6215.0
