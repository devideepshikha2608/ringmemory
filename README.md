# RingMemory

**Fraud-analyst agents that remember loan-application fraud rings, so a ring confirmed at one branch is caught at every branch.**

Built on [Meko](https://mekodata.ai) for **ContextCon: Remember Everything** (HackerEarth × YugabyteDB), Theme 3: *Remember the Attacker*.

## The problem

Fraud rings send many loan applications that each look normal. The link between them (a shared device, phone number, address or fake employer) only shows up across applications, and often only after the loans default. By then the ring has moved on to another branch, where the agents start from zero again.

RingMemory gives every branch a shared memory of confirmed rings. A branch keeps its own unconfirmed suspicions privately. When a human analyst confirms a ring, the pattern is promoted to a shared consortium datapack in Meko, and every branch's agents check it before approving a loan.

## Results

The same two weeks of synthetic applications, run twice: once with no memory (cold) and once with Meko memory (warm). Live run on Meko, December 3, 2026.

| | Cold (no memory) | Warm (Meko memory) |
|---|---|---|
| Ring applications stopped, week 1 (branch A) | 0/18 | 0/18 |
| Ring applications stopped, week 2 (branch B) | 0/15 | **12/15** |
| Ring money funded, week 2 | $146,332 | **$29,420** |
| Honest applicants sent to fraud review, week 2 | 0/480 | **0/480** |
| Meko calls for the whole run | 0 | 39 |

Week 1 is identical in both runs: nobody knows about the ring yet, so all 18 ring loans are funded and default. Between the weeks the analyst links the 18 defaults (and no honest loans), and promotes the confirmed pattern. In week 2 the ring tries branch B with new names and addresses, and the warm agents stop 12 of 15 applications.

Three of the 12 were caught through a device the ring had **never used before**: branch B's agents saw it on an application already under review and linked the others to it.

From Meko's consortium dashboard after the runs: **89% context saved** (about 1.8K tokens sent per query against a 16.6K baseline).

## How it works

```mermaid
flowchart LR
    subgraph A[Branch A]
      A1[Intake] --> A2[Investigate] --> A3[Score] --> A4[Decide]
    end
    A4 -- private observations --> MA[(ringmemory-branch-a)]
    A4 -- decision traces --> MA
    MA --> AN[Analyst + human approval]
    AN -- memory_add + memory_promote --> C[(ringmemory-consortium<br/>confirmed rings + fraud playbook)]
    C -- confirmed patterns + playbook rules --> B2
    subgraph B[Branch B]
      B1[Intake] --> B2[Investigate] --> B3[Score] --> B4[Decide]
    end
    B4 -- decision traces --> MB[(ringmemory-branch-b)]
```

Each application runs through a LangGraph pipeline:

1. **Intake** normalizes identifiers (device, phone, email, address, employer).
2. **Investigate** matches them exactly against confirmed patterns from the consortium datapack, and against identifiers from applications already under review in the same shift.
3. **Score** runs a credit scorecard (a transparent stand-in; any model with the same interface can replace it).
4. **Decide** applies the review policy, cites the matching rule from the knowledge base, and logs the decision as a trace.

Between weeks, the **analyst** links defaulted loans that share identifiers, using payment outcomes only (never fraud labels). An identifier counts as a link only when at least two defaulted loans share it and at least half of all funded loans carrying it defaulted, so a large honest employer never qualifies. A person approves the ring before it is shared, because promotion in Meko is one-way.

### Design rules

- **Memory never declines anyone.** A match sends the application to human review. Declines come only from the credit score.
- **Only confirmed patterns are shared.** Branch agents write suspicions as private memory. Only a human-confirmed ring reaches the consortium.
- **Exact matching in code, context in Meko.** Meko's search is semantic: in testing, an exact phone number only scored 0.24 against a 0.2 floor. So identifiers are matched exactly in Python, while Meko stores, shares and traces the patterns and serves the policy text.
- **No protected attributes** are used as identifiers or features.

## How Meko is used

| Meko feature | Tool | Where |
|---|---|---|
| Datapacks per branch plus a shared consortium, filed in a project | datapacks, projects | `RingMemory/branches`, `RingMemory/shared` |
| Private memory: unconfirmed observations | `memory_add` | `agents/shift.py` |
| Confirmed ring written and promoted to shared knowledge | `memory_add`, `memory_promote` | `agents/analyst.py` |
| Branches read confirmed rings | `memory_get_all` (promoted) | `agents/patterns.py` |
| Policy lookup from the fraud playbook | `context_search` (knowledge base) | `agents/shift.py` |
| Decision traces with reasoning and plan | `conversation_create`, `conversation_add_message` | `agents/shift.py`, `agents/analyst.py` |
| Token tracking for LLM explanations | `track_token_usage` | `agents/shift.py` |
| Fraud playbook (4 documents) | knowledge base | `knowledge/` |

### Self-learning: fixing weak searches

Meko's Self-learning tab showed that the agents' first playbook searches were weak: **0 of 6 found a strong match** (average relevance 0.55). The queries were short fragments, and the playbook answered several rules in one section.

The fix: the agents now ask full questions, and a new knowledge file (`knowledge/04_decision_rules.md`) answers each question in its own section. After re-running, **all 4 policy lookups found a strong match** and average relevance rose to 0.64.

## Run it

```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
python data/generate.py                 # synthetic applications + planted ring
python scripts/run_demo.py --yes        # offline engine, no Meko key needed
```

To run on Meko:

1. Create three datapacks: `ringmemory-branch-a`, `ringmemory-branch-b`, `ringmemory-consortium`.
2. Upload the files in `knowledge/` to `ringmemory-consortium`.
3. Create an API key and add it to `.env`:
   ```
   MEKO_MCP_URL=https://mcp.mekodata.ai/mcp
   MEKO_API_KEY=your-key
   ```
4. Save the datapack IDs, check the connection, and run:
   ```bash
   python scripts/setup_ids.py
   python scripts/client_test.py
   python scripts/run_demo.py --engine live --verbose
   ```
   The analyst step asks you to confirm the ring before anything is shared (`--yes` skips the prompt).

### Dashboard

```bash
python -m streamlit run app.py
```

Shows the latest run (offline or live): the story across both weeks, every decision with its reason, private vs shared memory, a trace for each fraud review, and the Self-learning before/after. Use **Re-run offline demo** in the sidebar to generate a run without a Meko key.

Optional: set `ANTHROPIC_API_KEY` or `OPENAI_API_KEY` in `.env` for plain-English review notes. The LLM only writes explanations; it never makes decisions.

## Repository

```
agents/        LangGraph shift pipeline, analyst, identifiers, scorer, Meko pattern store
meko/          Meko MCP client (live) and an offline engine with the same tool names
knowledge/     fraud playbook uploaded to the consortium datapack
data/          synthetic data generator (fixed seed)
scripts/       setup, connection test, demo runner
app.py         Streamlit dashboard
```

## Honest limits

- **All data is synthetic**, from one generator with one planted ring. Real fraud is messier.
- **3 of 15 week-2 ring applications got through.** They used only identifiers that were new in week 2 and never linked to a flagged application. Catching them needs more signals than this demo uses.
- **The scorer is a simple scorecard**, not a trained model.
- **Each demo run is scoped by a run ID**, so repeated runs do not see each other's patterns. In real use, memory would accumulate across runs on purpose.
- **Confirmed patterns never expire in this demo.** The review policy says they should be reviewed after 180 days; that is not implemented.
