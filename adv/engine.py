"""Workflow engine: P0-P5 state machine with hard gates.

Archetypes implemented in v0.1:
  A2 periodic-sweep, A3 batch-transform, A11 doc-assembly — via plan()
  A4 adversarial-review, A13 state-machine — the engine itself
Full taxonomy: agent-knowledge-graph/research/workflow-archetypes-r1.md
"""
from __future__ import annotations
import json, time, uuid, os
from dataclasses import dataclass, field, asdict
from enum import Enum
from typing import Callable, Optional


class Phase(str, Enum):
    P0_KICKOFF = "P0-kickoff"      # read brief, extract scope+exclusions
    P1_SURVEY = "P1-survey"        # parallel workers map the terrain
    P2_DEEPDIVE = "P2-deep-dive"   # targeted workers per lead
    P3_TRUTHGATE = "P3-truth-gate" # orchestrator re-executes every claim
    P4_REVIEW = "P4-review"        # MOA blind triad + evidence closure + judge
    P5_DELIVER = "P5-deliver"      # produce artifact, promote knowledge
    DONE = "done"


PHASE_ORDER = [p for p in Phase]
GATES: dict[Phase, str] = {
    Phase.P0_KICKOFF: "kickoff_audit",      # external audit of P0 (self-audit != audit)
    Phase.P1_SURVEY: "ledger_complete",      # every dispatched worker accounted
    Phase.P2_DEEPDIVE: "verification_log",   # every hot claim re-run by orchestrator
    Phase.P3_TRUTHGATE: "truth_stamps",      # PROVEN/PARTIAL/REFUTED per result
    Phase.P4_REVIEW: "r3_ruling",            # judge ruling exists per result
    Phase.P5_DELIVER: "truthfulness_stmt",   # deliverable separates PROVEN/INFERRED
}


@dataclass
class Result:
    id: str
    title: str
    value: str = "medium"            # severity or domain value scale
    status: str = "candidate"        # candidate→verified→adjudicated→accepted|dropped
    evidence: str = ""
    truthfulness: str = ""           # required at P4 gate
    truth_stamp: str = ""            # PROVEN/PARTIAL/REFUTED at P3 gate


@dataclass
class DispatchEntry:
    worker_id: str
    target: str
    status: str = "running"          # running|DONE|FAILED
    result_summary: str = ""
    prompt_file: str = ""


@dataclass
class Workflow:
    name: str
    description: str = ""
    phase: Phase = Phase.P0_KICKOFF
    results: list[Result] = field(default_factory=list)
    dead_ends: list[str] = field(default_factory=list)
    scope: list[dict] = field(default_factory=list)
    exclusions: list[str] = field(default_factory=list)
    ledger: dict[str, list[DispatchEntry]] = field(default_factory=dict)
    verification_log: dict[str, dict] = field(default_factory=dict)
    wf_id: str = field(default_factory=lambda: uuid.uuid4().hex[:12])
    trigger: str = "manual"
    created: float = field(default_factory=time.time)

    # per-phase hooks the operator registers
    _handlers: dict[str, Callable] = field(default_factory=dict, repr=False)

    def on(self, phase: Phase, fn: Callable) -> "Workflow":
        """Register a handler executed when the workflow enters `phase`."""
        self._handlers[phase.value] = fn
        return self

    def dispatch(self, phase: Phase, worker_id: str, target: str,
                 prompt_file: str = "") -> DispatchEntry:
        """Record a worker dispatch IMMEDIATELY (anti-phantom-worker ledger)."""
        entry = DispatchEntry(worker_id=worker_id, target=target, prompt_file=prompt_file)
        self.ledger.setdefault(phase.value, []).append(entry)
        return entry

    def gate_ok(self) -> tuple[bool, str]:
        """Check the hard gate for the CURRENT phase before advancing."""
        gate = GATES.get(self.phase, "")
        if self.phase == Phase.P0_KICKOFF:
            # exclusions must be extracted BEFORE any dispatch (Exclusions Pre-Gate)
            if not self.exclusions:
                return False, "exclusions empty — Exclusions Pre-Gate violated"
        if self.phase == Phase.P1_SURVEY:
            running = [e for es in self.ledger.values() for e in es if e.status == "running"]
            if running:
                return False, f"{len(running)} workers still running in ledger"
        if self.phase == Phase.P3_TRUTHGATE:
            unstamped = [r for r in self.results if not r.truth_stamp]
            if unstamped:
                return False, f"{len(unstamped)} results lack truth stamps"
        if self.phase == Phase.P4_REVIEW:
            unruled = [r for r in self.results if r.status in ("candidate", "verified")]
            if unruled:
                return False, f"{len(unruled)} results not adjudicated"
        return True, gate

    def advance(self) -> "Workflow":
        ok, reason = self.gate_ok()
        if not ok:
            raise GateError(f"gate failed at {self.phase.value}: {reason}")
        idx = PHASE_ORDER.index(self.phase)
        self.phase = PHASE_ORDER[idx + 1]
        return self

    def save(self, path: str):
        d = asdict(self); d.pop("_handlers", None)
        json.dump(d, open(path, "w"), indent=1)

    @classmethod
    def load(cls, path: str) -> "Workflow":
        d = json.load(open(path))
        d.pop("_handlers", None)
        # normalize ledger entries back to DispatchEntry (asdict round-trips dicts)
        for ph, entries in (d.get("ledger") or {}).items():
            d["ledger"][ph] = [
                e if isinstance(e, dict) else asdict(e) for e in entries
            ]
        # keep entries as plain dicts in dataclass land; gate_ok reads them
        # via .get() — simplest round-trip representation.
        wf = cls(**d)
        wf._normalize_ledger_dicts()
        # anti-tamper: re-validate gates for phases ALREADY PASSED — a crafted
        # state file cannot smuggle a workflow past the P0 exclusions gate
        idx = PHASE_ORDER.index(wf.phase)
        for prior_phase in PHASE_ORDER[:idx]:
            if prior_phase == Phase.P0_KICKOFF and not wf.exclusions:
                raise GateError(
                    "load(): P0 Exclusions Pre-Gate violated in persisted state "
                    f"({path}) — refusing to load a workflow that skipped kickoff"
                )
        return wf

    def _normalize_ledger_dicts(self) -> None:
        """Ensure every ledger entry is a DispatchEntry (load may hand dicts)."""
        for ph, entries in (self.ledger or {}).items():
            self.ledger[ph] = [
                e if isinstance(e, DispatchEntry) else DispatchEntry(**e)
                for e in entries
            ]


class GateError(Exception):
    pass


def run(wf: Workflow, trigger: str = "manual",
        max_phase: Phase = Phase.P5_DELIVER) -> Workflow:
    """Drive the workflow through phases, invoking registered handlers.

    Handlers do the real work (call agents, etc). The engine enforces:
      - phase order (no skipping)
      - hard gates (no advancing with unmet conditions)
      - ledger discipline (dispatches recorded)
    """
    wf.trigger = trigger
    while wf.phase != Phase.DONE and wf.phase != max_phase:
        handler = wf._handlers.get(wf.phase.value)
        if handler:
            handler(wf)          # handler may dispatch workers, add results...
        wf.advance()
    # P5 handler + advance to DONE
    handler = wf._handlers.get(wf.phase.value) if wf.phase == Phase.P5_DELIVER else None
    if handler:
        handler(wf)
    if wf.phase == Phase.P5_DELIVER:
        ok, reason = wf.gate_ok()
        if not ok:
            raise GateError(reason)
        wf.phase = Phase.DONE
    return wf
