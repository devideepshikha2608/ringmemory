# Fraud Review Decision Rules (Questions and Answers)

Each section answers one question RingMemory agents ask before sending an application to fraud review. Rules come from the review policy and identifier guide.

## What should happen when an application has one strong identifier match to a confirmed fraud ring pattern?

One strong identifier match (device fingerprint, phone number or email address) to a confirmed consortium fraud ring pattern sends the application to human fraud review. The application is not declined. The reviewer sees which identifier matched and which confirmed pattern it belongs to.

## What should happen when an application matches a confirmed fraud ring pattern on two or more identifiers?

Two or more identifier matches to the same confirmed consortium fraud ring pattern send the application to human fraud review with high priority. Several matching identifiers make a coincidence much less likely than a single match. The application is still not declined automatically.

## What should happen when an application matches a confirmed fraud ring only on employer or address and also has the fraud ring loan profile?

A medium identifier match (employer or mailing address) to a confirmed fraud ring pattern is not enough on its own, because large employers and apartment buildings create innocent overlaps. When the same application also shows the fraud ring loan profile (a thin credit file and an amount just under the $10,000 auto-approval limit), there are two independent signals, and the application goes to human fraud review.

## What should happen when an application shares a device or phone with another application already under fraud review?

Fraud rings change some identifiers and keep others. When an application shares a strong identifier (device, phone or email) with an application already under fraud review in the same shift, it goes to human fraud review as a linked application, even if that identifier is new and not yet part of a confirmed pattern. The link is recorded in the decision trace.
