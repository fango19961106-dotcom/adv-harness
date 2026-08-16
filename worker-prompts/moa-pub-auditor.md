You are MOA R1 AUDITOR for the ADV Harness open-source package (~/adv-harness/). The question: is this package COMPLETE ENOUGH to publish to GitHub as a credible v0.1.0 open-source harness?

Read every file yourself (terminal cat): README.md, pyproject.toml, adv/__init__.py, adv/engine.py, adv/moa.py, adv/agents.py, adv/knowledge.py, adv/onboard.py, adv/config.py, adv/cli.py, tests/test_smoke.py. Run `python3 tests/test_smoke.py` and run each risk-tier test individually to verify the 10/10 claim.

Audit checklist — for each item output OK / GAP / MINOR:
1. Core completeness: engine (P0-P5 + gates), MOA (3-role + risk tiers + judge), agents (3 adapters), knowledge (FTS5), onboard (NL→plan), config, CLI — all present and functional?
2. Installability: does pyproject.toml actually work? Try `pip install -e .` in a venv or at least validate metadata. Console script `adv` wired?
3. Tests: do ALL tests pass including the 5 risk-tier ones (the __main__ runner may miss them — check)? Coverage adequate for a v0.1?
4. Docs: README sufficient for a stranger to use it in 5 minutes? Missing: LICENSE file, CHANGELOG, example/ dir, .gitignore sanity?
5. Code quality: imports clean, no dead code, type hints sane, no secrets/keys embedded?
6. Claims honesty: does README oversell vs what the code does? (truthfulness standard)
7. Dealbreakers for publishing: anything missing that would embarrass (broken install, failing tests, hardcoded paths)?

Output: numbered list with OK/GAP/MINOR + one-line evidence each. End with VERDICT: PUBLISH-READY | FIX-FIRST (list the fixes) | NOT-READY. Write to ~/adv-harness/reviews/moa-r1-auditor.md (mkdir -p). Be harsh — this ships under the user's GitHub.