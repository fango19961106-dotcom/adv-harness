"""MOA gate: 3-role blind review + evidence closure + judge.

Fully agent-run quality gate (no human in loop). Replaces the
"10-second human confirm" with adversarial verification.
"""
from __future__ import annotations
import json, time, uuid
from dataclasses import dataclass, field, asdict
from typing import Optional, Protocol

from .agents import AgentAdapter


class Role:
    AUDITOR = "auditor"      # is it technically correct?
    STEWARD = "steward"      # does it fit established structure?
    DEVIL = "devil"          # argue it should DIE
    JUDGE = "judge"          # final ruling
    CLOSER = "closer"        # evidence closure on splits


ROLE_PROMPTS = {
    Role.AUDITOR: (
        "You are the AUDITOR. Question: is this proposal technically correct? "
        "Verify claims against any cited files. "
        "Output EXACTLY: VERDICT: ACCEPT|REJECT|ACCEPT-WITH-CONDITIONS then REASON: <one line>"
    ),
    Role.STEWARD: (
        "You are the STEWARD. Question: does this fit the established structure? "
        "Check conventions, past decisions, naming. "
        "Output EXACTLY: VERDICT: ACCEPT|REJECT|ACCEPT-WITH-CONDITIONS then REASON: <one line>"
    ),
    Role.DEVIL: (
        "You are the DEVIL'S ADVOCATE. Your job is to KILL this proposal. "
        "Find every reason it is wrong, redundant, duplicate, or harmful. "
        "Only if it survives you is it worthy. "
        "Output EXACTLY: VERDICT: ACCEPT|REJECT|ACCEPT-WITH-CONDITIONS then REASON: <one line>"
    ),
}

JUDGE_PROMPT = (
    "You are the JUDGE. Rule on this proposal.\n"
    "R1 votes: {votes}\nEvidence closure: {closure}\n"
    "A Devil kill is only overruled by NEW EVIDENCE, never by majority vote.\n"
    "Output EXACTLY: VERDICT: ACCEPT|REJECT then REASON: <one line>"
)

CLOSER_PROMPT = (
    "You are the EVIDENCE CLOSER. Reviewers split on:\n{votes}\n"
    "Settle it with FACTS — read the actual files/data. Arguments don't count; "
    "evidence does.\nOutput: CLOSURE: <the fact that settles it>"
)


@dataclass
class ReviewRecord:
    proposal: str
    r1_votes: dict = field(default_factory=dict)
    r1_reasons: dict = field(default_factory=dict)
    r2_closure: str = ""
    r3_ruling: str = ""
    timestamp: float = field(default_factory=time.time)
    record_id: str = field(default_factory=lambda: uuid.uuid4().hex[:8])

    @property
    def accepted(self) -> bool:
        return self.r3_ruling.upper().startswith("ACCEPT") or (
            not self.r3_ruling and all(v.startswith("ACCEPT") for v in self.r1_votes.values())
        )


class MOAGate:
    """Fully-autonomous adversarial review gate.

    Usage:
        gate = MOAGate(agent=ShellAgent())          # or any AgentAdapter
        record = gate.review("Move notes/x.md -> knowledge/findings/")
        if record.accepted: execute()
    """

    def __init__(self, agent: AgentAdapter, closer_agent: Optional[AgentAdapter] = None):
        self.agent = agent
        self.closer_agent = closer_agent or agent

    def _parse_verdict(self, out: str) -> str:
        for line in (out or "").splitlines()[::-1]:
            if line.strip().upper().startswith("VERDICT:"):
                v = line.split(":", 1)[1].strip().upper()
                return v if v.startswith("ACCEPT") or v.startswith("REJECT") else "UNPARSEABLE"
        return "UNPARSEABLE"

    def review(self, proposal: str, context: str = "") -> ReviewRecord:
        rec = ReviewRecord(proposal=proposal[:2000])
        ctx = f"\n\nCONTEXT:\n{context}" if context else ""

        # R1 — blind triad (each role sees ONLY the proposal, not the others)
        for role, sysmsg in ROLE_PROMPTS.items():
            out = self.agent.run(f"{sysmsg}{ctx}\n\nPROPOSAL:\n{proposal}")
            rec.r1_votes[role] = self._parse_verdict(out)
            rec.r1_reasons[role] = (out or "")[-300:]

        # R2 — evidence closure on any split
        verdicts = set(rec.r1_votes.values())
        if len(verdicts) > 1:
            out = self.closer_agent.run(
                CLOSER_PROMPT.format(votes=json.dumps(rec.r1_votes, indent=1)) + ctx
                + f"\n\nPROPOSAL:\n{proposal}"
            )
            rec.r2_closure = (out or "")[-500:]

            # R3 — judge
            out = self.agent.run(JUDGE_PROMPT.format(
                votes=json.dumps(rec.r1_votes), closure=rec.r2_closure))
            rec.r3_ruling = self._parse_verdict(out)

        return rec

    def review_to_file(self, proposal: str, path: str, context: str = "") -> ReviewRecord:
        rec = self.review(proposal, context)
        with open(path, "a") as f:
            f.write(json.dumps(asdict(rec), indent=1, ensure_ascii=False) + "\n")
        return rec
