#!/usr/bin/env python3
"""Apply the PLAN.md kill rule to runs/test_default.jsonl (written by agent.py eval). Usage: score.py"""
import json, os, statistics as st, sys
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.join(HERE, "..", "dardq-headroom"))
from headroom_v3 import A, ci, gap
COUNTED = ["shift2", "unequal2", "fail3", "burst_per2", "burst_rand2"]
B = json.load(open(os.path.join(A.OUT, "baselines_default.json")))
D, L, S = {}, {}, {}
for r in map(json.loads, open(os.path.join(A.OUT, "test_default.jsonl"))):
    k = (r["condition"], r["family"], r["policy"], r["lseed"]); D.setdefault(k, {})[r["seed"]] = r["p99_ms"]; L.setdefault(k, []).append(r["loss_pct"])
    if r["policy"] == "agent_bandit":
        for a, v in r["action_share"].items(): S.setdefault(k[:2], {}).setdefault(a, []).append(v)
assert all(len(v) == 30 for v in D.values()), "incomplete test runs"
wins = {l: [] for l in range(1, 6)}
for cond in A.TEST_CONDITIONS:
    for name, pick in (("primary", lambda f: B["single"]), ("secondary", lambda f: B["per_family"].get(f, B["single"]))):
        print(f"\n## {cond}, vs {name} baseline\n\n| workload | rule | rule p99 / loss | agent p99 / loss | random p99 | " + " | ".join(f"gap L{l} [95% CI]" for l in wins) + " |\n" + "|---" * 10 + "|")
        for f in COUNTED + [x for x in A.TRAIN_FAMILIES if x not in COUNTED]:
            b = D[cond, f, pick(f), 0]; cells = []
            for l in wins:
                a = D[cond, f, "agent_bandit", l]; m, lo, hi = ci([gap(b[n], a[n]) for n in sorted(b)])
                ok = m >= .10 and lo > 0; cells.append(f"{100*m:.0f}% [{100*lo:.0f}, {100*hi:.0f}]{' **yes**' if ok else ''}")
                if ok and cond == "std" and name == "primary" and f in COUNTED: wins[l].append(f)
            ag = [st.median(D[cond, f, "agent_bandit", l].values()) for l in wins]
            print(f"| {f}{'' if f in COUNTED else ' (not counted)'} | {pick(f)} | {st.median(b.values()):.1f} / {st.mean(L[cond, f, pick(f), 0]):.2f}% | {st.median(ag):.1f} / "
                  f"{st.mean(st.mean(L[cond, f, 'agent_bandit', l]) for l in wins):.2f}% | {st.median(D[cond, f, 'agent_random', 1].values()):.1f} | " + " | ".join(cells) + " |")
print("\n## What the agent picks (standard condition, mean share)\n")
for f in COUNTED: print(f"- {f}: " + ", ".join(f"{a} {100*sum(v)/150:.0f}%" for a, v in sorted(S["std", f].items(), key=lambda x: -sum(x[1]))[:4]))
n = sum(len(w) >= 2 for w in wins.values())
print(f"\nWins per learner seed: {wins}\n\n**Kill rule: {'PASS' if n >= 3 else 'FAIL'}** ({n} of 5 learner seeds win in >= 2 counted workloads; 3 needed)")
