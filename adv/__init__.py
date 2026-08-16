#!/usr/bin/env python3
"""
ADV Harness — adversarial workflow engine for AI agents.

The only agent harness with a built-in adversarial review gate (MOA):
every workflow runs through P0-P5 phases, every irreversible decision
passes a 3-role blind review, and knowledge accumulates across runs.

Quick start:
    from adv import Workflow, run
    
    wf = Workflow(
        name="friday-orders",
        description="Every Friday: parse sales inbox orders into spreadsheet",
    )
    result = run(wf, trigger="schedule:friday-17:00")
"""
from .engine import Workflow, Phase, run
from .moa import MOAGate, ReviewRecord
from .agents import AgentAdapter, ShellAgent
from .knowledge import KnowledgeStore
from .reducer import Reducer, Entry, ReduceReport

__version__ = "0.1.0"
__all__ = [
    "Workflow", "Phase", "run",
    "MOAGate", "ReviewRecord",
    "AgentAdapter", "ShellAgent",
    "KnowledgeStore",
    "Reducer", "Entry", "ReduceReport",
]
