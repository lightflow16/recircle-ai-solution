# D5. Delivery & risk plan

**Case:** Case B — ReCircle AI
**Deliverable:** D5 — Delivery & risk plan
**Version:** 1.0
**Date:** 2026-12-11
**Status:** Frozen for jury presentation
**Authorship:** AI-assisted from D1–D4 remap

---

## Answer first

**RECOMMENDATION:** Pilot Hybrid Option 3 in 8–12 stores + one returns centre for apparel and homeware first; keep small electronics on specialist path; keep personal-care seal checks fully human. Expand once agreement and dispute metrics clear the pilot gates.

## 1. Delivery waves

| Wave | Scope | Exit gate |
|---|---|---|
| 0 | PoC (done) — synthetic Item Passport, safety gate, review queue | Demo scenarios green |
| 1 | Pilot apparel + homeware; store tablet + centre console | Assessor agreement ↑; dispute rate ↓; zero unsafe resale |
| 2 | Small electronics specialist path + partner recovery drafts | Technician cycle time; wipe verification audit |
| 3 | Personal-care seal workflow hardening + QA drift agents | Batch/expiry exception rate within policy |
| 4 | Scale to full 80-store estate | Cost/return and recovery value vs baseline |

## 2. Risks and controls

| Risk | Likelihood | Impact | Control |
|---|---|---|---|
| Unsafe item reaches sale | Med | High | SV-01 hard block; mandatory human checks (H-01) |
| Model invents policy | Med | High | Retrieval over approved policy versions only; no write to policy store |
| Refund confusion | Med | Med | SV-02 independent; AI cannot change entitlement |
| Store adoption resistance | Med | Med | Tablet UX; clear override; measure time-on-task |
| OQ-JUR legal mismatch | Med | High | Product-safety sign-off before freeze of rules |

## 3. AI vs human evidence (from PoC)

| Task | AI | Human |
|---|---|---|
| Evidence capture guidance | Primary | Supervises exceptions |
| Safety certification | Never | Always accountable |
| Route proposal | Primary | Approves when triggered |
| Refund | Never | Policy + CS |
| Policy change | Draft only | Owners publish |

## 4. Success measures (carry from D1)

Agreement between assessors; recovery value; unnecessary disposal ↓; traceability; dispute rate ↓. Targets remain ASSUMPTION until pilot baselines are measured.

## 5. Jury pack pointers

- Solution artifacts: `solution/artifacts/recircle/`
- Architecture HTML: `solution/artifacts/architecture/`
- Design system: `solution/artifacts/design-system/`
- This console: http://127.0.0.1:8793/
