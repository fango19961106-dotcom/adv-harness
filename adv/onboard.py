"""Natural-language onboarding: one sentence -> a running workflow.

The easy-first entry point. User describes a repetitive chore in any
language; the planner maps it onto workflow archetypes, asks only the
missing questions, then registers P0/P5 handlers on a Workflow and runs
a dry-run for confirmation.
"""
from __future__ import annotations
import json
import re
from typing import Optional

from .engine import Workflow, Phase, run
from .agents import AgentAdapter
from .knowledge import KnowledgeStore

ARCHETYPES = {
    "A2": "periodic-sweep: 定期掃一個 surface，報告變化",
    "A3": "batch-transform: 大量輸入 → 標準化輸出",
    "A4": "adversarial-review: 輸出要被獨立審核",
    "A5": "monitor-escalate: 監控 + 超標升級",
    "A6": "reconciliation: 多源對數",
    "A7": "checklist: 合規/檢查表執行",
    "A10": "enrichment: 線索/資料豐化",
    "A11": "doc-assembly: 模板+數據 → 文件",
}

PLAN_PROMPT = """You are the WORKFLOW PLANNER.
User describes a repetitive chore. Map it to archetypes and list what's missing.

ARCHETYPES:
{archetypes}

USER SAYS (any language): {request}

Output STRICT JSON only (no markdown fences):
{"understood": "<one-line restatement>", "archetypes": ["A2","A3"], "missing": ["<q1>"], "steps": ["<s1>","<s2>"], "schedule": "<cron or manual>"}
"""


def parse_plan(agent: AgentAdapter, request: str) -> dict:
    prompt = (PLAN_PROMPT
              .replace("{archetypes}", json_dumps_archetypes())
              .replace("{request}", request))
    out = agent.run(prompt)
    m = re.search(r"\{[\s\S]*\}", out or "")
    if not m:
        return {"understood": request, "archetypes": [], "missing": ["could not parse plan"],
                "steps": [], "schedule": "manual"}
    try:
        return json.loads(m.group(0))
    except Exception:
        return {"understood": request, "archetypes": [], "missing": ["plan JSON invalid"],
                "steps": [], "schedule": "manual"}


def json_dumps_archetypes() -> str:
    import json
    return json.dumps(ARCHETYPES, ensure_ascii=False, indent=1)


def onboard(agent: AgentAdapter, request: str,
            ks: Optional[KnowledgeStore] = None) -> dict:
    """One sentence -> plan. Ask the missing questions. Returns the plan dict."""
    plan = parse_plan(agent, request)
    if ks:
        # bring prior knowledge to bear: same user did something similar?
        for tag in plan.get("archetypes", []):
            prior = ks.related(ARCHETYPES.get(tag, "")[:40])
            if prior:
                plan.setdefault("prior_knowledge", []).extend(prior[:3])
    return plan


def build_workflow(plan: dict, name: str,
                   execute_fn, deliver_fn) -> Workflow:
    """Turn a confirmed plan into a Workflow with P0/P5 wired."""
    wf = Workflow(name=name, description=plan.get("understood", ""),
                  scope=[{"item": s, "type": "step"} for s in plan.get("steps", [])],
                  exclusions=plan.get("exclusions", ["out of scope: unrelated systems"]))
    wf.on(Phase.P0_KICKOFF, lambda w: None)          # plan already done at onboard
    wf.on(Phase.P5_DELIVER, deliver_fn)
    return wf
