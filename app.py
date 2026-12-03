"""RingMemory dashboard.

    python -m streamlit run app.py

Reads results/run_detail.json, written by scripts/run_demo.py (offline or live).
"""

import html
import json
import subprocess
import sys
from pathlib import Path

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))
from agents.identifiers import STRENGTH, extract  # noqa: E402

DETAIL = ROOT / "results" / "run_detail.json"
STOPPED, FUNDED = "#e76624", "#338ced"   # validated categorical pair (dark surface)
TEXT, MUTED = "#EDEDEF", "#9C9CA3"

st.set_page_config(page_title="RingMemory", page_icon="🛡️", layout="wide")

st.markdown("""
<style>
.block-container {padding-top: 3.5rem; max-width: 1280px;}
h1, h2, h3 {letter-spacing: -0.01em;}
.hero {padding: 28px 32px; border-radius: 18px; border: 1px solid #2A2A30;
  background: radial-gradient(1200px 300px at 0% 0%, rgba(242,107,58,0.18), transparent 60%), #17171A;}
.hero h1 {font-size: 2.4rem; margin: 0 0 6px 0;}
.hero p {color: #B8B8BE; font-size: 1.05rem; margin: 0 0 14px 0; max-width: 820px;}
.pill {display: inline-block; padding: 4px 12px; margin: 0 6px 6px 0; border-radius: 999px;
  border: 1px solid #3A3A42; color: #D6D6DB; font-size: 0.82rem; background: #1F1F24;}
.pill.accent {border-color: rgba(242,107,58,0.55); color: #F7A27F; background: rgba(242,107,58,0.10);}
.kpis {display: grid; grid-template-columns: repeat(4, 1fr); gap: 14px; margin: 18px 0 8px 0;}
.kpi {background: #17171A; border: 1px solid #2A2A30; border-radius: 16px; padding: 18px 20px;}
.kpi .label {color: #9C9CA3; font-size: 0.82rem; text-transform: uppercase; letter-spacing: 0.06em;}
.kpi .value {font-size: 2.1rem; font-weight: 700; margin: 6px 0 2px 0; color: #F5F5F7;}
.kpi .value .of {font-size: 1.1rem; color: #9C9CA3; font-weight: 500;}
.kpi .sub {color: #B8B8BE; font-size: 0.88rem;}
.kpi .sub b {color: #F7A27F; font-weight: 600;}
.steps {display: grid; grid-template-columns: 1fr 40px 1fr 40px 1fr; align-items: stretch; margin: 8px 0 18px 0;}
.step {background: #17171A; border: 1px solid #2A2A30; border-radius: 16px; padding: 18px 20px;}
.step .tag {color: #F7A27F; font-size: 0.78rem; text-transform: uppercase; letter-spacing: 0.08em;}
.step h4 {margin: 6px 0 8px 0; font-size: 1.15rem;}
.step p {color: #B8B8BE; font-size: 0.92rem; margin: 0 0 6px 0;}
.arrow {display: flex; align-items: center; justify-content: center; color: #F26B3A; font-size: 1.5rem;}
.chip {display: inline-block; font-family: ui-monospace, Menlo, monospace; font-size: 0.8rem;
  padding: 3px 9px; margin: 3px 4px 3px 0; border-radius: 8px; background: #222228; border: 1px solid #34343C; color: #E4E4E8;}
.chip .t {color: #9C9CA3; margin-right: 6px;}
.chip.strong {border-color: rgba(242,107,58,0.6);}
.card {background: #17171A; border: 1px solid #2A2A30; border-radius: 14px; padding: 14px 16px; margin-bottom: 10px;}
.card .meta {color: #9C9CA3; font-size: 0.8rem; margin-bottom: 4px;}
.card.shared {border-color: rgba(242,107,58,0.55); background: linear-gradient(180deg, rgba(242,107,58,0.08), #17171A 40%);}
.badge {display: inline-block; padding: 2px 10px; border-radius: 999px; font-size: 0.78rem; margin-right: 6px; border: 1px solid;}
.badge.ok {color: #7FD8A4; border-color: rgba(127,216,164,0.45); background: rgba(127,216,164,0.08);}
.badge.warn {color: #F7A27F; border-color: rgba(242,107,58,0.5); background: rgba(242,107,58,0.10);}
.badge.muted {color: #B8B8BE; border-color: #3A3A42; background: #1F1F24;}
.badge.bad {color: #FF8A8A; border-color: rgba(255,138,138,0.45); background: rgba(255,138,138,0.08);}
.trace {border-left: 2px solid #34343C; margin-left: 8px; padding-left: 18px;}
.trace .node {position: relative; margin-bottom: 16px;}
.trace .node:before {content: ""; position: absolute; left: -25px; top: 4px; width: 12px; height: 12px;
  border-radius: 50%; background: #111113; border: 2px solid #F26B3A;}
.trace .node .name {font-weight: 600; margin-bottom: 4px;}
.trace .node .body {color: #C8C8CE; font-size: 0.92rem;}
.hit {color: #F7A27F; font-weight: 600;}
.small {color: #9C9CA3; font-size: 0.85rem;}
.ba {display: grid; grid-template-columns: 1fr 1fr; gap: 14px;}
div[data-testid="stTabs"] button p {font-size: 1rem;}
</style>
""", unsafe_allow_html=True)


# ---------------- data ----------------

def run_offline_demo():
    with st.spinner("Running both weeks with the offline engine..."):
        if not (ROOT / "data" / "week1_branch_a.csv").exists():
            subprocess.run([sys.executable, "data/generate.py"], cwd=ROOT, check=True)
        subprocess.run([sys.executable, "scripts/run_demo.py", "--yes"], cwd=ROOT, check=True,
                       capture_output=True)
    st.cache_data.clear()


@st.cache_data
def load(mtime):
    return json.loads(DETAIL.read_text())


def esc(x):
    return html.escape(str(x))


def money(x):
    return f"${int(x):,}"


# ---------------- sidebar ----------------

with st.sidebar:
    st.markdown("### 🛡️ RingMemory")
    st.caption("Fraud-ring memory for loan agents, on Meko")
    if st.button("Re-run offline demo", width="stretch"):
        run_offline_demo()
    show_truth = st.toggle("Show ground truth", value=True,
                           help="Synthetic labels for the demo. Agents never see them.")
    st.divider()
    st.caption("Live run on Meko, from the terminal:")
    st.code("python scripts/run_demo.py \\\n  --engine live", language="bash")

if not DETAIL.exists():
    st.info("No run found yet. Click **Re-run offline demo** in the sidebar, or run "
            "`python scripts/run_demo.py --engine live`.")
    st.stop()

data = load(DETAIL.stat().st_mtime)
R, D = data["results"], data["details"]
cold, warm = R["cold"], R["warm"]
analyst = warm.get("analyst") or {}
w2 = pd.DataFrame(D["warm"]["week2"])
w2_cold = pd.DataFrame(D["cold"]["week2"])
linked = sum(1 for r in D["warm"]["week2"] if r["kind"] == "fraud" and any("shared with" in x for x in r["reasons"]))

with st.sidebar:
    st.divider()
    engine = "Live on Meko" if data["engine"] == "live" else "Offline engine"
    st.markdown(f'<span class="badge {"ok" if data["engine"] == "live" else "muted"}">{engine}</span>',
                unsafe_allow_html=True)
    st.caption(f"Run `{data['run_id']}`")

# ---------------- hero + KPIs ----------------

st.markdown(f"""
<div class="hero">
<h1>RingMemory</h1>
<p>Fraud-analyst agents that remember loan-application fraud rings. A ring confirmed at one branch is shared
through Meko, so every other branch catches it next time.</p>
<span class="pill accent">Built on Meko</span><span class="pill">LangGraph agents</span>
<span class="pill">ContextCon · Remember the Attacker</span><span class="pill">Human-approved memory</span>
</div>
<div class="kpis">
<div class="kpi"><div class="label">Ring stopped at Branch B</div>
<div class="value">{warm['week2']['ring_stopped']}<span class="of"> / {warm['week2']['ring_applications']}</span></div>
<div class="sub">without memory: <b>{cold['week2']['ring_stopped']} / {cold['week2']['ring_applications']}</b></div></div>
<div class="kpi"><div class="label">Fraud funding prevented</div>
<div class="value">{money(cold['week2']['ring_dollars_funded'] - warm['week2']['ring_dollars_funded'])}</div>
<div class="sub">{money(cold['week2']['ring_dollars_funded'])} → <b>{money(warm['week2']['ring_dollars_funded'])}</b> funded</div></div>
<div class="kpi"><div class="label">Honest applicants flagged</div>
<div class="value">{warm['week2']['legit_sent_to_fraud_review']}<span class="of"> / {warm['week2']['applications'] - warm['week2']['ring_applications']}</span></div>
<div class="sub">memory sends to review, <b>never declines</b></div></div>
<div class="kpi"><div class="label">Meko calls</div>
<div class="value">{warm.get('meko_calls', 0)}</div>
<div class="sub">for two full weeks, <b>{len(w2) + len(D['warm']['week1'])}</b> applications</div></div>
</div>
""", unsafe_allow_html=True)

tab_story, tab_queue, tab_memory, tab_trace, tab_learn = st.tabs(
    ["The story", "Decision queue", "Memory", "Trace explorer", "Self-learning"])

# ---------------- story ----------------

with tab_story:
    chips = "".join(
        f'<span class="chip {STRENGTH[t]}"><span class="t">{esc(t)}</span>{esc(v)}</span>'
        for t, v in analyst.get("identifiers", []))
    st.markdown(f"""
<div class="steps">
<div class="step"><div class="tag">Week 1 · Branch A</div>
<h4>The ring gets through</h4>
<p>All <b>{warm['week1']['ring_applications']}</b> ring applications look normal on their own and are funded.</p>
<p>Agents save <b>{len(D['warm']['observations']['branch-a'])}</b> private observations: repeated devices and phones, not yet confirmed.</p></div>
<div class="arrow">→</div>
<div class="step"><div class="tag">Analyst · Consortium</div>
<h4>A person confirms the ring</h4>
<p><b>{len(analyst.get('apps', []))}</b> loans default together ({money(analyst.get('lost', 0))} lost), linked in {analyst.get('clusters', '–')} clusters.
Confirmed as <b>{esc(analyst.get('ring_id', '–'))}</b> and promoted to shared memory.</p>
<div>{chips}</div></div>
<div class="arrow">→</div>
<div class="step"><div class="tag">Week 2 · Branch B</div>
<h4>Branch B remembers</h4>
<p>The ring returns with new names and addresses. <b>{warm['week2']['ring_stopped']} of {warm['week2']['ring_applications']}</b> applications go to review.</p>
<p><b>{linked}</b> were caught through a device the ring had never used before, linked to an application already under review.</p></div>
</div>
""", unsafe_allow_html=True)

    st.markdown("#### Week 2 at Branch B: what happened to the ring's applications")
    modes = ["Without memory", "With Meko memory"]
    stopped = [cold["week2"]["ring_stopped"], warm["week2"]["ring_stopped"]]
    total = warm["week2"]["ring_applications"]
    funded = [total - s for s in stopped]
    fig = go.Figure()
    fig.add_bar(y=modes, x=stopped, name="Stopped for review", orientation="h", marker_color=STOPPED,
                marker_line=dict(color="#111113", width=2), text=[s if s else "" for s in stopped],
                textposition="inside", insidetextanchor="middle", textfont=dict(color="#111113", size=14),
                hovertemplate="%{y}: %{x} stopped<extra></extra>")
    fig.add_bar(y=modes, x=funded, name="Funded", orientation="h", marker_color=FUNDED,
                marker_line=dict(color="#111113", width=2), text=[f if f else "" for f in funded],
                textposition="inside", insidetextanchor="middle", textfont=dict(color="#111113", size=14),
                hovertemplate="%{y}: %{x} funded<extra></extra>")
    fig.update_layout(barmode="stack", height=230, margin=dict(l=10, r=10, t=10, b=10),
                      paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)",
                      font=dict(color=TEXT, size=14), bargap=0.45,
                      legend=dict(orientation="h", y=1.15, x=0, traceorder="normal", font=dict(color=MUTED)),
                      xaxis=dict(range=[0, total], showgrid=False, zeroline=False, tickfont=dict(color=MUTED),
                                 title=dict(text="Ring applications", font=dict(color=MUTED, size=12))),
                      yaxis=dict(autorange="reversed", tickfont=dict(color=TEXT, size=14)))
    st.plotly_chart(fig, width="stretch", config={"displayModeBar": False})
    st.caption("Same applications, same rules. The only difference is the shared memory in Meko.")

# ---------------- decision queue ----------------

LABELS = {("APPROVE", None): "✅ Approved", ("REVIEW", "fraud"): "🟠 Fraud review",
          ("REVIEW", "credit"): "◻️ Credit review", ("DECLINE", "credit"): "⛔ Declined (credit)"}

with tab_queue:
    c1, c2, c3 = st.columns([1.2, 1.2, 2])
    week = c1.radio("Week", ["Week 2 · Branch B", "Week 1 · Branch A"], horizontal=True)
    mode = c2.radio("Agents", ["With Meko memory", "Without memory"], horizontal=True)
    query = c3.text_input("Search", placeholder="Application ID, name, phone, device...")
    key = "week2" if week.startswith("Week 2") else "week1"
    df = pd.DataFrame(D["warm" if mode.startswith("With") else "cold"][key])
    df["Decision"] = [LABELS.get((d, k), d) for d, k in zip(df["decision"], df["kind"])]
    df["Why"] = df["reasons"].apply(lambda r: "; ".join(r) if r else "")
    picked = st.multiselect("Show", list(dict.fromkeys(LABELS.values())),
                            default=["🟠 Fraud review", "✅ Approved"] if key == "week2" else list(LABELS.values()))
    view = df[df["Decision"].isin(picked)]
    if query:
        q = query.lower()
        view = view[view.apply(lambda r: q in " ".join(map(str, r.values)).lower(), axis=1)]
    if key == "week2":
        view = view.sort_values(["kind", "submitted_at"], na_position="last")

    m1, m2, m3, m4 = st.columns(4)
    m1.metric("Applications", len(df))
    m2.metric("Fraud reviews", int((df["kind"] == "fraud").sum()))
    m3.metric("Ring applications funded", int(((df["decision"] == "APPROVE") & df["is_fraud"]).sum()))
    m4.metric("Honest applicants in fraud review", int(((df["kind"] == "fraud") & ~df["is_fraud"]).sum()))

    cols = ["submitted_at", "app_id", "applicant_name", "requested_amount", "Decision", "Why"]
    if show_truth:
        view = view.assign(Truth=view["is_fraud"].map({True: "Ring member", False: "Honest"}))
        cols.append("Truth")
    st.dataframe(
        view[cols], hide_index=True, width="stretch", height=460,
        column_config={
            "submitted_at": st.column_config.TextColumn("Submitted", width="medium"),
            "app_id": st.column_config.TextColumn("Application", width="small"),
            "applicant_name": "Applicant",
            "requested_amount": st.column_config.NumberColumn("Amount", format="dollar", width="small"),
            "Why": st.column_config.TextColumn("Why", width="large"),
        })

# ---------------- memory ----------------

with tab_memory:
    left, right = st.columns([1, 1], gap="large")
    with left:
        st.markdown("#### Private memory · branch datapacks")
        st.caption("Unconfirmed suspicions. Each branch keeps its own; nothing here is shared or acted on.")
        for branch in ("branch-a", "branch-b"):
            st.markdown(f"**ringmemory-{branch}**")
            obs = D["warm"]["observations"][branch]
            if not obs:
                st.markdown('<div class="small">No observations.</div>', unsafe_allow_html=True)
            for text in obs:
                body = text.split(": ", 1)[-1]
                st.markdown(f'<div class="card"><div class="meta"><span class="badge muted">private</span>'
                            f'observation</div>{esc(body)}</div>', unsafe_allow_html=True)
    with right:
        st.markdown("#### Shared memory · consortium datapack")
        st.caption("Only patterns a person confirmed. Promoted in Meko, readable by every branch.")
        if analyst:
            groups = {}
            for t, v in analyst["identifiers"]:
                groups.setdefault(t, []).append(v)
            rows = "".join(
                f'<div style="margin:6px 0"><span class="small" style="display:inline-block;width:80px">{esc(t)}</span>'
                + "".join(f'<span class="chip {STRENGTH[t]}">{esc(v)}</span>' for v in vs)
                + f' <span class="small">({STRENGTH[t]})</span></div>'
                for t, vs in groups.items())
            st.markdown(f"""
<div class="card shared">
<div class="meta"><span class="badge warn">confirmed</span><span class="badge ok">promoted</span>
<span class="badge muted">confirmed by analyst</span></div>
<h3 style="margin:8px 0 6px 0">{esc(analyst['ring_id'])}</h3>
<p class="small" style="margin-bottom:10px">{esc(analyst['evidence'])}</p>
{rows}
<p class="small" style="margin-top:12px">Meko memory id: <code>{esc(', '.join(analyst.get('memory_ids', [])))}</code></p>
</div>""", unsafe_allow_html=True)
            with st.expander("Stored memory text"):
                st.code(analyst["pattern_text"], language="text")
        else:
            st.info("No ring was confirmed in this run.")
        st.markdown("""
<div class="card"><div class="meta">How memory moves</div>
Branch agents write <b>private</b> observations → the analyst links defaulted loans and a person confirms →
the pattern is written to the consortium and <b>promoted</b> (one-way) → every branch loads it before deciding.
</div>""", unsafe_allow_html=True)

# ---------------- trace explorer ----------------

with tab_trace:
    reviewed = [r for r in D["warm"]["week2"] if r["kind"] == "fraud"]
    if not reviewed:
        st.info("No fraud reviews in this run.")
    else:
        def label(r):
            first = r["reasons"][0].split(" matches")[0].split(" shared")[0]
            return f"{r['app_id']} · {money(r['requested_amount'])} · {first}"
        idx = st.selectbox("Fraud review at Branch B, week 2", range(len(reviewed)),
                           format_func=lambda i: label(reviewed[i]))
        pick = reviewed[idx]
        a, b = st.columns([1, 1.2], gap="large")
        reasons_text = " ".join(pick["reasons"])
        with a:
            st.markdown("#### Application")
            hit_types = set()
            rows = []
            for t, v in extract(pick):
                hit = v in reasons_text
                if hit:
                    hit_types.add(t)
                val = f'<span class="hit">{esc(v)}</span>' if hit else esc(v)
                rows.append(f'<div style="margin:5px 0"><span class="small" style="display:inline-block;width:90px">{t}</span>{val}</div>')
            truth = ""
            if show_truth:
                truth = ('<span class="badge warn">ground truth: ring member</span>' if pick["is_fraud"]
                         else '<span class="badge ok">ground truth: honest</span>')
            st.markdown(f"""
<div class="card">
<div class="meta">{esc(pick['app_id'])} · submitted {esc(pick['submitted_at'])}</div>
<h4 style="margin:4px 0 10px 0">{esc(pick['applicant_name'])}</h4>
<div style="margin:5px 0"><span class="small" style="display:inline-block;width:90px">amount</span>{money(pick['requested_amount'])}</div>
<div style="margin:5px 0"><span class="small" style="display:inline-block;width:90px">history</span>{esc(pick['credit_history_months'])} months</div>
{''.join(rows)}
<div style="margin-top:10px">{truth}</div>
</div>""", unsafe_allow_html=True)
        with b:
            st.markdown("#### Decision trace")
            matched = "".join(f"<div>• {esc(x)}</div>" for x in pick["reasons"])
            st.markdown(f"""
<div class="trace">
<div class="node"><div class="name">Intake</div><div class="body">Normalized 5 identifiers: device, phone, email, address, employer.</div></div>
<div class="node"><div class="name">Investigate · Meko consortium</div><div class="body">Checked against {len(analyst.get('identifiers', []))} confirmed identifiers in
<b>{esc(analyst.get('ring_id', 'shared memory'))}</b> and against applications already under review.{matched}</div></div>
<div class="node"><div class="name">Policy · Meko knowledge base</div><div class="body"><i>{esc(pick['rule'])}</i></div></div>
<div class="node"><div class="name">Decide</div><div class="body"><span class="badge warn">REVIEW · fraud</span>
Sent to a human analyst. Not declined.</div></div>
</div>""", unsafe_allow_html=True)
            st.caption("The same trace is stored in ringmemory-branch-b as a Meko conversation turn, with reasoning and plan.")

# ---------------- self-learning ----------------

with tab_learn:
    st.markdown("#### Meko showed our searches were weak. We fixed them.")
    st.caption("Figures from the Self-learning tab of ringmemory-consortium, December 3, 2026.")
    st.markdown("""
<div class="ba">
<div class="kpi"><div class="label">Before</div>
<div class="value">0<span class="of"> / 6</span></div>
<div class="sub">policy searches found a strong match · average relevance 0.55</div></div>
<div class="kpi"><div class="label">After</div>
<div class="value">4<span class="of"> / 4</span></div>
<div class="sub">new policy searches found a strong match · average relevance <b>0.64</b></div></div>
</div>""", unsafe_allow_html=True)
    st.markdown("")
    c1, c2 = st.columns(2)
    c1.markdown("**What the agents asked before**")
    c1.code("One strong identifier match to a\nconfirmed consortium pattern", language="text")
    c2.markdown("**What they ask now**")
    c2.code("What should happen when an application has one strong\nidentifier match to a confirmed fraud ring pattern?",
            language="text")
    st.markdown("Each question now has its own short answer in `knowledge/04_decision_rules.md`, "
                "so a search finds one focused section instead of a long section covering several rules.")
