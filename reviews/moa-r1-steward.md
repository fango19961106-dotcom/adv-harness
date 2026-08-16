# MOA R1 STEWARD — ADV Harness Publication Review

Angle: Fit with established structure + user experience.
Positioning: "The only agent harness with a built-in adversarial review gate", easy-first (n8n's learning curve = the market), derived from agent-knowledge-graph.

---

## Findings

1. **GAP — No LICENSE file.** pyproject.toml declares `license = {text = "MIT"}` but there is no LICENSE file in the repo root. Legally this means "all rights reserved" — nobody can use, fork, or distribute it. Must-have for v0.1.

2. **GAP — README quick-start code is not runnable by hand.** The first code block uses `agent` and `OpenAICompatAgent(...)` without defining `agent` first. A stranger copy-pasting gets `NameError: name 'agent' is not defined`. The Install section below it uses `ADV_AGENT='shell:claude -p {prompt}'` which assumes claude CLI is installed. Neither path works for a first-time clone.

3. **GAP — Zero-config demo does not exist.** The easy-first positioning ("onboarding in minutes") is not backed by any demo that works with ZERO configuration. config.py defaults to `http://localhost:11434/v1` (ollama) — most GitHub visitors don't run ollama. `adv review "test" --risk low` with no agent configured will crash on connection. No `--demo` or `--dry-run` flag, no example/ directory with a self-contained workflow. The first-5-minutes UX is: clone → error.

4. **GAP — onboard.py has no executor.** `onboard()` returns a plan dict. `build_workflow()` creates a Workflow but registers only P0 (no-op) and P5 (deliver_fn passed by caller). There is no example showing how to wire P1-P4. A stranger cannot go from "one sentence" to "something ran" — the harness is a schema, not a runnable demo. The hero promise ("one sentence → plan") stops at the plan; nothing executes.

5. **GAP — No CHANGELOG.md.** Standard OSS furniture for a versioned release. v0.1.0 with no changelog is a minor red flag for early adopters evaluating maturity.

6. **MINOR — test_smoke.py __main__ runner only runs 5 of 10 tests.** The `__main__` loop iterates `globals()` sorted alphabetically. The 5 risk-tier tests (`test_moa_risk_*`) are defined AFTER the `__main__` block, so they are not in scope when the loop runs. pytest catches all 10, but `python3 tests/test_smoke.py` reports "all smoke tests passed" while only running 5. Misleading for anyone using the documented test command.

7. **OK — Repo structure matches Python conventions.** Flat layout (adv/ package), tests/ dir, pyproject.toml with console script, .gitignore covers __pycache__/*.db/.git. No src/ layout but flat is fine for a single-package repo.

8. **OK — pyproject.toml is correct and installable.** Metadata complete, `adv = "adv.cli:main"` console script wired, zero dependencies (stdlib only). `pip install -e .` would work.

9. **OK — Sibling repo linked.** pyproject.toml `[project.urls] Research = "https://github.com/fango19961106-dotcom/agent-knowledge-graph"`. README mentions "20 workflow archetypes" and engine.py references the archetypes file. Terminology consistent (P0-P5, MOA, archetypes A2/A3/A4 etc.).

10. **OK — README story matches positioning.** "The only agent harness with a built-in adversarial review gate" is the hero line. Risk-tiered funnel, exclusions pre-gate, dispatch ledger, truth stamps, dead-end registry — all match the battle-tested system narrative. The "Why" section is compelling.

11. **OK — .github/ CI absent but deferrable.** No .github/workflows/. Nice-to-have for v0.1 but not a blocker — tests are zero-dependency and trivially runnable. Add CI in v0.2.

12. **MINOR — No CONTRIBUTING.md or issue templates.** Deferrable for v0.1, but a CONTRIBUTING stub ("fork → branch → pytest → PR") costs 10 minutes and signals seriousness.

13. **MINOR — Chinese comments in archetype descriptions.** onboard.py ARCHETYPES dict has Chinese descriptions (e.g. "定期掃一個 surface，報告變化"). Not a blocker but international users will find it odd in a public repo. English translations or bilingual would be better.

14. **MINOR — README "derived from a production system with 60+ real engagements" could be misread.** The harness code is a fresh extraction, not the production system itself. The wording is defensible but a footnote clarifying "derived from" vs "is" would be more precise.

---

## VERDICT: FIX-FIRST

Must fix before publishing:
1. Add LICENSE file (MIT full text) — without it, nobody can legally use it
2. Fix README quick-start to be copy-paste runnable (define `agent` or use `from adv.config import load_agent; agent = load_agent()`)
3. Add a zero-config demo: either `adv demo` command using FnAgent stubs, or an `examples/` script that runs end-to-end with no external agent
4. Fix test_smoke.py __main__ to run all 10 tests (move risk-tier tests above __main__ or use pytest discovery)

Deferrable to v0.2:
- CHANGELOG.md, CONTRIBUTING.md, .github/CI, issue templates, English archetype descriptions