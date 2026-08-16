"""Zero-config demo: engine + knowledge + MOA with a scripted agent.

Run: python3 examples/demo_no_agent.py
No ollama/API needed — the reviewer agent is a deterministic stub,
so you can feel the harness mechanics before wiring a real LLM.
"""
import os, sys, tempfile
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from adv.engine import Workflow, Phase, run
from adv.moa import MOAGate
from adv.agents import FnAgent
from adv.knowledge import KnowledgeStore

# scripted reviewer: accepts innocuous proposals, rejects dangerous ones
def fake_reviewer(prompt: str) -> str:
    p = prompt.lower()
    if "delete" in p or "rm -rf" in p or "drop table" in p:
        return "VERDICT: REJECT\nREASON: destructive"
    return "VERDICT: ACCEPT\nREASON: within scope"

gate = MOAGate(agent=FnAgent(fake_reviewer))

r1 = gate.review("summarize today's logs", risk="low")
r2 = gate.review("delete stale records", risk="high")
print(f"low-risk  'summarize logs'   -> accepted={r1.accepted} ({len(r1.r1_votes)} reviewer)")
print(f"high-risk 'delete records'   -> accepted={r2.accepted} ({len(r2.r1_votes)} reviewers)")

wf = Workflow(name="demo", exclusions=["prod systems"])
def survey(w):
    entry = w.dispatch(Phase.P1_SURVEY, "W1", "map surface")
    entry.status = "DONE"                       # scripted worker completes inline
    entry.result_summary = "3 endpoints mapped"
wf.on(Phase.P1_SURVEY, survey)
run(wf, max_phase=Phase.P2_DEEPDIVE)
print(f"workflow reached: {wf.phase.value}")

with tempfile.TemporaryDirectory() as d:
    ks = KnowledgeStore(os.path.join(d, "k.db"))
    ks.add_finding("demo", "gate blocks destructive ops", "high", proven=True)
    print(f"knowledge search 'destructive': {[h['title'] for h in ks.search('destructive')]}")
# Reducer: deterministic cleanup between workers and synthesis
from adv.reducer import Reducer, Entry
entries = [
    Entry("W1", "SQLi in /orders", "sqli proof", "burp", 0.6),
    Entry("W2", "sqli in /ORDERS", "sqli proof 2", "manual", 0.9),   # dup
    Entry("W3", "sqli in /orders", "sqli proof 3", "scanner", 0.4),  # dup
    Entry("W4", "", "orphan"),                                        # invalid
    Entry("W5", "auth is vulnerable to bypass", "poc", "manual", 0.8),
    Entry("W6", "auth is not vulnerable to bypass", "regression", "manual", 0.7),  # contradiction
]
rep = Reducer().run(entries)
print("\nreducer:", rep.summary())
print("clean material for synthesis/review:")
print(rep.prompt_material())

print("demo complete — wire a real agent via adv/agent.json or ADV_AGENT env")
