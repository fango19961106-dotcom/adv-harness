# MOA R1 Auditor Review — ADV Harness v0.1.0

**Auditor:** R1 Blind Audit
**Date:** 2026-08-17
**Target:** `~/adv-harness/` — open-source agent harness with adversarial review gate
**Method:** Read every file, ran all tests via pytest and `__main__`, attempted `pip install -e .`, analyzed imports

---

## Checklist

### 1. Core completeness — **OK**

All 8 modules present and functional:
- `engine.py` (154 lines): P0-P5 state machine, hard gates (exclusions pre-gate, ledger complete, verification log, truth stamps, R3 ruling, truthfulness stmt), `Workflow` dataclass with dispatch/advance/save/load, `run()` driver. Gates enforce correctly.
- `moa.py` (170 lines): 3-role blind review (Auditor/Steward/Devil), risk-tiered funnel (low=1 call, medium=2, high=3+judge), evidence closure on splits, judge ruling. `classify_risk()` with safe default to high.
- `agents.py` (76 lines): 3 adapters — `ShellAgent` (CLI), `OpenAICompatAgent` (HTTP), `FnAgent` (callable). All implement `.run(prompt) -> str`.
- `knowledge.py` (84 lines): FTS5 SQLite store, `add_finding/add_dead_end/add_pattern`, BM25 `search()`, `prior()`, `related()`. Works with tempfile in tests.
- `onboard.py` (80 lines): NL→plan via agent, archetype mapping (A2/A3/A4/A5/A6/A7/A10/A11), `build_workflow()` wires P0/P5.
- `config.py` (39 lines): env (`ADV_AGENT`) > config file > ollama default. Supports shell/openai/fn types.
- `cli.py` (84 lines): `adv init|onboard|run|review|search|status` — all subcommands wired.
- `__init__.py`: exports `Workflow, Phase, run, MOAGate, ReviewRecord, AgentAdapter, ShellAgent, KnowledgeStore`.

**Evidence:** All modules import cleanly, tests exercise engine gates, MOA triad, knowledge roundtrip, risk tiers.

### 2. Installability — **GAP (DEALBREAKER)**

`pip install -e .` **FAILS** with:
```
error: Multiple top-level packages discovered in a flat-layout: ['adv', 'reviews'].
```
The `reviews/` directory (where this audit file lives) is detected as a second package, causing setuptools to abort. The `pyproject.toml` does not specify `packages` explicitly, relying on auto-discovery which picks up both `adv/` and `reviews/`.

Secondary issues:
- `project.license` as TOML table is deprecated by setuptools (warning, not yet fatal, but will break by Feb 2027)
- License classifier `License :: OSI Approved :: MIT License` is deprecated alongside

**Evidence:** `pip install -e .` exit code 1, 54 lines of error output. Console script `adv` never tested because install failed.

### 3. Tests — **GAP**

**pytest: 10/10 PASS** — all tests green in 0.04s. Tests cover: engine gates, exclusions gate, MOA unanimous accept, MOA split→judge, knowledge roundtrip, risk tier low/medium/high, auto-classify, unknown-falls-to-high.

**BUT `python3 tests/test_smoke.py` only runs 5/10 tests** — the `if __name__ == "__main__"` block (line 65) iterates `globals()` at that point in the file. The 5 risk-tier tests (lines 72-114) are defined AFTER the `__main__` block, so they are not in `globals()` when the loop runs. The README claims `python3 tests/test_smoke.py` as the zero-dependency smoke test — a stranger running that command sees "all smoke tests passed" but only 5 tests actually ran.

**Evidence:** `python3 tests/test_smoke.py` prints 5 checkmarks. pytest collects and passes 10. The `__main__` block is at line 65; tests at lines 72-114 are unreachable from it.

### 4. Docs — **GAP**

- **README.md**: Well-written, covers what/why/install/quick-start/layout. A stranger can understand the concept in 5 minutes. However `git clone <repo>` is a placeholder — needs real URL before publishing.
- **LICENSE**: Missing. README says "MIT" at the bottom, `pyproject.toml` says `license = {text = "MIT"}`, but there is no LICENSE file. GitHub won't show the license badge. **Dealbreaker for open source.**
- **CHANGELOG**: Missing. Not critical for v0.1.0 but expected.
- **examples/ dir**: Missing. README has inline code snippets but no runnable example. A `examples/friday_orders.py` would help.
- **.gitignore**: Present and sane (`__pycache__/`, `*.pyc`, `*.db`, `.venv/`, `dist/`, `build/`, `*.egg-info/`).

**Evidence:** `ls` shows no LICENSE file. `cat LICENSE` returns "NO LICENSE".

### 5. Code quality — **MINOR**

Dead imports found:
- `adv/engine.py`: imports `os` (never used in code body), imports `Optional` from typing (never used)
- `adv/knowledge.py`: imports `json` (never used), imports `asdict` from dataclasses (never used)
- `adv/onboard.py`: imports `run` from engine (never called in code — only referenced in docstring), imports `Phase` (used: 2 refs in `build_workflow`)
- `adv/moa.py`: imports `Protocol` from typing (never used — `AgentAdapter` is imported from `agents.py` which already defines the Protocol)
- `adv/agents.py`: imports `Protocol` but defines `AgentAdapter` as a Protocol class (used), imports `json` (used in `OpenAICompatAgent`), imports `os` (used for `OPENAI_API_KEY`)

No secrets/keys embedded. No hardcoded paths. `max_tokens: 400` is a reasonable default. `config.py` uses `eval(cfg["fn"])` for fn-type agents but comments "trusted local config only" — acceptable for a harness but worth a warning in docs.

Type hints are mostly sane (`from __future__ import annotations` used everywhere). `dict[Phase, str]` on line 26 of engine.py requires Python 3.9+ (matches `requires-python = ">=3.9"`).

**Evidence:** AST analysis shows `os` 0 references, `Optional` 0 references, `json`/`asdict` 0 references in respective files.

### 6. Claims honesty — **OK (with MINOR caveat)**

README claims are accurate:
- "P0→P5 state machine with hard gates" — verified in engine.py
- "3-role blind review" — verified in moa.py
- "Risk-tiered funnel" — verified with tests
- "Exclusions Pre-Gate" — verified (gate_ok blocks P0 advance without exclusions)
- "Dispatch ledger" — verified (anti-phantom-worker)
- "Truth stamps" — verified (P3 gate checks PROVEN/PARTIAL/REFUTED)
- "Dead-end registry" — `dead_ends: list[str]` in Workflow, `add_dead_end()` in KnowledgeStore
- "Knowledge store FTS5" — verified with roundtrip test
- "60+ real engagements" — provenance claim, not testable, acceptable
- "Zero-dependency core" — `dependencies = []` in pyproject.toml, confirmed

Minor caveat: README says `python3 tests/test_smoke.py` runs "zero-dependency smoke tests" — technically true but only runs 5/10 tests due to the `__main__` ordering bug. Not dishonest, just buggy.

**Evidence:** Cross-checked every README bullet against code. All claims map to real implementations.

### 7. Dealbreakers for publishing — **GAP**

1. **`pip install -e .` is broken** — `reviews/` directory causes setuptools auto-discovery failure. Anyone who clones and installs gets an error. **Hard dealbreaker.**
2. **No LICENSE file** — cannot publish as open source without the actual license text. **Hard dealbreaker.**
3. **`__main__` test runner misses 5 tests** — `python3 tests/test_smoke.py` (the documented quick-start command) only runs 5/10. Not a lie but misleading. **Soft dealbreaker.**
4. **`pyproject.toml` license format deprecated** — will break by Feb 2027. Not immediate but sloppy for a fresh publish.

---

## Summary

| # | Item | Verdict | Evidence |
|---|------|---------|----------|
| 1 | Core completeness | OK | 8 modules, all functional, tests pass |
| 2 | Installability | GAP | `pip install -e .` fails — reviews/ dir breaks setuptools |
| 3 | Tests | GAP | pytest 10/10 pass, but `__main__` runner only runs 5/10 |
| 4 | Docs | GAP | No LICENSE file, no CHANGELOG, no examples/, README `<repo>` placeholder |
| 5 | Code quality | MINOR | Dead imports: os/Optional in engine.py, json/asdict in knowledge.py, run in onboard.py, Protocol in moa.py |
| 6 | Claims honesty | OK | All README claims map to real code; minor: `__main__` runner undercount |
| 7 | Dealbreakers | GAP | Broken install + missing LICENSE = cannot ship |

---

## VERDICT: FIX-FIRST

Must fix before publishing to GitHub:

1. **Add `packages = ["adv"]` to pyproject.toml `[tool.setuptools]` section** — fixes the `pip install -e .` failure from `reviews/` auto-discovery
2. **Create LICENSE file** with MIT license text — without this, it is not open source
3. **Move the `if __name__ == "__main__"` block to the END of test_smoke.py** — so `python3 tests/test_smoke.py` runs all 10 tests, not just 5
4. **Replace `git clone <repo>` in README** with the actual GitHub URL before publishing

Should fix (not blocking but embarrassing):

5. Update `project.license` in pyproject.toml to SPDX string: `license = "MIT"` and remove the deprecated classifier
6. Remove dead imports: `os`, `Optional` from engine.py; `json`, `asdict` from knowledge.py; `run` from onboard.py imports; `Protocol` from moa.py
7. Add a `CHANGELOG.md` with v0.1.0 entry
8. Add `examples/` directory with at least one runnable example (e.g., `examples/friday_orders.py`)
9. Add a warning about `eval()` in config.py fn-type agent in README or docstring

The code itself is solid — the architecture is clean, the tests are well-designed, and the claims are honest. The issues are all packaging/metadata, not core functionality. Fix items 1-4 and this is publishable.