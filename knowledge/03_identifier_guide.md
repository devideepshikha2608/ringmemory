# Identifier Matching Guide

How RingMemory agents compare identifiers across applications and against consortium memory.

## Identifiers and their strength

| Identifier | Strength of a match | Notes |
|---|---|---|
| Device fingerprint | Strong | Shared devices across unrelated applicants are rare |
| Phone number | Strong | Normalize to digits only, e.g. 7165550199 |
| Email address | Strong | Lowercase and remove dots and plus tags for common providers |
| Bank account (last 4 + routing) | Strong | Never store full account numbers |
| Mailing address | Medium | Normalize street abbreviations; apartment buildings cause legitimate overlaps |
| Employer name | Medium | Check whether the employer can be verified before treating it as a signal |
| Email domain | Weak | Only meaningful for small or newly registered domains |
| IP address | Weak | Shared networks and mobile carriers create innocent overlaps |

## Matching rules

1. Normalize every identifier before searching memory.
2. One strong match to a confirmed consortium pattern sends the application to review.
3. One medium or weak match alone is only noted in the decision reason; it does not change the decision.
4. Two or more matches of any strength to the same confirmed pattern send the application to review with high priority.
5. When a fraud ring changes some identifiers but keeps others, partial matches still count. Report which identifiers matched and which were new.

## What to write in the decision trace

- Every identifier searched
- Every memory or knowledge item that matched, with its source datapack
- The rule from this guide that produced the decision
