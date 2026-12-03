"""End-to-end check of meko/client.py against your real datapacks.

Run from the ringmemory folder:  python scripts/client_test.py
Writes ONE clearly labelled test memory to ringmemory-branch-a. Nothing is promoted.
"""

import asyncio
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from meko import Case, MekoClient, MekoError  # noqa: E402


def brief(obj, n=400):
    text = obj if isinstance(obj, str) else json.dumps(obj, default=str)
    return text if len(text) <= n else text[:n] + " ..."


async def step(label, coro):
    try:
        result = await coro
        print(f"PASS  {label}\n      {brief(result)}\n")
        return result
    except MekoError as e:
        print(f"FAIL  {label}\n      {e}\n")
    except Exception as e:  # show anything unexpected without stopping the test
        print(f"FAIL  {label}\n      {type(e).__name__}: {e}\n")


async def main():
    async with MekoClient() as meko:
        case = Case(meko, agent_id="ringmemory:smoke-test", title="Client smoke test",
                    metadata={"test": True})

        for dp in ("branch-a", "branch-b", "consortium"):
            await step(f"describe {dp}", case.describe(dp))

        await step(
            "memory_add to branch-a",
            case.remember(
                "branch-a",
                "SMOKE TEST observation: phone 7165550100 appeared on applications "
                "APP-T1 and APP-T2 under two different applicant names.",
                metadata={"type": "observation", "test": True},
            ),
        )

        await asyncio.sleep(5)  # give Meko a moment to index the new memory

        await step("memory_search branch-a for the test phone",
                   case.search_memory("branch-a", "phone 7165550100"))

        await step(
            "context_search consortium knowledge base (fraud playbook)",
            case.context("consortium",
                         "What should happen when an application matches a confirmed fraud pattern?",
                         source="knowledge_base", limit=3),
        )

        await step(
            "log a decision turn in branch-a",
            case.log_turn(
                "branch-a",
                input="Smoke test application APP-T1",
                output="Decision: REVIEW (test only)",
                reasoning="Phone number shared with another application under a different name.",
                plan=["Search memory for shared identifiers", "Apply review policy rule 2"],
            ),
        )


if __name__ == "__main__":
    asyncio.run(main())
