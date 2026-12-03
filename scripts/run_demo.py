"""RingMemory demo: the same two weeks, run cold (no memory) and warm (Meko memory).

  python scripts/run_demo.py                 # offline engine, no Meko key needed
  python scripts/run_demo.py --engine live   # real Meko (asks you to confirm the ring)
  python scripts/run_demo.py --engine live --yes --verbose

Week 1: branch A sees a fraud ring for the first time.
Between weeks: an analyst confirms the ring from loan outcomes (warm run only)
and promotes it to the consortium datapack.
Week 2: the ring tries branch B with partly new identifiers.

Writes results/results.md and results/results.json.
"""

import argparse
import asyncio
import csv
import json
import sys
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from agents.analyst import analyst_review  # noqa: E402
from agents.shift import Shift  # noqa: E402
from meko import MekoClient  # noqa: E402
from meko.local import LocalMeko  # noqa: E402

DATA = ROOT / "data"


def load(name):
    with (DATA / name).open() as f:
        return list(csv.DictReader(f))


KEEP = ["app_id", "applicant_name", "submitted_at", "requested_amount", "credit_history_months",
        "stated_income", "employer", "phone", "email", "device_id", "address"]


def records(apps, decisions, labels):
    return [{**{k: a[k] for k in KEEP}, **decisions[a["app_id"]],
             "is_fraud": labels[a["app_id"]]["is_fraud"] == "1"} for a in apps]


def metrics(apps, decisions, labels):
    ring = [a for a in apps if labels[a["app_id"]]["is_fraud"] == "1"]
    legit = [a for a in apps if labels[a["app_id"]]["is_fraud"] == "0"]
    stopped = [a for a in ring if decisions[a["app_id"]]["decision"] != "APPROVE"]
    return {
        "applications": len(apps),
        "ring_applications": len(ring),
        "ring_stopped": len(stopped),
        "ring_dollars_funded": sum(int(a["requested_amount"]) for a in ring
                                   if decisions[a["app_id"]]["decision"] == "APPROVE"),
        "legit_sent_to_fraud_review": sum(1 for a in legit if decisions[a["app_id"]]["kind"] == "fraud"),
    }


async def run_mode(mode, meko, weeks, labels, run_id, args):
    warm = mode == "warm"
    print(f"\n=== {mode.upper()} run ({'Meko memory on' if warm else 'no memory'}) ===")
    out = {}

    print("Week 1, branch-a")
    shift1 = Shift(meko, "branch-a", "week1", run_id, use_memory=warm, verbose=args.verbose)
    d1 = await shift1.run(weeks["week1"])
    out["week1"] = metrics(weeks["week1"], d1, labels)
    detail = {"week1": records(weeks["week1"], d1, labels)}

    if warm:
        outcomes = {k: v["outcome"] for k, v in labels.items()}
        out["analyst"] = await analyst_review(meko, weeks["week1"], d1, outcomes, run_id, auto_yes=args.yes)

    print("Week 2, branch-b")
    shift2 = Shift(meko, "branch-b", "week2", run_id, use_memory=warm, verbose=args.verbose)
    d2 = await shift2.run(weeks["week2"])
    out["week2"] = metrics(weeks["week2"], d2, labels)
    detail["week2"] = records(weeks["week2"], d2, labels)
    detail["observations"] = {"branch-a": shift1.observations, "branch-b": shift2.observations}
    detail["rules"] = {**shift1.rule_cache, **shift2.rule_cache}

    out["llm_tokens"] = shift1.llm_tokens + shift2.llm_tokens
    return out, detail


def table(results):
    rows = [
        ("Ring applications stopped, week 1 (branch A)", lambda r: f"{r['week1']['ring_stopped']}/{r['week1']['ring_applications']}"),
        ("Ring applications stopped, week 2 (branch B)", lambda r: f"{r['week2']['ring_stopped']}/{r['week2']['ring_applications']}"),
        ("Ring money funded, week 2", lambda r: f"${r['week2']['ring_dollars_funded']:,}"),
        ("Honest applicants sent to fraud review, week 2", lambda r: f"{r['week2']['legit_sent_to_fraud_review']}/{r['week2']['applications'] - r['week2']['ring_applications']}"),
        ("Meko calls", lambda r: str(r.get("meko_calls", 0))),
        ("LLM tokens (explanations only)", lambda r: str(r.get("llm_tokens", 0))),
    ]
    lines = ["| | Cold (no memory) | Warm (Meko memory) |", "|---|---|---|"]
    for label, fn in rows:
        lines.append(f"| {label} | {fn(results['cold'])} | {fn(results['warm'])} |")
    return "\n".join(lines)


async def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--engine", choices=["local", "live"], default="local")
    parser.add_argument("--yes", action="store_true", help="confirm the analyst step automatically")
    parser.add_argument("--verbose", action="store_true", help="print every fraud review")
    args = parser.parse_args()

    labels = {row["app_id"]: row for row in load("labels.csv")}
    weeks = {"week1": load("week1_branch_a.csv"), "week2": load("week2_branch_b.csv")}
    run_id = datetime.now().strftime("%Y%m%d-%H%M%S")
    print(f"Run {run_id}, engine: {args.engine}")

    results, details = {}, {}
    results["cold"], details["cold"] = await run_mode("cold", None, weeks, labels, run_id, args)
    meko = LocalMeko() if args.engine == "local" else MekoClient()
    async with meko:
        results["warm"], details["warm"] = await run_mode("warm", meko, weeks, labels, run_id, args)
        results["warm"]["meko_calls"] = meko.calls

    out_dir = ROOT / "results"
    out_dir.mkdir(exist_ok=True)
    md = f"# RingMemory results\n\nRun `{run_id}`, engine `{args.engine}`\n\n{table(results)}\n"
    (out_dir / "results.md").write_text(md)
    (out_dir / "results.json").write_text(json.dumps({"run_id": run_id, "engine": args.engine, **results},
                                                     indent=2, default=str))
    (out_dir / "run_detail.json").write_text(json.dumps(
        {"run_id": run_id, "engine": args.engine, "results": results, "details": details}, default=str))
    print("\n" + table(results))
    print(f"\nSaved results/results.md, results.json and run_detail.json (for the dashboard)")


if __name__ == "__main__":
    asyncio.run(main())
