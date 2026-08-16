"""Reducer tests — the 86% case study mechanics, verified deterministically."""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from adv.reducer import Reducer, Entry


def _e(worker, conclusion, evidence="ev", source="src", conf=0.5):
    return Entry(worker=worker, conclusion=conclusion, evidence=evidence,
                 source=source, confidence=conf)


def test_filter_drops_invalid_and_logs():
    r = Reducer()
    rep = r.run([
        _e("W1", "finding A", "proof"),
        _e("W2", "", "proof"),          # no conclusion -> invalid
        _e("W3", "finding B", ""),      # no evidence  -> invalid
    ])
    assert rep.total_in == 3
    assert len(rep.dropped_invalid) == 2     # logged, not silently swallowed
    assert len(rep.groups) == 1


def test_dedup_groups_same_conclusion():
    r = Reducer()
    rep = r.run([
        _e("W1", "SQLi in /orders", conf=0.6),
        _e("W2", "sqli  in /orders", conf=0.9),   # normalized-same
        _e("W3", "SQLi in /orders!", conf=0.4),
    ])
    assert len(rep.groups) == 1
    g = rep.groups[0]
    assert g.independent_confirmations == 3
    assert g.representative.worker == "W2"        # highest confidence selected
    assert rep.dedup_savings == 2


def test_annotation_carries_confirmation_signal():
    r = Reducer()
    rep = r.run([_e("W1", "X is vulnerable", conf=0.5),
                 _e("W2", "x is vulnerable", conf=0.7),
                 _e("W3", "X IS VULNERABLE", conf=0.6)])
    ann = rep.groups[0].annotation
    assert "3 independent workers" in ann


def test_contradiction_surfaced_not_adjudicated():
    r = Reducer()
    rep = r.run([
        _e("W1", "endpoint is vulnerable to SQLi", conf=0.8),
        _e("W2", "endpoint is not vulnerable to SQLi", conf=0.8),
    ])
    assert len(rep.contradictions) == 1
    assert rep.groups[0].contradiction is True     # flagged for MOA, not auto-resolved


def test_empty_input_guardrail():
    r = Reducer()
    rep = r.run([])
    assert rep.empty_input
    assert "SKIP" in rep.summary()                 # synthesis must skip


def test_prompt_material_head_first_and_contradictions_last():
    r = Reducer()
    rep = r.run([
        _e("W1", "finding solo", conf=0.5),
        _e("W2", "finding strong", conf=0.9),
        _e("W3", "finding strong", conf=0.8),      # 2x confirmed
        _e("W4", "thing is broken", conf=0.5),
        _e("W5", "thing is not broken", conf=0.5), # contradiction
    ])
    mat = rep.prompt_material()
    lines = mat.splitlines()
    assert "2 independent workers" in lines[0]     # strongest first
    assert "CONTRADICTION" in lines[-1]            # contradiction last


def test_deterministic():
    """Same input -> same output. No model calls, no randomness."""
    entries = [_e("W1", "a finding", conf=0.5), _e("W2", "A FINDING", conf=0.9)]
    a = Reducer().run(entries).prompt_material()
    b = Reducer().run(entries).prompt_material()
    assert a == b
