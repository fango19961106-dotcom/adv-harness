# Changelog

## 0.1.0 (2026-08-16)
- P0-P5 workflow engine with hard gates (exclusions pre-gate, dispatch ledger,
  truth stamps, R3 ruling, truthfulness statement)
- MOA adversarial review gate: 3-role blind triad + evidence closure + judge,
  risk-tiered funnel (low=1 reviewer / medium=2 / high=full triad, unknown->high)
- Pluggable agent adapters: Shell (any CLI agent), OpenAI-compatible, Fn
- FTS5 knowledge store: findings, dead ends, patterns — compounds across runs
- One-sentence onboarding: natural language -> archetype-mapped plan
- CLI: adv init | onboard | run | review | search | status
- Zero dependencies (stdlib only)
