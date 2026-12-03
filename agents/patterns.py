"""Write and read confirmed fraud-ring patterns in Meko.

A confirmed pattern is stored as one memory with a fixed, parseable format, e.g.

  CONFIRMED RING RING-001 | run=20261203-1102 | device=dev-1a2b; phone=7162180832;
  employer=northgate logistics solutions llc | evidence: ... | confirmed_by=analyst

Agents match identifiers exactly in Python (Meko's search is semantic, so it is
not used for exact string matching); Meko stores, shares and traces the patterns.
"""

import re

PATTERN_RE = re.compile(r"CONFIRMED RING (\S+)")
RUN_RE = re.compile(r"run=(\S+)")
PAIR_RE = re.compile(r"\b(device|phone|email|address|employer)=([^;|]+)")
TEXT_KEYS = ("memory", "text", "content", "chunk_text")


def format_pattern(ring_id, run_id, identifiers, evidence, confirmed_by):
    pairs = "; ".join(f"{t}={v}" for t, v in identifiers)
    return (f"CONFIRMED RING {ring_id} | run={run_id} | {pairs} | evidence: {evidence} "
            f"| confirmed_by={confirmed_by}")


def collect_texts(obj):
    texts = []
    if isinstance(obj, dict):
        for k, v in obj.items():
            if k in TEXT_KEYS and isinstance(v, str):
                texts.append(v)
            elif isinstance(v, (dict, list)):
                texts.extend(collect_texts(v))
    elif isinstance(obj, list):
        for v in obj:
            texts.extend(collect_texts(v))
    elif isinstance(obj, str):
        texts.append(obj)
    return texts


def all_strings(obj):
    """Every string anywhere in a response, whatever the field is called.
    Used for pattern loading: only text containing 'CONFIRMED RING' is parsed, so
    picking up ids or other fields is harmless, and it does not depend on how
    Meko names the text field of promoted memories."""
    if isinstance(obj, str):
        return [obj]
    if isinstance(obj, dict):
        return [s for v in obj.values() for s in all_strings(v)]
    if isinstance(obj, list):
        return [s for v in obj for s in all_strings(v)]
    return []


def parse_patterns(texts, run_id=None):
    """Return {(type, value): ring_id} from pattern texts, optionally only one run's."""
    index = {}
    for text in texts:
        m = PATTERN_RE.search(text)
        if not m:
            continue
        run = RUN_RE.search(text)
        if run_id and (not run or run.group(1) != run_id):
            continue
        for t, v in PAIR_RE.findall(text):
            index[(t, v.strip())] = m.group(1)
    return index


async def load_patterns(case, run_id):
    """Read confirmed patterns from the consortium datapack (promoted first).

    Uses memory listing, not search: an empty result simply means no ring has been
    confirmed yet, and it does not count as a weak search in Meko's Self-learning log.
    """
    texts = []
    for promoted in (True, False):
        texts += all_strings(await case.list_memories("consortium", promoted=promoted))
        index = parse_patterns(texts, run_id)
        if index:
            return index
    return {}
