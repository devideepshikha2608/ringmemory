"""Async wrapper around the Meko MCP server for RingMemory.

Usage:
    async with MekoClient() as meko:
        case = Case(meko, agent_id="ringmemory:investigator", title="APP-1042")
        await case.remember("branch-a", "Phone 7165550199 on APP-1042 and APP-1057 ...")
        hits = await case.context("consortium", "phone 7165550199")
"""

import json
import os
from contextlib import AsyncExitStack

from dotenv import load_dotenv
from mcp import ClientSession
from mcp.client.streamable_http import streamablehttp_client

load_dotenv()

# Short names used in code -> .env variable holding the datapack UUID
DATAPACK_ENV = {
    "branch-a": "MEKO_DP_BRANCH_A",
    "branch-b": "MEKO_DP_BRANCH_B",
    "consortium": "MEKO_DP_CONSORTIUM",
}


class MekoError(RuntimeError):
    pass


def _parse(result):
    """Turn an MCP tool result into Python data, raising on Meko errors."""
    raw = "\n".join(getattr(c, "text", "") or "" for c in result.content)
    if getattr(result, "isError", False):
        raise MekoError(raw)
    try:
        data = json.loads(raw)
    except (json.JSONDecodeError, TypeError):
        return raw
    if isinstance(data, dict) and data.get("error"):
        raise MekoError(f"{data['error']}: {data.get('detail', '')}")
    return data


def _first(data, *keys):
    """Return the first matching key from a dict (or a nested 'result' dict)."""
    if isinstance(data, dict):
        for k in keys:
            if data.get(k):
                return data[k]
        for nested in ("result", "data", "conversation"):
            if isinstance(data.get(nested), dict):
                found = _first(data[nested], *keys)
                if found:
                    return found
    return None


def collect_ids(obj):
    """Collect every memory id found anywhere in a Meko response."""
    ids = []
    if isinstance(obj, dict):
        if isinstance(obj.get("id"), str):
            ids.append(obj["id"])
        for v in obj.values():
            ids.extend(collect_ids(v))
    elif isinstance(obj, list):
        for v in obj:
            ids.extend(collect_ids(v))
    return list(dict.fromkeys(ids))


def datapack_id(name):
    env = DATAPACK_ENV[name]
    value = os.getenv(env)
    if not value:
        raise MekoError(f"{env} is not set in .env. Run: python scripts/setup_ids.py")
    return value


class MekoClient:
    """Holds one open MCP session to Meko."""

    def __init__(self, url=None, api_key=None):
        self.url = url or os.getenv("MEKO_MCP_URL", "https://mcp.mekodata.ai/mcp")
        key = (api_key or os.environ["MEKO_API_KEY"]).strip()
        self.headers = {"Authorization": f"Bearer {key}"}
        self._stack = None
        self.session = None
        self.calls = 0

    def resolve(self, name):
        return datapack_id(name)

    async def __aenter__(self):
        self._stack = AsyncExitStack()
        read, write, _ = await self._stack.enter_async_context(
            streamablehttp_client(self.url, headers=self.headers)
        )
        self.session = await self._stack.enter_async_context(ClientSession(read, write))
        await self.session.initialize()
        return self

    async def __aexit__(self, *exc):
        await self._stack.aclose()

    async def call(self, tool, **args):
        args = {k: v for k, v in args.items() if v is not None}
        self.calls += 1
        result = await self.session.call_tool(tool, args)
        return _parse(result)


class Case:
    """One fraud case (one application or one analyst review).

    Opens a Meko conversation in each datapack the case touches, the first
    time it is needed, so every memory write, search and decision for the
    case is grouped under one trace per datapack.
    """

    def __init__(self, meko, agent_id, title, metadata=None):
        self.meko = meko
        self.agent_id = agent_id
        self.title = title
        self.metadata = metadata or {}
        self._conversations = {}

    async def conversation(self, datapack):
        if datapack not in self._conversations:
            data = await self.meko.call(
                "conversation_create",
                datapack_id=self.meko.resolve(datapack),
                agent_id=self.agent_id,
                title=self.title,
                metadata=json.dumps(self.metadata),
            )
            conv_id = _first(data, "id", "conversation_id")
            if not conv_id:
                raise MekoError(f"conversation_create returned no id: {data}")
            self._conversations[datapack] = conv_id
        return self._conversations[datapack]

    # ---- writing -----------------------------------------------------

    async def remember(self, datapack, text, metadata=None):
        """Save an observation as a private memory (memory_add)."""
        return await self.meko.call(
            "memory_add",
            text=text,
            conversation_id=await self.conversation(datapack),
            agent_id=self.agent_id,
            datapack_id=self.meko.resolve(datapack),
            metadata=json.dumps(metadata) if metadata else None,
        )

    async def log_turn(self, datapack, input, output, reasoning=None, plan=None, metadata=None):
        """Record a decision as a conversation turn, shown as a trace in Meko."""
        return await self.meko.call(
            "conversation_add_message",
            conversation_id=await self.conversation(datapack),
            input=input,
            output=output,
            agent_id=self.agent_id,
            reasoning=reasoning,
            plan=plan,
            metadata=json.dumps(metadata) if metadata else None,
            datapack_id=self.meko.resolve(datapack),
        )

    async def promote(self, datapack, memory_ids):
        """Move memories into the datapack's shared knowledge. One-way: cannot be undone."""
        return await self.meko.call(
            "memory_promote",
            conversation_id=await self.conversation(datapack),
            memory_ids=list(memory_ids),
            agent_id=self.agent_id,
            datapack_id=self.meko.resolve(datapack),
        )

    async def track_tokens(self, datapack, name, input_tokens, output_tokens, model=None, message_id=None):
        return await self.meko.call(
            "track_token_usage",
            conversation_id=await self.conversation(datapack),
            name=name,
            input_tokens=input_tokens,
            output_tokens=output_tokens,
            model=model,
            message_id=message_id,
            datapack_id=self.meko.resolve(datapack),
        )

    # ---- reading -----------------------------------------------------

    async def context(self, datapack, query, source="auto", limit=10, prompt=None):
        """One search across memory, knowledge base and past conversations (context_search).

        source: "auto", "memory", "knowledge_base" or "conversation".
        """
        return await self.meko.call(
            "context_search",
            query=query,
            conversation_id=await self.conversation(datapack),
            agent_id=self.agent_id,
            datapack_id=self.meko.resolve(datapack),
            limit=limit,
            force_source=source,
            prompt=prompt,
        )

    async def search_memory(self, datapack, query, limit=10):
        """Memory-only search with Meko's relevance floor (memory_search)."""
        return await self.meko.call(
            "memory_search",
            query=query,
            conversation_id=await self.conversation(datapack),
            agent_id=self.agent_id,
            datapack_id=self.meko.resolve(datapack),
            limit=limit,
        )

    async def search_knowledge(self, datapack, query, limit=5):
        return await self.meko.call(
            "knowledgebase_search",
            query=query,
            conversation_id=await self.conversation(datapack),
            datapack_id=self.meko.resolve(datapack),
            agent_id=self.agent_id,
            limit=limit,
        )

    async def list_memories(self, datapack, promoted=False, page=1, page_size=100):
        return await self.meko.call(
            "memory_get_all",
            conversation_id=await self.conversation(datapack),
            agent_id=self.agent_id,
            datapack_id=self.meko.resolve(datapack),
            promoted=promoted,
            page=page,
            page_size=page_size,
        )

    async def describe(self, datapack):
        """Counts shown on the datapack page: memories, collective memories, KB files."""
        return await self.meko.call(
            "datapack_describe",
            datapack_id=self.meko.resolve(datapack),
            include_status=True,
            conversation_id=await self.conversation(datapack),
        )
