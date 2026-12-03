"""Offline stand-in for Meko, with the same tool names and response shapes.

Lets the demo run without a Meko key (for tests, and for judges trying the repo).
Search is simple keyword overlap, not Meko's hybrid search. Use the live engine
for real results.
"""

import json
import re
import uuid
from pathlib import Path

KB_DIR = Path(__file__).resolve().parent.parent / "knowledge"


def _words(text):
    return set(re.findall(r"[a-z0-9\-]+", text.lower()))


class LocalMeko:
    def __init__(self):
        self.calls = 0
        self.memories = {}
        self.promoted = {}
        self.kb = {"consortium": self._load_kb()}

    async def __aenter__(self):
        return self

    async def __aexit__(self, *exc):
        return None

    def resolve(self, name):
        return name

    @staticmethod
    def _load_kb():
        chunks = []
        for path in sorted(KB_DIR.glob("*.md")):
            for section in re.split(r"\n(?=## )", path.read_text()):
                section = section.strip()
                heading = section.splitlines()[0].lstrip("# ")
                chunks.append({"id": str(uuid.uuid4()),
                               "chunk_text": f"Section: {path.stem} > {heading}\n\n{section}"})
        return chunks

    def _rank(self, query, rows, key, limit):
        q = _words(query)
        scored = [(len(q & _words(r[key])), r) for r in rows]
        scored = [x for x in scored if x[0] > 0]
        scored.sort(key=lambda x: -x[0])
        return [r for _, r in scored[:limit]]

    async def call(self, tool, **a):
        self.calls += 1
        dp = a.get("datapack_id") or "default"
        limit = a.get("limit", 10)

        if tool == "conversation_create":
            return {"id": uuid.uuid4().hex}
        if tool == "conversation_add_message":
            return {"status": "accepted", "message_id": uuid.uuid4().hex,
                    "conversation_id": a["conversation_id"]}
        if tool == "track_token_usage":
            return {"status": "recorded"}
        if tool == "memory_add":
            row = {"id": str(uuid.uuid4()), "memory": a["text"],
                   "metadata": json.loads(a["metadata"]) if a.get("metadata") else {}}
            self.memories.setdefault(dp, []).append(row)
            return {"results": [{**row, "event": "ADD"}]}
        if tool == "memory_get_all":
            rows = (self.promoted if a.get("promoted") else self.memories).get(dp, [])
            return {"results": rows, "total": len(rows), "total_pages": 1}
        if tool == "memory_promote":
            ids = set(a["memory_ids"])
            rows = self.memories.get(dp, [])
            moved = [r for r in rows if r["id"] in ids]
            self.memories[dp] = [r for r in rows if r["id"] not in ids]
            self.promoted.setdefault(dp, []).extend(moved)
            return {"promoted": [r["id"] for r in moved]}
        if tool in ("memory_search", "knowledgebase_search", "context_search"):
            mem = self._rank(a["query"], self.memories.get(dp, []) + self.promoted.get(dp, []), "memory", limit)
            kb = self._rank(a["query"], self.kb.get(dp, []), "chunk_text", limit)
            if tool == "memory_search":
                return {"results": mem}
            if tool == "knowledgebase_search":
                return {"results": kb}
            src = a.get("force_source", "auto")
            return {"results": {
                "memory": mem if src in ("auto", "memory") else [],
                "knowledge_base": kb if src in ("auto", "knowledge_base") else [],
                "conversation": [],
            }}
        if tool == "datapack_describe":
            return {"datapack_name": dp,
                    "memory_count": len(self.memories.get(dp, [])),
                    "collective_memory_count": len(self.promoted.get(dp, [])),
                    "knowledge_base_file_count": len(list(KB_DIR.glob("*.md"))) if dp == "consortium" else 0}
        raise ValueError(f"LocalMeko does not implement {tool}")
