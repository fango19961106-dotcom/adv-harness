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
    risk_tier: str = "high"
    r1_votes: dict = field(default_factory=dict)
    r1_reasons: dict = field(default_factory=dict)
    r2_closure: str = ""
    r3_ruling: str = ""
    timestamp: float = field(default_factory=time.time)
    record_id: str = field(default_factory=lambda: uuid.uuid4().hex[:8])

    @property
    def accepted(self) -> bool:
        if self.r3_ruling:
            return self.r3_ruling.upper().startswith("ACCEPT")
        return bool(self.r1_votes) and all(
            v.startswith("ACCEPT") for v in self.r1_votes.values()
        )


RISK_TIERS = {
    # funnel design (from enterprise practice): cheap paths for low-risk,
    # full adversarial triad only for irreversible/high-stakes actions
    "low": [Role.AUDITOR],              # read-only, format transforms, pure functions
    "medium": [Role.AUDITOR, Role.STEWARD],  # writes inside workspace, new files
    "high": [Role.AUDITOR, Role.STEWARD, Role.DEVIL],  # delete, external send, irreversible
}

RISK_CLASSIFIER_PROMPT = (
    "You are the RISK TRIAGE. Classify this proposal into one risk tier.\n"
    "low  = read-only / pure transform / no state change\n"
    "medium = writes new state inside a workspace / reversible\n"
    "high = deletes data, sends anything externally, or is otherwise irreversible\n"
    "Output EXACTLY: RISK: low|medium|high then REASON: <one line>\n\nPROPOSAL:\n{proposal}"
)


def classify_risk(proposal: str, agent: Optional[AgentAdapter] = None) -> str:
    """Auto-classify risk tier. Falls back to 'high' (safest) when unsure."""
    if agent is None:
        return "high"            # no classifier configured -> full triad, always
    out = agent.run(RISK_CLASSIFIER_PROMPT.format(proposal=proposal[:1500]))
    for line in (out or "").splitlines():
        if line.strip().upper().startswith("RISK:"):
            tier = line.split(":", 1)[1].strip().lower()
            if tier in RISK_TIERS:
                return tier
    return "high"


class MOAGate:
    """Fully-autonomous adversarial review gate — risk-tiered (funnel design).

    Usage:
        gate = MOAGate(agent=ShellAgent())          # or any AgentAdapter
        record = gate.review("Move notes/x.md -> knowledge/findings/")
        if record.accepted: execute()

    Risk tiers:
        risk="low"    -> Auditor only            (1 agent call)
        risk="medium" -> Auditor + Steward       (2 calls)
        risk="high"   -> full triad + Devil      (3 calls, + closer/judge on split)
        risk="auto"   -> classify with triage agent first (default when classifier set)
    """

    def __init__(self, agent: AgentAdapter, closer_agent: Optional[AgentAdapter] = None,
                 triage_agent: Optional[AgentAdapter] = None):
        self.agent = agent
        self.closer_agent = closer_agent or agent
        self.triage_agent = triage_agent

    def _parse_verdict(self, out: str) -> str:
        for line in (out or "").splitlines()[::-1]:
            if line.strip().upper().startswith("VERDICT:"):
                v = line.split(":", 1)[1].strip().upper()
                return v if v.startswith("ACCEPT") or v.startswith("REJECT") else "UNPARSEABLE"
        return "UNPARSEABLE"

    def review(self, proposal: str, context: str = "",
               risk: str = "high") -> ReviewRecord:
        """risk: "low" | "medium" | "high" | "auto" (auto needs triage_agent)."""
        rec = ReviewRecord(proposal=proposal[:2000])
        ctx = f"\n\nCONTEXT:\n{context}" if context else ""

        if risk == "auto":
            risk = classify_risk(proposal, self.triage_agent)
        rec.risk_tier = risk if risk in RISK_TIERS else "high"

        # R1 — blind review, roles determined by risk tier (funnel)
        for role in RISK_TIERS[rec.risk_tier]:
            sysmsg = ROLE_PROMPTS[role]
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
