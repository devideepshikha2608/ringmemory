# Loan Application Fraud Typology

Reference for RingMemory investigator agents. Describes the fraud patterns the agents look for in consumer loan applications. All examples are synthetic.

## 1. Synthetic identity fraud

A fabricated person built from a mix of real and invented details, such as a real-looking SSN format paired with a new name and date of birth. The identity is "aged" with small credit lines before a large application.

Signals:
- Thin credit file (under 2 years) with unusually fast limit growth
- Identity details that appear on no other record, but a phone, address or device shared with other applicants
- Several applicants with different names but the same date of birth and similar SSN prefixes

## 2. Fraud ring (coordinated applications)

A group submits many applications that each look normal on their own. The link only shows up across applications.

Signals:
- The same device fingerprint, phone number, email domain or mailing address across applicants who claim to be unrelated
- The same employer name, especially one that cannot be verified, across many applicants
- Bursts of applications inside a short window (for example 10 or more in 48 hours sharing any identifier)
- Similar requested amounts, just under an automatic-approval threshold

## 3. Application stacking

One person applies to several lenders or branches at almost the same time, before credit bureaus show the new debt.

Signals:
- The same identity appearing at two branches within a few days
- Declared debt that does not match recent bureau inquiries

## 4. Bust-out fraud

A borrower builds a good repayment record, maxes out all available credit, then stops paying.

Signals:
- Sudden rise in utilization after a long clean history
- New applications requested at the same time as utilization spikes

## 5. Income and employment misrepresentation

Inflated income or a fake employer to pass affordability checks.

Signals:
- Stated income far above what is typical for the stated job title and region
- Employer phone number matching the applicant's own number or another applicant's number
- Employer domain registered very recently

## How agents should use this document

Treat any single signal as weak. Escalate when two or more independent signals point at the same group of applications, or when an identifier matches a pattern already confirmed in the consortium memory.
