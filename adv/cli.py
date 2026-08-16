#!/usr/bin/env python3
"""ADV CLI — one-command harness operations.

    adv init                  create ./adv/ workspace (knowledge.db + state)
    adv onboard "<request>"   one sentence -> workflow plan (uses config agent)
    adv run <name>            run a registered workflow through P0-P5
    adv review "<proposal>"   push a proposal through the MOA gate
    adv search <query>        BM25 search over accumulated knowledge
    adv status                list workflows + knowledge stats
"""
import argparse, json, os, sys

def workspace() -> str:
    return os.environ.get("ADV_HOME", "./adv")

def main():
    ap = argparse.ArgumentParser(prog="adv", description=__doc__)
    sub = ap.add_subparsers(dest="cmd", required=True)

    sub.add_parser("init", help="create ./adv workspace")
    p_on = sub.add_parser("onboard", help="one sentence -> workflow plan")
    p_on.add_argument("request")
    p_run = sub.add_parser("run", help="run a workflow")
    p_run.add_argument("name")
    p_rev = sub.add_parser("review", help="MOA-gate a proposal")
    p_rev.add_argument("proposal")
    p_rev.add_argument("--risk", default="high", choices=["low", "medium", "high", "auto"],
                       help="low=Auditor only, medium=+Steward, high=full triad (default), auto=triage first")
    p_se = sub.add_parser("search", help="search knowledge")
    p_se.add_argument("query", nargs="+")
    sub.add_parser("status")

    args = ap.parse_args()
    ws = workspace()

    if args.cmd == "init":
        os.makedirs(ws, exist_ok=True)
        from adv.knowledge import KnowledgeStore
        ks = KnowledgeStore(os.path.join(ws, "knowledge.db"))
        print(f"✓ workspace ready: {ws}/ (knowledge.db with {ks.count()} docs)")

    elif args.cmd == "onboard":
        from adv.onboard import onboard
        from adv.config import load_agent
        plan = onboard(load_agent(), args.request,
                       _ks_or_none(ws))
        print(json.dumps(plan, ensure_ascii=False, indent=1))

    elif args.cmd == "review":
        from adv.moa import MOAGate
        from adv.config import load_agent
        gate = MOAGate(agent=load_agent())
        rec = gate.review(args.proposal, risk=args.risk)
        print(json.dumps({"risk_tier": rec.risk_tier, "r1": rec.r1_votes,
                          "closure": rec.r2_closure[:200],
                          "ruling": rec.r3_ruling or "unanimous",
                          "accepted": rec.accepted}, ensure_ascii=False, indent=1))
        sys.exit(0 if rec.accepted else 1)

    elif args.cmd == "search":
        from adv.knowledge import KnowledgeStore
        ks = KnowledgeStore(os.path.join(ws, "knowledge.db"))
        for hit in ks.search(" ".join(args.query)):
            print(f"[{hit['kind']:8s}] {hit['title']}\n          {hit['snippet']}")

    elif args.cmd == "status":
        from adv.knowledge import KnowledgeStore
        ks = KnowledgeStore(os.path.join(ws, "knowledge.db"))
        states = [f for f in os.listdir(ws) if f.endswith(".json")]
        print(f"workflows: {len(states)}  knowledge docs: {ks.count()}")
        for f in states:
            d = json.load(open(os.path.join(ws, f)))
            print(f"  {d.get('name','?'):20s} phase={d.get('phase','?')} "
                  f"results={len(d.get('results', []))}")

def _ks_or_none(ws):
    try:
        from adv.knowledge import KnowledgeStore
        return KnowledgeStore(os.path.join(ws, "knowledge.db"))
    except Exception:
        return None

if __name__ == "__main__":
    main()
