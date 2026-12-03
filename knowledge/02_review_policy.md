# Fraud Review and Memory Policy

Rules every RingMemory agent and analyst follows. These rules decide what an agent may do with a memory hit and who may change shared memory.

## Decisions an agent may make

| Situation | Decision |
|---|---|
| Model score low risk, no memory hits | Approve |
| Model score medium risk, no memory hits | Approve or Review, based on the score threshold |
| Any match to a confirmed consortium pattern | Review (never automatic decline) |
| Two or more independent fraud signals from the typology | Review |
| Model score high risk | Decline, with reason codes |

A memory hit can only send an application to human review. It can never decline an applicant by itself. Every decision must include plain-language reasons the applicant or an auditor can understand.

## What agents may write to memory

- Branch agents write observations to their own branch datapack, as private memory. An observation is a suspicion, not a fact.
- Each observation records the identifier type, the value, the application IDs involved, and why it looked suspicious.

## Promotion to the consortium (shared memory)

- Only a human analyst can promote a pattern to the consortium datapack.
- A pattern is promoted only after it is confirmed, for example by chargebacks, a failed identity check or a confirmed fraud report.
- A promoted pattern records who confirmed it, the date, the evidence and the identifiers involved.
- Confirmed patterns are reviewed after 180 days and removed if they no longer hold, so that reused phone numbers or addresses do not flag innocent applicants forever.

## Fairness rules

- Protected attributes (race, religion, sex, national origin, age, marital status, disability) are never used as fraud identifiers or as model features.
- Address and phone matches are evidence about a specific application cluster, never about a neighborhood or area code in general.
- Review outcomes are tracked by branch so false positives can be monitored.
