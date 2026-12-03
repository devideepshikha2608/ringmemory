"""Find the UUIDs of the three RingMemory datapacks and save them to .env.

Run once from the ringmemory folder:  python scripts/setup_ids.py
"""

import asyncio
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from meko.client import DATAPACK_ENV, MekoClient, MekoError, _first  # noqa: E402

NAMES = {
    "ringmemory-branch-a": DATAPACK_ENV["branch-a"],
    "ringmemory-branch-b": DATAPACK_ENV["branch-b"],
    "ringmemory-consortium": DATAPACK_ENV["consortium"],
}
ENV_PATH = Path(__file__).resolve().parent.parent / ".env"


def find_datapacks(obj, found=None):
    """Collect {name: id} from any nested shape of datapack_list output."""
    found = {} if found is None else found
    if isinstance(obj, dict):
        name = obj.get("name") or obj.get("datapack_name")
        dp_id = obj.get("id") or obj.get("datapack_id") or obj.get("uuid")
        if isinstance(name, str) and isinstance(dp_id, str):
            found[name] = dp_id
        for v in obj.values():
            find_datapacks(v, found)
    elif isinstance(obj, list):
        for v in obj:
            find_datapacks(v, found)
    return found


def write_env(values):
    lines = ENV_PATH.read_text().splitlines() if ENV_PATH.exists() else []
    lines = [l for l in lines if l.split("=", 1)[0] not in values]
    lines += [f"{k}={v}" for k, v in values.items()]
    ENV_PATH.write_text("\n".join(lines) + "\n")


async def main():
    async with MekoClient() as meko:
        # Meko needs a conversation for most calls. This one goes in your
        # default datapack, so nothing is written to the RingMemory datapacks.
        conv = await meko.call("conversation_create", title="RingMemory setup", agent_id="ringmemory:setup")
        conv_id = _first(conv, "id", "conversation_id")
        data = await meko.call("datapack_list", conversation_id=conv_id or "", query="ringmemory")

    found = find_datapacks(data)
    values = {env: found[name] for name, env in NAMES.items() if name in found}
    missing = [name for name in NAMES if name not in found]

    if values:
        write_env(values)
        for env, dp_id in values.items():
            print(f"Saved {env}={dp_id}")
    if missing:
        print("\nCould not find:", ", ".join(missing))
        print("Check the exact datapack names in Meko. Raw response:")
        print(json.dumps(data, indent=2)[:3000])
    else:
        print("\nAll three datapack IDs saved to .env")


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except MekoError as e:
        print(f"Meko error: {e}")
