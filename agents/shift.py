"""One branch shift: every application goes through a LangGraph pipeline

    intake -> investigate -> score -> decide

With memory on, the shift loads confirmed patterns from the consortium datapack,
cites the fraud playbook from Meko's knowledge base, logs every fraud decision as
a trace, and leaves private observations in the branch datapack.
With memory off (the "cold" baseline) the same pipeline runs with no Meko at all.
"""

import json
from collections import defaultdict
from typing import TypedDict

from langgraph.graph import END, StateGraph

from meko import Case
from .identifiers import STRENGTH, extract
from .llm import complete
from .patterns import collect_texts, load_patterns
from .scorer import profile_signal, score

# What the investigator asks the knowledge base for each kind of fraud review
PLAYBOOK_QUERIES = {
    "strong": "What should happen when an application has one strong identifier match "
              "to a confirmed fraud ring pattern?",
    "multi": "What should happen when an application matches a confirmed fraud ring pattern "
             "on two or more identifiers?",
    "medium_profile": "What should happen when an application matches a confirmed fraud ring only on "
                      "employer or address and also has the fraud ring loan profile?",
    "linked": "What should happen when an application shares a device or phone with another "
              "application already under fraud review?",
}
FALLBACK_RULES = {
    "strong": "Identifier guide rule 2: one strong match to a confirmed pattern sends the application to review.",
    "multi": "Identifier guide rule 4: two or more matches to the same confirmed pattern send it to review with high priority.",
    "medium_profile": "Fraud typology: escalate when two or more independent signals point at the same group.",
    "linked": "Identifier guide rule 5: partial matches still count when a ring changes some identifiers.",
}


class AppState(TypedDict, total=False):
    app: dict
    ids: list
    matches: list
    profile: bool
    p_default: float
    credit_reasons: list
    decision: str
    kind: str
    reasons: list
    rule: str


class Shift:
    def __init__(self, meko, branch, week, run_id, use_memory, verbose=False):
        self.branch, self.week, self.run_id = branch, week, run_id
        self.use_memory = use_memory
        self.verbose = verbose
        self.case = (Case(meko, agent_id=f"ringmemory:{branch}", title=f"{branch} {week} shift ({run_id})",
                          metadata={"branch": branch, "week": week, "run_id": run_id})
                     if use_memory else None)
        self.patterns = {}
        self.suspected = {}
        self.seen = defaultdict(set)
        self.decisions = {}
        self.rule_cache = {}
        self.llm_tokens = 0
        self.observations = []
        self.graph = self._build_graph()

    # ---------- graph ----------

    def _build_graph(self):
        g = StateGraph(AppState)
        g.add_node("intake", self.intake)
        g.add_node("investigate", self.investigate)
        g.add_node("score", self.score)
        g.add_node("decide", self.decide)
        g.set_entry_point("intake")
        g.add_edge("intake", "investigate")
        g.add_edge("investigate", "score")
        g.add_edge("score", "decide")
        g.add_edge("decide", END)
        return g.compile()

    async def intake(self, s):
        app = s["app"]
        ids = extract(app)
        for t, v in ids:
            if STRENGTH[t] == "strong":
                self.seen[(t, v)].add((app["app_id"], app["applicant_name"]))
        return {"ids": ids}

    async def investigate(self, s):
        matches = []
        for t, v in s["ids"]:
            if (t, v) in self.patterns:
                matches.append({"type": t, "value": v, "source": "consortium", "ring": self.patterns[(t, v)]})
            elif STRENGTH[t] == "strong" and (t, v) in self.suspected:
                matches.append({"type": t, "value": v, "source": "linked", "linked_app": self.suspected[(t, v)]})
        return {"matches": matches, "profile": profile_signal(s["app"])}

    async def score(self, s):
        p, reasons = score(s["app"])
        return {"p_default": p, "credit_reasons": reasons}

    async def decide(self, s):
        app, matches = s["app"], s["matches"]
        strong = [m for m in matches if STRENGTH[m["type"]] == "strong" or m["source"] == "linked"]
        medium = [m for m in matches if m not in strong]

        rule_key = None
        if len(matches) >= 2:
            rule_key = "multi"
        elif strong:
            rule_key = "linked" if strong[0]["source"] == "linked" else "strong"
        elif medium and s["profile"]:
            rule_key = "medium_profile"

        if rule_key:
            result = await self._fraud_review(app, matches, s["profile"], rule_key)
        elif s["p_default"] >= 0.55:
            result = {"decision": "DECLINE", "kind": "credit", "reasons": s["credit_reasons"], "rule": "credit policy"}
        elif s["p_default"] >= 0.35:
            result = {"decision": "REVIEW", "kind": "credit", "reasons": s["credit_reasons"], "rule": "credit policy"}
        else:
            notes = [f"Noted, no action: {m['type']} matches confirmed pattern {m['ring']}" for m in medium]
            result = {"decision": "APPROVE", "kind": None, "reasons": notes, "rule": ""}
        return result

    # ---------- fraud review ----------

    async def _fraud_review(self, app, matches, profile, rule_key):
        rule = await self._playbook_rule(rule_key)
        reasons = []
        for m in matches:
            if m["source"] == "consortium":
                reasons.append(f"{m['type']} {m['value']} matches confirmed pattern {m['ring']}")
            else:
                reasons.append(f"{m['type']} {m['value']} shared with {m['linked_app']}, already under fraud review")
        if profile:
            reasons.append("amount just under the $10,000 auto-approval limit with a thin credit file")

        # Strong identifiers of a flagged application become suspected for the rest of the shift
        for t, v in extract(app):
            if STRENGTH[t] == "strong":
                self.suspected.setdefault((t, v), app["app_id"])

        explanation = await self._explain(app, reasons, rule)
        if self.case:
            await self.case.log_turn(
                self.branch,
                input=f"Application {app['app_id']}: ${app['requested_amount']} requested, "
                      f"{app['credit_history_months']} months of credit history",
                output="Decision: REVIEW (fraud). Sent to a human analyst; not declined.",
                reasoning=explanation,
                plan=["Normalize identifiers", "Match against confirmed consortium patterns",
                      "Apply the review policy from the knowledge base"],
                metadata={"app_id": app["app_id"], "rule": rule, "matches": matches, "run_id": self.run_id},
            )
        if self.verbose:
            print(f"  REVIEW {app['app_id']}: {'; '.join(reasons)}")
        return {"decision": "REVIEW", "kind": "fraud", "reasons": reasons, "rule": rule}

    async def _playbook_rule(self, key):
        if key in self.rule_cache:
            return self.rule_cache[key]
        rule = FALLBACK_RULES[key]
        if self.case:
            data = await self.case.context("consortium", PLAYBOOK_QUERIES[key], source="knowledge_base", limit=1,
                                           prompt=f"Which review rule applies? ({key} match)")
            texts = [t for t in collect_texts(data.get("results", data) if isinstance(data, dict) else data)
                     if "CONFIRMED RING" not in t]
            if texts:
                lines = [l for l in texts[0].splitlines()
                         if l.strip() and not l.startswith(("Section:", "#"))]
                rule = " ".join(" ".join(lines).split())[:300] or rule
        self.rule_cache[key] = rule
        return rule

    async def _explain(self, app, reasons, rule):
        template = ("Sent to review because " + "; ".join(reasons)
                    + ". This is a match on identifiers, not a finding of fraud by the applicant.")
        if not self.case:
            return template
        prompt = (
            "You write short notes for a loan fraud reviewer. In 2 sentences, explain why this "
            "application was sent to human review. State only what matched; do not accuse the applicant "
            "or call it fraud.\n\n"
            f"Matched evidence: {json.dumps(reasons)}\nPolicy applied: {rule}"
        )
        out = complete(prompt)
        if not out:
            return template
        self.llm_tokens += out["input_tokens"] + out["output_tokens"]
        await self.case.track_tokens(self.branch, "LLM Response", out["input_tokens"], out["output_tokens"],
                                     model=out["model"])
        return out["text"]

    # ---------- shift ----------

    async def run(self, apps):
        if self.case:
            self.patterns = await load_patterns(self.case, self.run_id)
            print(f"  Loaded {len(self.patterns)} confirmed identifiers from the consortium")
        for app in apps:
            state = await self.graph.ainvoke({"app": app})
            self.decisions[app["app_id"]] = {k: state.get(k) for k in ("decision", "kind", "reasons", "rule")}
        await self._sweep(apps)
        if self.case:
            await self._write_observations()
            await self._log_summary()
        return self.decisions

    async def _sweep(self, apps):
        """End of shift: re-check approved (not yet funded) applications against
        identifiers that became suspicious later in the shift."""
        changed = True
        while changed:
            changed = False
            for app in apps:
                d = self.decisions[app["app_id"]]
                if d["decision"] != "APPROVE":
                    continue
                for t, v in extract(app):
                    linked = self.suspected.get((t, v))
                    if STRENGTH[t] == "strong" and linked and linked != app["app_id"]:
                        match = [{"type": t, "value": v, "source": "linked", "linked_app": linked}]
                        self.decisions[app["app_id"]] = await self._fraud_review(app, match, profile_signal(app), "linked")
                        changed = True
                        break

    async def _write_observations(self):
        """Private branch memories: strong identifiers shared by applicants with different names."""
        written = 0
        for (t, v), seen in sorted(self.seen.items()):
            names = {name for _, name in seen}
            if len(names) < 2:
                continue
            app_ids = ", ".join(sorted(a for a, _ in seen))
            text = (f"OBSERVATION {self.branch} run={self.run_id}: {t} {v} appeared on {len(seen)} applications "
                    f"under {len(names)} different names ({app_ids}). Not confirmed.")
            self.observations.append(text)
            await self.case.remember(
                self.branch,
                text,
                metadata={"type": "observation", "identifier_type": t, "run_id": self.run_id},
            )
            written += 1
        print(f"  Wrote {written} private observations to {self.branch}")

    async def _log_summary(self):
        counts = defaultdict(int)
        for d in self.decisions.values():
            counts[f"{d['decision']}{'-' + d['kind'] if d['kind'] else ''}"] += 1
        await self.case.log_turn(
            self.branch,
            input=f"{self.week} shift summary at {self.branch}",
            output=json.dumps(dict(counts)),
            reasoning=f"{len(self.patterns)} confirmed identifiers loaded from the consortium; "
                      f"{sum(1 for d in self.decisions.values() if d['kind'] == 'fraud')} fraud reviews.",
            metadata={"run_id": self.run_id},
        )
