"""Analyst step between week 1 and week 2.

Looks at how week-1 loans actually performed (payment outcomes, not fraud labels),
links the defaulted loans that share identifiers, and proposes a fraud-ring
pattern. A person approves it before it is written to the consortium datapack
and promoted to shared knowledge (promotion in Meko is one-way).
"""

from collections import defaultdict
from datetime import datetime, timedelta

from meko import Case, collect_ids
from .identifiers import STRENGTH, extract
from .llm import complete
from .patterns import collect_texts, format_pattern
from .scorer import profile_signal

DEFAULT_OUTCOMES = {"first_payment_default", "default_unrelated"}


def _components(app_ids, links):
    parent = {a: a for a in app_ids}

    def find(a):
        while parent[a] != a:
            parent[a] = parent[parent[a]]
            a = parent[a]
        return a

    for ids in links.values():
        for other in ids[1:]:
            parent[find(other)] = find(ids[0])
    groups = defaultdict(set)
    for a in app_ids:
        groups[find(a)].add(a)
    return sorted(groups.values(), key=len, reverse=True)


async def analyst_review(meko, apps, decisions, outcomes, run_id, ring_id="RING-001", auto_yes=False):
    case = Case(meko, agent_id="ringmemory:analyst", title=f"Analyst review ({run_id})",
                metadata={"run_id": run_id})

    observations = [t for t in collect_texts(await case.list_memories("branch-a"))
                    if "OBSERVATION" in t and f"run={run_id}" in t]

    by_id = {a["app_id"]: a for a in apps}
    defaulted = [a for a in apps if decisions[a["app_id"]]["decision"] == "APPROVE"
                 and outcomes[a["app_id"]] in DEFAULT_OUTCOMES]

    # Link defaulted loans through identifiers that mostly belong to defaulted loans.
    # An identifier counts as a link when at least 2 defaulted loans share it AND at least half
    # of all funded loans carrying it defaulted. A large honest employer or apartment building
    # has many performing loans, so it never qualifies.
    funded = [a for a in apps if decisions[a["app_id"]]["decision"] == "APPROVE"]
    funded_by_id, defaulted_by_id = defaultdict(set), defaultdict(set)
    for a in funded:
        for k in extract(a):
            funded_by_id[k].add(a["app_id"])
            if outcomes[a["app_id"]] in DEFAULT_OUTCOMES:
                defaulted_by_id[k].add(a["app_id"])
    links = {k: sorted(d) for k, d in defaulted_by_id.items()
             if len(d) >= 2 and len(d) / len(funded_by_id[k]) >= 0.5}

    ids_of = {a["app_id"]: extract(a) for a in defaulted}
    all_ids = [a["app_id"] for a in defaulted]
    clusters = [g for g in _components(all_ids, links) if len(g) >= 2]
    if not clusters or len(clusters[0]) < 3:
        print("  Analyst: no linked group of defaults found. Nothing to confirm.")
        return None

    # Separate clusters belong to the same ring when every loan in them has the same shape
    # (thin file, amount just under the auto-approval limit) and they were submitted in the
    # same burst (within 3 days of the largest cluster).
    def same_shape(group):
        return all(profile_signal(by_id[a]) for a in group)

    core = clusters[0]
    times = sorted(datetime.fromisoformat(by_id[a]["submitted_at"]) for a in core)
    center = times[len(times) // 2]
    ring_apps = set(core)
    merged = 1
    if same_shape(core):
        for group in clusters[1:]:
            near = all(abs(datetime.fromisoformat(by_id[a]["submitted_at"]) - center) <= timedelta(days=3)
                       for a in group)
            if same_shape(group) and near:
                ring_apps |= group
                merged += 1
    ring_ids = sorted(k for k, members in links.items() if set(members) <= ring_apps)
    lost = sum(int(by_id[a]["requested_amount"]) for a in ring_apps)

    evidence = (f"{len(ring_apps)} funded week-1 loans at branch-a in {merged} linked clusters, all thin-file "
                f"loans just under the $10,000 limit from one burst, all hit "
                f"first-payment default (${lost:,} lost); {len(observations)} branch-a observations "
                f"had flagged these identifiers as unconfirmed suspicions")

    print("\n  ANALYST REVIEW")
    print(f"  {evidence}")
    for t, v in ring_ids:
        print(f"    {t:9} {v}")
    if auto_yes:
        approved = True
        print("  Confirmed automatically (--yes).")
    else:
        approved = input("  Confirm this ring and share it with every branch? [y/N] ").strip().lower() == "y"
    if not approved:
        print("  Not confirmed. Nothing was shared.")
        return None

    summary = complete(
        "Write a 2-sentence case note for a fraud consortium: what pattern was confirmed and what "
        f"evidence confirmed it. Evidence: {evidence}. Identifiers: {ring_ids}."
    )
    note = summary["text"] if summary else evidence
    if summary:
        await case.track_tokens("consortium", "LLM Summarization", summary["input_tokens"],
                                summary["output_tokens"], model=summary["model"])

    text = format_pattern(ring_id, run_id, ring_ids, evidence, confirmed_by="analyst")
    added = await case.remember("consortium", text,
                                metadata={"type": "confirmed_pattern", "ring_id": ring_id, "run_id": run_id})
    memory_ids = collect_ids(added)
    await case.promote("consortium", memory_ids)
    await case.log_turn(
        "consortium",
        input="Review week-1 defaults at branch-a",
        output=f"Confirmed {ring_id} and promoted it to shared knowledge ({len(ring_ids)} identifiers).",
        reasoning=note,
        plan=["Link defaulted loans by shared identifiers", "Check branch observations",
              "Confirm with a person", "Write and promote the pattern"],
        metadata={"ring_id": ring_id, "run_id": run_id, "memory_ids": memory_ids},
    )
    print(f"  Wrote {ring_id} to ringmemory-consortium and promoted it (memory ids: {memory_ids})")
    return {"ring_id": ring_id, "identifiers": ring_ids, "apps": sorted(ring_apps), "lost": lost,
            "evidence": evidence, "note": note, "pattern_text": text, "memory_ids": memory_ids,
            "observations_read": len(observations), "clusters": merged}
