"""Integration smoke tests — engine gates, MOA gate, knowledge store.

Run: python3 -m pytest tests/ -q   (or python3 tests/test_smoke.py)
"""
import os, sys, tempfile
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from adv.engine import Workflow, Phase, run, GateError
from adv.moa import MOAGate
from adv.agents import FnAgent
from adv.knowledge import KnowledgeStore


def test_engine_gates():
    wf = Workflow(name="t", exclusions=["x"])   # exclusions present -> P0 gate ok
    seen = []
    wf.on(Phase.P1_SURVEY, lambda w: seen.append("p1"))
    wf.on(Phase.P4_REVIEW, lambda w: w.results.append(
        __import__("adv.engine", fromlist=["Result"]).Result(id="R1", title="r",
                                                             status="adjudicated")))
    run(wf, max_phase=Phase.P4_REVIEW)
    assert seen == ["p1"]
    assert wf.phase == Phase.P4_REVIEW


def test_exclusions_gate_blocks():
    wf = Workflow(name="t2")  # no exclusions -> gate must fail
    try:
        wf.advance()
        assert False, "should have raised"
    except GateError as e:
        assert "Exclusions" in str(e)


def test_moa_unanimous_accept():
    agent = FnAgent(lambda p: "VERDICT: ACCEPT\nREASON: fine")
    gate = MOAGate(agent=agent)
    rec = gate.review("file x into knowledge/findings/")
    assert rec.accepted and rec.r3_ruling == ""  # unanimous, no judge needed


def test_moa_split_goes_to_judge():
    votes = {"auditor": "ACCEPT", "steward": "ACCEPT", "devil": "REJECT"}
    def fake(p):
        if "DEVIL" in p: return "VERDICT: REJECT\nREASON: no"
        if "JUDGE" in p: return "VERDICT: ACCEPT\nREASON: closure supports it"
        if "AUDITOR" in p or "STEWARD" in p: return "VERDICT: ACCEPT\nREASON: ok"
        return "CLOSURE: fact"          # closer
    gate = MOAGate(agent=FnAgent(fake), closer_agent=FnAgent(fake))
    rec = gate.review("proposal")
    assert rec.r2_closure and rec.r3_ruling == "ACCEPT"


def test_knowledge_roundtrip():
    with tempfile.TemporaryDirectory() as d:
        ks = KnowledgeStore(os.path.join(d, "k.db"))
        ks.add_finding("acme", "SQLi in orders API", "high", proven=True)
        ks.add_dead_end("webflow TLS fingerprint mismatch")
        hits = ks.search("sqli orders")
        assert hits and "SQLi" in hits[0]["title"]
        assert ks.prior("acme")
        assert ks.count() == 2


if __name__ == "__main__":
    for name, fn in sorted(globals().items()):
        if name.startswith("test_"):
            fn(); print(f"  ✓ {name}")
    print("all smoke tests passed")
