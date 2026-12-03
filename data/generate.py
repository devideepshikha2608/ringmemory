"""Generate synthetic loan applications with a planted fraud ring.

Run from the ringmemory folder:  python data/generate.py

Creates:
  data/week1_branch_a.csv   applications the agents see in week 1
  data/week2_branch_b.csv   applications the agents see in week 2
  data/labels.csv           ground truth (is_fraud, ring_id, outcome), never shown to agents

Week 1 (branch A): a fraud ring submits ~18 applications. No single application
looks unusual; the link is only visible across applications (shared devices,
phones, an apartment address, an unverifiable employer, amounts just under the
$10,000 auto-approval threshold, a 48-hour burst).

Week 2 (branch B): the same ring tries again at another branch. It changes names,
emails and the address, but reuses one device, one phone and the employer.

Legitimate applicants include innocent overlaps (people in the same apartment
building, people at the same large employer) so the agents can be tested for
false positives.

All data is synthetic. Fixed seed, so every run gives the same files.
"""

import csv
import random
import string
from datetime import datetime, timedelta
from pathlib import Path

from faker import Faker

SEED = 2608
N_LEGIT_PER_WEEK = 480
AUTO_APPROVAL_LIMIT = 10_000
OUT = Path(__file__).resolve().parent

fake = Faker("en_US")
Faker.seed(SEED)
rng = random.Random(SEED)

FIELDS = [
    "app_id", "branch", "week", "submitted_at", "applicant_name", "date_of_birth",
    "phone", "email", "address", "employer", "job_title", "stated_income",
    "requested_amount", "credit_history_months", "existing_debt", "device_id", "ip_address",
]

# Real-looking large local employers: many legitimate applicants share these.
BIG_EMPLOYERS = [
    "Lakeshore Health System", "Erie County Public Schools", "Niagara Frontier Transit",
    "Great Lakes Distribution Center", "Buffalo General Medical Group", "Seneca Insurance Group",
]
JOBS = {
    "Registered Nurse": (62_000, 95_000), "Teacher": (48_000, 78_000),
    "Warehouse Associate": (32_000, 46_000), "Software Developer": (85_000, 150_000),
    "Accountant": (55_000, 90_000), "Bus Operator": (42_000, 64_000),
    "Retail Supervisor": (36_000, 52_000), "Electrician": (50_000, 85_000),
    "Customer Service Rep": (30_000, 44_000), "Logistics Coordinator": (40_000, 60_000),
}
# Apartment buildings where several unrelated, legitimate applicants live.
SHARED_BUILDINGS = ["455 Delaware Ave", "120 Elmwood Ave", "38 Main St"]


def phone():
    return "716" + "".join(rng.choices(string.digits, k=7))


def device():
    return "dev-" + "".join(rng.choices("0123456789abcdef", k=10))


def email_for(name):
    user = name.lower().replace(" ", ".").replace("'", "")
    return f"{user}{rng.randint(1, 99)}@{rng.choice(['gmail.com', 'yahoo.com', 'outlook.com'])}"


def legit_app(app_id, branch, week, start):
    name = fake.name()
    job, (lo, hi) = rng.choice(list(JOBS.items()))
    income = rng.randint(lo, hi)
    if rng.random() < 0.08:
        address = f"{rng.choice(SHARED_BUILDINGS)}, Apt {rng.randint(1, 40)}, Buffalo, NY 142{rng.randint(1, 26):02d}"
    else:
        address = f"{fake.street_address()}, Buffalo, NY 142{rng.randint(1, 26):02d}"
    employer = rng.choice(BIG_EMPLOYERS) if rng.random() < 0.35 else fake.company()
    return {
        "app_id": app_id, "branch": branch, "week": week,
        "submitted_at": (start + timedelta(minutes=rng.randint(0, 7 * 24 * 60))).isoformat(timespec="minutes"),
        "applicant_name": name,
        "date_of_birth": fake.date_of_birth(minimum_age=21, maximum_age=70).isoformat(),
        "phone": phone(), "email": email_for(name), "address": address,
        "employer": employer, "job_title": job, "stated_income": income,
        # Some honest applicants also ask for just under the limit, and some have thin files
        "requested_amount": (rng.randint(9_500, AUTO_APPROVAL_LIMIT - 10) if rng.random() < 0.06
                             else rng.choice([2_500, 5_000, 7_500, 10_000, 12_000, 15_000, 20_000, 25_000])),
        "credit_history_months": rng.randint(6, 23) if rng.random() < 0.12 else rng.randint(24, 360),
        "existing_debt": rng.randint(0, int(income * 0.4)),
        "device_id": device(), "ip_address": fake.ipv4_public(),
    }


def ring_app(app_id, branch, week, burst_start, shared, plan):
    """One fraud-ring application. `plan` says which shared identifiers it reuses."""
    name = fake.name()
    job = rng.choice(["Logistics Coordinator", "Operations Analyst", "Account Manager"])
    return {
        "app_id": app_id, "branch": branch, "week": week,
        "submitted_at": (burst_start + timedelta(minutes=rng.randint(0, 48 * 60))).isoformat(timespec="minutes"),
        "applicant_name": name,
        # Synthetic identities: similar ages, plausible but thin files
        "date_of_birth": fake.date_of_birth(minimum_age=24, maximum_age=34).isoformat(),
        "phone": rng.choice(shared["phones"]) if "phone" in plan else phone(),
        "email": email_for(name),
        "address": (f"{shared['address']}, Apt {rng.randint(1, 12)}" if "address" in plan
                    else f"{fake.street_address()}, Buffalo, NY 142{rng.randint(1, 26):02d}"),
        "employer": shared["employer"] if "employer" in plan else fake.company(),
        "job_title": job,
        "stated_income": rng.randint(68_000, 84_000),  # inflated, but not absurd
        "requested_amount": rng.randint(9_500, AUTO_APPROVAL_LIMIT - 10),  # just under the limit
        "credit_history_months": rng.randint(6, 20),
        "existing_debt": rng.randint(0, 3_000),
        "device_id": rng.choice(shared["devices"]) if "device" in plan else device(),
        "ip_address": fake.ipv4_public(),
    }


def ring_plans(n):
    """Each ring application reuses 1 or 2 identifiers, never all of them."""
    options = [("device",), ("phone",), ("address",), ("employer",),
               ("device", "employer"), ("phone", "address"), ("device", "phone")]
    return [rng.choice(options) for _ in range(n)]


def main():
    week1_start = datetime(2026, 11, 2, 8, 0)
    week2_start = datetime(2026, 11, 9, 8, 0)

    ring_week1 = {
        "devices": [device(), device()],
        "phones": [phone(), phone(), phone()],
        "address": "77 Tonawanda St, Buffalo, NY 14207",
        "employer": "Northgate Logistics Solutions LLC",  # cannot be verified
    }
    # Week 2: same ring, partly new identifiers
    ring_week2 = {
        "devices": [ring_week1["devices"][0], device()],
        "phones": [ring_week1["phones"][1], phone()],
        "address": "1290 Niagara St, Buffalo, NY 14213",
        "employer": ring_week1["employer"],
    }

    rows, labels = {"week1": [], "week2": []}, []
    counter = 1000

    def next_id():
        nonlocal counter
        counter += 1
        return f"APP-{counter}"

    for week, branch, start, ring, n_ring in [
        ("week1", "branch-a", week1_start, ring_week1, 18),
        ("week2", "branch-b", week2_start, ring_week2, 15),
    ]:
        for _ in range(N_LEGIT_PER_WEEK):
            app = legit_app(next_id(), branch, week, start)
            rows[week].append(app)
            # A few legitimate loans default for ordinary reasons (noise for the analyst)
            outcome = "default_unrelated" if rng.random() < 0.02 else "performing"
            labels.append({"app_id": app["app_id"], "is_fraud": 0, "ring_id": "", "outcome": outcome})

        burst_start = start + timedelta(days=rng.randint(1, 4))
        for plan in ring_plans(n_ring):
            app = ring_app(next_id(), branch, week, burst_start, ring, plan)
            rows[week].append(app)
            labels.append({
                "app_id": app["app_id"], "is_fraud": 1, "ring_id": "RING-NORTHGATE",
                # Week 1 ring loans are funded and charge off: that is how the analyst confirms the ring.
                "outcome": "first_payment_default" if week == "week1" else "not_yet_funded",
            })

        rows[week].sort(key=lambda r: r["submitted_at"])

    for week, branch in [("week1", "branch_a"), ("week2", "branch_b")]:
        path = OUT / f"{week}_{branch}.csv"
        with path.open("w", newline="") as f:
            writer = csv.DictWriter(f, fieldnames=FIELDS)
            writer.writeheader()
            writer.writerows(rows[week])
        print(f"Wrote {path.name}: {len(rows[week])} applications")

    with (OUT / "labels.csv").open("w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=["app_id", "is_fraud", "ring_id", "outcome"])
        writer.writeheader()
        writer.writerows(labels)
    n_fraud = sum(l["is_fraud"] for l in labels)
    print(f"Wrote labels.csv: {len(labels)} rows, {n_fraud} fraud-ring applications")


if __name__ == "__main__":
    main()
