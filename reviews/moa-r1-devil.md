# MOA R1 — Devil's Advocate Review

**Target:** adv-harness v0.1.0 pre-publication
**Role:** Devil's Advocate — find every reason NOT to publish
**Date:** 2026-08-16
**Method:** Read every file, ran every test, simulated stranger clone experience

---

## VERDICT: FIX-FIRST

Three KILL-level bugs. The repo crashes on the first non-trivial command a user tries (`adv onboard`). The test runner silently lies. There is no LICENSE file. Publishing as-is = embarrassment.

---

## ATTACK 1: "Broken on arrival" — KILL

**`adv review` with zero config:** SURVIVE (barely). `config.py` defaults to `http://localhost:11434/v1` (ollama). If ollama isn't running, `OpenAICompatAgent.run()` catches the connection error and returns `VERDICT: REJECT\nREASON: agent error: ...`. The gate returns `accepted: False` and exits 1. No traceback — graceful degradation. This is actually fine.

**`adv onboard` with zero config:** KILL. `onboard.py:41` calls `PLAN_PROMPT.format(archetypes=..., request=...)`. The PLAN_PROMPT template (line 28-35) contains a literal JSON example: `{"understood": "<one-line restatement>", ...}`. Python's `str.format()` interprets `{"understood": ...}` as a format field named `"understood"` → `KeyError: '"understood"'`. The `onboard()` function is **100% broken for every input, every agent, every config**. It has never worked.

Additionally, `parse_plan()` line 48 calls `json.loads()` but `json` is never imported at module level (only locally inside `json_dumps_archetypes()` at line 56, which is a separate function scope). So even if the `.format()` bug were fixed, `json.loads` would `NameError`. Two bugs stacked on top of each other.

**`adv init`:** SURVIVE. Works fine, creates workspace.

**`--dry-run` or demo mode:** WOUND. Does not exist. No way to try the harness without a running agent backend. For a "zero-dependency" library, having no offline demo mode means the first impression is either a crash or a silent REJECT.

---

## ATTACK 2: "Test runner lies" — KILL

`tests/test_smoke.py` `__main__` block is at **line 67**. The 5 new risk-tier tests are defined at **lines 70-114** — AFTER the `__main__` block. In Python, when run as `python3 tests/test_smoke.py`, the `if __name__ == "__main__"` block executes top-to-bottom and hits the for-loop at line 67 **before** the `def` statements at lines 70+ are reached.

**Result:** `python3 tests/test_smoke.py` runs only 5 tests and prints "all smoke tests passed". The 5 new risk-tier tests are silently skipped. `pytest` sees all 10 (correct), but the README tells users to run `python3 tests/test_smoke.py` — which lies.

Evidence:
```
$ python3 tests/test_smoke.py
  ✓ test_engine_gates
  ✓ test_exclusions_gate_blocks
  ✓ test_knowledge_roundtrip
  ✓ test_moa_split_goes_to_judge
  ✓ test_moa_unanimous_accept
all smoke tests passed

$ python3 -m pytest tests/ -q
..........    [100%]
10 passed
```

5 tests silently vanished. A stranger who follows the README gets a false green light.

---

## ATTACK 3: "Zero-config promise is fake" — WOUND

README says: *"Any OpenAI-compatible endpoint (ollama / vllm / API) or any CLI agent works as the reviewer backend."* and the default is ollama localhost. `config.py:8` comment: `"works out of the box if installed"`.

The "box" = a machine with ollama running `qwen3:8b`. This is maybe 2% of GitHub visitors. The other 98% get silent REJECTs from every gate call. Not a crash, but the harness appears to "work" while actually rejecting everything — which is worse than crashing. A user would think the harness is broken (it's rejecting everything!) when actually the agent backend isn't running.

**Fix:** README needs a prominent "Quick Start" that shows `ADV_AGENT='shell:echo VERDICT: ACCEPT'` or similar zero-infrastructure demo, and a note that the default ollama endpoint requires `ollama serve + ollama pull qwen3:8b`.

---

## ATTACK 4: "Empty husk" — WOUND

The harness is a **schema, not a harness**. What can a user actually DO today?

- `adv init` → creates an empty SQLite DB ✓
- `adv review "proposal" --risk low` → sends to agent, gets verdict ✓ (if agent running)
- `adv onboard "request"` → **crashes** (Attack 1)
- `adv run <name>` → calls `cli.py` which... has no implementation. `cli.py:35` says `sub.add_parser("run", ...)` with `p_run.add_argument("name")` but the dispatch block at `elif args.cmd == "run":` **does not exist**. The `run` subcommand is registered but never handled. `adv run anything` → no output, no error, exit 0. Silent no-op.
- `adv search` → works ✓
- `adv status` → works ✓
- `build_workflow()` in `onboard.py` creates a Workflow with P0 and P5 handlers but NO P1-P4 handlers. Calling `run(wf)` would advance through all phases with no actual work — every gate passes vacuously (no workers dispatched = no running workers = ledger gate OK; no results = truth gate OK; no results = review gate OK). It's a no-op that calls `deliver_fn` at the end.
- No example scripts, no demos, no `examples/` directory.

**Honest assessment:** The MOA gate works and is useful standalone. The workflow engine is a state machine skeleton with no built-in execution. The onboarding is broken. This is a **library of components**, not a working harness. The README oversells it.

---

## ATTACK 5: "Version 0.1.0 with no LICENSE/CHANGELOG" — KILL

- **No LICENSE file.** `pyproject.toml` says `license = {text = "MIT"}` and classifiers include `License :: OSI Approved :: MIT License`. But there is no `LICENSE` file in the repo. Without the file, the license grant is incomplete — technically "all rights reserved". Nobody can legally use, fork, or redistribute it. This is the #1 GitHub publishing checklist item.
- **No CHANGELOG.** Not critical for 0.1.0 (first release), but expected.
- **No `__version__` in `__init__.py`?** Actually it IS there: `__version__ = "0.1.0"`. SURVIVE.

---

## ATTACK 6: "Unproven claims" — WOUND

README: *"Derived from a production system with 60+ real engagements (security auditing) and 20 workflow archetypes of process research."*

This is technically true — the *concepts* were derived from BBP workflow experience. But the **harness code itself** has never run a real engagement. The onboard function has never successfully executed (Attack 1). No workflow has ever been run through the engine with real handlers. The MOA gate has only been tested with `FnAgent` stubs.

The README should say "derived from" not "derived from a production system" — the current phrasing implies this code is battle-tested. It isn't. It's a fresh extraction that has never been used in production.

---

## ATTACK 7: Everything else

### 7a: Chinese comments in critical paths — SURVIVE (minor)

`onboard.py:17-24` — ARCHETYPES dict has Chinese descriptions:
```python
"A2": "periodic-sweep: 定期掃一個 surface，報告變化",
"A3": "batch-transform: 大量輸入 → 標準化輸出",
```
These get sent to the agent as part of PLAN_PROMPT. International users' agents will receive Chinese text they may not understand. Should be English descriptions. Not a crash, but unprofessional for an international GitHub release.

### 7b: `config.py` uses `eval()` for `fn` agent type — WOUND

`config.py:38`: `return FnAgent(eval(cfg["fn"]))  # trusted local config only`

The comment says "trusted local config only" but a malicious `agent.json` dropped in a project directory would execute arbitrary Python. If someone runs `adv` inside an untrusted repo (common in security tooling), this is an RCE vector. Should at least warn in README, or better, remove the `fn` type entirely (it's not documented anywhere).

### 7c: `.gitignore` missing `.pytest_cache/` — SURVIVE (minor)

`.gitignore` has `__pycache__/` but not `.pytest_cache/`. If someone runs `pytest` then `git add -A`, `.pytest_cache/` gets committed. Not tracked currently (not in repo), but a trap for contributors.

### 7d: `worker-prompts/` and `reviews/` directories are untracked — SURVIVE

These are local working files (including this review). Should be in `.gitignore` or just not committed.

### 7e: Git history secrets check — SURVIVE

`git log -p` reviewed. Only 2 commits. No API keys, no secrets, no sensitive data in history. Clean.

### 7f: `adv run` CLI command is a dead registration — WOUND

`cli.py:27-28`: `p_run = sub.add_parser("run", ...)` registers the `run` subcommand, but there is no `elif args.cmd == "run":` handler in the dispatch chain. `adv run myworkflow` silently does nothing (exit 0, no output). A user would think it ran.

### 7g: README example uses undefined `agent` variable — WOUND

README line 8-9:
```python
from adv.onboard import onboard
plan = onboard(agent, "every Friday parse sales orders from email into a spreadsheet")
```
`agent` is never defined. The README never shows `agent = load_agent()` or `agent = OpenAICompatAgent(...)`. A user copy-pasting the README example gets `NameError`.

### 7h: `pyproject.toml` project URL points to a different repo — SURVIVE

`[project.urls] Research = "https://github.com/fango19961106-dotcom/agent-knowledge-graph"` — this points to the knowledge graph repo, not adv-harness. Not wrong (it's a "Research" link) but the repo itself has no homepage URL. Minor.

---

## SUMMARY TABLE

| # | Attack | Severity | Detail |
|---|--------|----------|--------|
| 1 | `onboard()` 100% broken (KeyError + missing json import) | **KILL** | Every call crashes, never worked |
| 2 | `__main__` test runner skips 5/10 tests | **KILL** | README instructs `python3 tests/test_smoke.py` → lies |
| 5 | No LICENSE file despite MIT claim | **KILL** | Legally unusable |
| 4 | `adv run` command = silent no-op (no handler) | WOUND | Registered but never dispatched |
| 3 | Zero-config promise → silent REJECTs (not crashes) | WOUND | Needs demo mode or clearer docs |
| 6 | "Derived from production system" overstates maturity | WOUND | Code never ran a real engagement |
| 7a | Chinese in ARCHETYPES sent to agent | SURVIVE | Unprofessional for intl release |
| 7b | `eval()` in config.py fn agent type | WOUND | RCE via malicious agent.json |
| 7c | `.pytest_cache/` not in .gitignore | SURVIVE | Minor trap |
| 7f | `adv run` dead registration | WOUND | Silent no-op |
| 7g | README example uses undefined `agent` | WOUND | Copy-paste → NameError |

---

## MINIMAL FIX LIST (must do before publish)

1. **Add `LICENSE` file** (MIT text, standard)
2. **Fix `onboard.py` PLAN_PROMPT**: escape `{` and `}` in the JSON template as `{{` and `}}`, OR switch from `.format()` to `.replace()` / f-string with safe delimiters. Also add `import json` at module level (line 3).
3. **Fix `test_smoke.py` `__main__`**: move the `if __name__ == "__main__"` block to the END of the file (after all `def test_*`), or use `pytest.main()` instead.
4. **Fix `cli.py`**: either implement the `run` subcommand handler or remove it from the parser.
5. **Fix README example**: define `agent` before `onboard(agent, ...)`. Add a one-liner demo mode: `ADV_AGENT='shell:echo VERDICT: ACCEPT' adv review "test" --risk low`.
6. **Translate ARCHETYPES descriptions to English** in `onboard.py:17-24`.
7. **Add `.pytest_cache/` to `.gitignore`**.
8. **Soften README claim**: "Derived from concepts proven in 60+ real engagements" instead of "Derived from a production system with 60+ real engagements".

Optional but recommended:
- Add `CHANGELOG.md` (even if just "v0.1.0 — initial extraction")
- Remove `eval()` fn agent type from `config.py` or add a security warning
- Add `examples/` with one working end-to-end workflow