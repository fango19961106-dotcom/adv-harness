You are MOA Auditor for an END-TO-END test of the ADV Harness (~/adv-harness/). The claim to verify: "the full pipeline works end-to-end" — worker entries → Reducer → MOA gate → engine gates → knowledge store.

Your job: actually EXECUTE the full flow with a scripted agent (no LLM needed) in a Python script, writing to a temp dir, and verify every stage behaves per spec.

Write a test script ~/adv-harness/tests/test_e2e_flow.py that:
1. Creates 8 fake worker Entries: 3 duplicates (same finding, diff confidence), 1 invalid (no evidence), 1 contradiction pair (X is vulnerable / X is not vulnerable), 1 unique finding, 1 more duplicate pair. 
2. Runs Reducer → assert: invalid dropped+logged, dup groups merged with N-confirmation annotation, contradiction surfaced, empty-input guardrail works (run again with []).
3. Feeds ONLY the contradiction + the top finding through MOAGate (risk="high") with a scripted FnAgent that REJECTS destructive/contradictory proposals and ACCEPTS clean ones → assert the contradiction path triggers closer+judge (split verdicts), the clean finding passes unanimous.
4. Runs a Workflow through P0→P2 with dispatch ledger discipline: dispatch W1, mark DONE with result_summary, advance, assert gate blocks when a worker is left running (create a second workflow to test the block).
5. Saves adjudicated findings to KnowledgeStore → search finds them by keyword, prior(ref) works.
6. Everything in temp dirs, no network, no LLM. Deterministic.

RUN the test. If it fails, fix adv/ code (not the test) until it passes. Then output: PASS/FAIL per stage + total assertions. Write test + results summary to ~/adv-harness/reviews/moa-e2e-auditor.md.