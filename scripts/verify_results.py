"""Independent checks of a RingMemory run.

  python scripts/verify_results.py            # checks results/run_detail.json
  python scripts/verify_results.py --live     # also checks the pattern really is in Meko

Recomputes every headline number straight from data/labels.csv and the saved
decisions, instead of trusting the numbers the demo printed, and checks that the
agents never read the ground-truth labels.
"""

import argparse
import asyncio
import csv
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from agents.identifiers import extract  # noqa: E402

results = []


def check(name, ok, detail=""):
    results.append(ok)
    print(f"{'PASS' if ok else 'FAIL'}  {name}" + (f"\n      {detail}" if detail and not ok else ""))


def main_checks():
    labels = {r["app_id"]: r for r in csv.DictReader((ROOT / "data" / "labels.csv").open())}
    run = json.loads((ROOT / "results" / "run_detail.json").read_text())
    R, D = run["results"], run["details"]
    print(f"Checking run {run['run_id']} (engine: {run['engine']})\n")

    # 1. The agents never read the answers
    leaks = []
    for path in (ROOT / "agents").glob("*.py"):
        text = path.read_text()
        for word in ("is_fraud", "labels.csv", "RING-NORTHGATE"):
            if word in text:
                leaks.append(f"{path.name} mentions {word}")
    check("Agents never read ground-truth labels", not leaks, "; ".join(leaks))

    # 2. Both runs saw exactly the same applications
    for week in ("week1", "week2"):
        cold_ids = [r["app_id"] for r in D["cold"][week]]
        warm_ids = [r["app_id"] for r in D["warm"][week]]
        check(f"Cold and warm saw the same {len(cold_ids)} applications in {week}", cold_ids == warm_ids)

    # 3. Recompute the headline numbers from labels + decisions
    for mode in ("cold", "warm"):
        for week in ("week1", "week2"):
            rows = D[mode][week]
            ring = [r for r in rows if labels[r["app_id"]]["is_fraud"] == "1"]
            honest = [r for r in rows if labels[r["app_id"]]["is_fraud"] == "0"]
            stopped = sum(r["decision"] != "APPROVE" for r in ring)
            funded = sum(int(r["requested_amount"]) for r in ring if r["decision"] == "APPROVE")
            flagged = sum(r["kind"] == "fraud" for r in honest)
            m = R[mode][week]
            ok = (stopped, funded, flagged, len(ring)) == (
                m["ring_stopped"], m["ring_dollars_funded"], m["legit_sent_to_fraud_review"], m["ring_applications"])
            check(f"{mode} {week}: {stopped}/{len(ring)} stopped, ${funded:,} funded, {flagged} honest flagged",
                  ok, "" if ok else f"demo reported {m}")

    # 4. Memory is the only difference: credit decisions are identical in both runs
    diffs = [c["app_id"] for c, w in zip(D["cold"]["week2"], D["warm"]["week2"])
             if c["kind"] == "credit" and w["kind"] != "fraud" and c["decision"] != w["decision"]]
    check("Credit decisions are identical with and without memory", not diffs, f"differ: {diffs[:5]}")

    # 5. The analyst confirmed only real ring members, using identifiers only the ring used
    analyst = R["warm"].get("analyst")
    if analyst:
        wrong = [a for a in analyst["apps"] if labels[a]["is_fraud"] != "1"]
        check(f"Analyst's {len(analyst['apps'])} confirmed loans are all real ring members", not wrong,
              f"honest loans included: {wrong}")
        confirmed = {tuple(x) for x in analyst["identifiers"]}
        honest_hits = [r["app_id"] for r in D["warm"]["week1"]
                       if labels[r["app_id"]]["is_fraud"] == "0" and confirmed & set(extract(r))]
        check("No honest week-1 applicant carries any confirmed identifier", not honest_hits,
              f"honest applicants with a confirmed identifier: {honest_hits[:5]}")
    else:
        check("Analyst confirmed a ring", False, "no analyst result in this run")

    # 6. Every fraud review cites evidence that is really on that application
    bad = []
    for r in D["warm"]["week2"]:
        if r["kind"] != "fraud":
            continue
        values = {v for _, v in extract(r)}
        cited = [m.group(2).strip() for reason in r["reasons"]
                 for m in [re.match(r"(device|phone|email|address|employer) (.+?) (matches|shared)", reason)] if m]
        if not cited or not all(v in values for v in cited):
            bad.append(r["app_id"])
    check("Every week-2 fraud review cites an identifier actually on that application", not bad, f"{bad}")

    # 7. Each policy text is real playbook text, not an id
    uuid = re.compile(r"^[0-9a-f-]{32,36}$")
    rules = D["warm"]["rules"]
    check(f"{len(rules)} policy rules cited are real playbook text",
          rules and not any(uuid.match(v.strip()) for v in rules.values()))
    return run


async def live_check(run):
    from meko import Case, MekoClient
    from agents.patterns import all_strings, parse_patterns
    async with MekoClient() as meko:
        case = Case(meko, agent_id="ringmemory:verify", title=f"Verify run {run['run_id']}")
        promoted = all_strings(await case.list_memories("consortium", promoted=True))
        regular = all_strings(await case.list_memories("consortium", promoted=False))
    in_promoted = parse_patterns(promoted, run["run_id"])
    in_regular = parse_patterns(regular, run["run_id"])
    check(f"Meko holds the confirmed pattern for run {run['run_id']} as promoted shared knowledge",
          bool(in_promoted), f"promoted: {len(in_promoted)} identifiers; still private: {len(in_regular)}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--live", action="store_true", help="also check the pattern in Meko")
    args = parser.parse_args()
    run = main_checks()
    if args.live:
        if run["engine"] != "live":
            check("Live check", False, "this run used the offline engine; run with --engine live first")
        else:
            asyncio.run(live_check(run))
    print(f"\n{sum(results)}/{len(results)} checks passed")
    sys.exit(0 if all(results) else 1)
