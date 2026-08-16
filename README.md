# ADV Harness

**The agent harness with a built-in adversarial review gate.**

Every AI workflow runs through a P0→P5 state machine with hard gates. Every irreversible decision passes a 3-role blind review (Auditor / Steward / Devil's Advocate → evidence closure → judge). Knowledge accumulates across runs in an FTS5 store — run N is smarter than run 1.

Extracted from a production agent-orchestration system battle-tested on 60+ security engagements; the workflow-archetype taxonomy (20 archetypes) comes from that practice and is documented in the [research repo](https://github.com/fango19961106-dotcom/agent-knowledge-graph). The harness package itself is new code — v0.1 is the engine, gates, and knowledge layer; executors and industry packs land next.

```python
from adv import Workflow, Phase, run, MOAGate
from adv.agents import OpenAICompatAgent

agent = OpenAICompatAgent("http://localhost:11434/v1", "qwen3:8b")  # or any endpoint

# 1. describe the chore in one sentence
from adv.onboard import onboard
plan = onboard(agent, "every Friday parse sales orders from email into a spreadsheet")
# -> {"archetypes": ["A2","A3"], "missing": [...], "steps": [...], "schedule": "0 17 * * 5"}

# 2. gate any decision — risk-tiered funnel (cheap paths for low-risk)
gate = MOAGate(agent=OpenAICompatAgent("http://localhost:11434/v1", "qwen3:8b"))
rec = gate.review("delete stale notes/", risk="high")   # full triad + Devil
rec = gate.review("read config", risk="low")             # Auditor only (1 call)
rec = gate.review("anything", risk="auto")               # triage agent classifies first
rec.accepted  # True/False — unanimous or judge-ruled

# 3. workflows enforce their own gates (see tests + examples)
wf = Workflow(name="friday-orders", exclusions=["no writes to prod"])
wf.dispatch(Phase.P1_SURVEY, "W1", "inbox mapper")
wf.advance()  # raises if any worker still running / gate unmet
```

## Install (dev)

```bash
git clone <repo> && cd adv-harness
python3 tests/test_smoke.py     # zero-dependency smoke tests
ADV_AGENT='shell:claude -p {prompt}' python3 -m adv.cli review "your proposal"
```

Any OpenAI-compatible endpoint (ollama / vllm / API) or any CLI agent works as the reviewer backend. The harness doesn't care what runs your agents.

## Reducer: the deterministic middle layer

Between parallel workers and the expensive synthesis/review step, a pure-code
reducer deduplicates, validates, and structures the material — zero model calls:

```python
from adv.reducer import Reducer, Entry

rep = Reducer().run(worker_entries)
rep.summary()          # in=41 dropped=6 groups=34 contradictions=2
rep.prompt_material()  # clean input: strongest first, contradictions flagged last
```

- invalid entries dropped **and logged** (never silently swallowed)
- same-meaning conclusions grouped; "confirmed by N independent workers" is a free confidence signal
- contradictions (same fact, opposite polarity) **surfaced for the MOA gate** — not buried on page 30
- empty input -> explicit skip signal (no material, no hallucinated report)
- case-study numbers this design targets: −86% synthesis cost, −78% latency

## Why

Single agents mis-file, overclaim, and hallucinate phantom work. Blind adversarial triads with a Devil's Advocate don't. This harness makes that discipline a property of the *system*, not a habit of the operator.

- **Risk-tiered funnel** — low-risk actions get 1 reviewer, irreversible ones get the full adversarial triad; unknown risk defaults to HIGH (safest)
- **Exclusions Pre-Gate** — nothing dispatches before out-of-scope is extracted
- **Dispatch ledger** — phantom workers (post-compaction hallucination) become impossible
- **Truth stamps** — every result is PROVEN / PARTIAL / REFUTED before review
- **Dead-end registry** — killed approaches are never re-tested
- **Knowledge store** — findings, dead ends, and patterns compound across runs

## Layout

```
adv/
├── engine.py     P0-P5 state machine + hard gates
├── moa.py        3-role blind review → evidence closure → judge
├── agents.py     adapters: Shell / OpenAI-compat / Fn
├── knowledge.py  FTS5 knowledge store (findings/dead-ends/patterns)
├── onboard.py    one-sentence → archetype-mapped plan
├── config.py     zero-ceremony agent resolution (env > file > ollama default)
└── cli.py        adv init | onboard | run | review | search | status
```

MIT
