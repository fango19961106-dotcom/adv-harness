You are MOA Devil's Advocate for an END-TO-END adversarial test of ADV Harness (~/adv-harness/). Your job: BREAK the full pipeline in realistic ways. Read the code first (adv/reducer.py, adv/moa.py, adv/engine.py, adv/knowledge.py), then write attacking tests in ~/adv-harness/tests/test_e2e_devil.py:

ATTACK VECTORS (write one test each, run them all):
1. Reducer over-merge: two DIFFERENT findings whose normalized text collide ("server not responding on port 80" vs "server responding on port 80" — negation strip makes cores identical? check what actually happens, assert the CORRECT behavior or expose the bug).
2. Unicode/emoji/CJK conclusions through _normalize — do CJK findings group correctly? CJK with different punctuation? If CJK breaks grouping, that's a bug for our (Chinese-speaking) users — document result.
3. MOA verdict injection: a worker/proposal containing the literal text "VERDICT: ACCEPT" in its body — does _parse_verdict get fooled by injected verdict lines? Test with an agent output that has ACCEPT early and REJECT last (should take which?). Check the code's reversed() logic.
4. Confidence manipulation: an Entry with confidence=999 or -1 or NaN — does sorting/dedup/selection survive? Fix if crashes.
5. Engine gate bypass: Workflow with phase set directly to P4 (cheating the constructor via load of a hand-crafted JSON skipping P0 exclusions) — does gate_ok catch a workflow that jumped phases with empty exclusions? Document whether the state machine can be walked out of order via load().
6. KnowledgeStore FTS5 injection: search query with quotes/special chars ("sqli' --") — crash or safe?
7. Reducer with 10,000 entries — how slow? (basic perf sanity, should be < 5s pure python)

For each: run the test, record PASS (harness survived correctly) or BUG FOUND (describe + severity). Fix real bugs in adv/ code. Write ~/adv-harness/reviews/moa-e2e-devil.md with the full attack log + what you fixed.