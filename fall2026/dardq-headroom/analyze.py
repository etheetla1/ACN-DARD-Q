#!/usr/bin/env python3
"""Headroom table from results/matrix.jsonl.
Metric: p99 one-way delay with lost packets counted as infinite (so >1% loss => p99 = inf).
Best rule = rule with the lowest median p99 across seeds (ties: lower mean loss).
Gap(bound) = paired per-seed (rule - bound) / rule; inf rule vs finite bound = 100%; both inf = 0%.
CI = 95% bootstrap over seeds. Headroom counts if the CI's lower end >= 10%.
Usage: analyze.py results/matrix.jsonl > RESULTS_table.md
"""
import json, math, random, statistics, sys
from collections import defaultdict

RULES = ["direct", "ecmp", "old_agent", "greedy", "greedy_cap", "greedy_fast", "local", "hula", "opt_measured", "opt_slow", "opt_fast", "opt_fast_sf", "opt_slow_sf"]
BOUNDS = ["rule_oracle", "oracle_now", "oracle"]

R = defaultdict(dict)
for line in open(sys.argv[1]):
    r = json.loads(line); R[(r["scenario"], r["policy"])][r["seed"]] = r

def med(xs): return statistics.median(xs)
def f(x): return "inf" if math.isinf(x) else f"{x:.1f}"
def gap(a, b):
    if math.isinf(a): return 0.0 if math.isinf(b) else 1.0
    if math.isinf(b): return -1.0
    return (a - b) / a
def boot(xs, n=4000, rng=random.Random(0)):
    m = sorted(statistics.mean(rng.choices(xs, k=len(xs))) for _ in range(n))
    return statistics.mean(xs), m[int(0.025 * n)], m[int(0.975 * n)]

scen = sorted({s for s, _ in R}, key=lambda s: ["equal2", "shift2", "burst_rand2", "burst_per2", "unequal2", "fail3", "leafspine_asym"].index(s))
print("## Per-policy medians over seeds (p99 ms with loss = inf | loss % | p99 of delivered ms)\n")
pols = RULES + BOUNDS
print("| scenario | " + " | ".join(pols) + " |"); print("|---" * (len(pols) + 1) + "|")
for s in scen:
    cells = []
    for p in pols:
        d = R[(s, p)].values()
        cells.append(f"{f(med([x['p99_ms'] for x in d]))} / {statistics.mean([x['loss_pct'] for x in d]):.1f}% / {f(med([x['p99_delivered_ms'] for x in d]))}")
    print(f"| {s} | " + " | ".join(cells) + " |")

print("\n## Headroom over the best rule (paired gaps, mean [95% CI])\n")
print("| scenario | best rule | its p99 (median) | rule_oracle | oracle_now | oracle | >=10%? |")
print("|---|---|---|---|---|---|---|")
for s in scen:
    best = min(RULES, key=lambda p: (med([x["p99_ms"] for x in R[(s, p)].values()]),
                                     statistics.mean([x["loss_pct"] for x in R[(s, p)].values()])))
    seeds = sorted(R[(s, best)])
    row, verdict = [], []
    for b in BOUNDS:
        g = [gap(R[(s, best)][n]["p99_ms"], R[(s, b)][n]["p99_ms"]) for n in seeds]
        m, lo, hi = boot(g)
        row.append(f"{100*m:.0f}% [{100*lo:.0f}, {100*hi:.0f}]")
        if lo >= 0.10: verdict.append(b)
    print(f"| {s} | {best} | {f(med([x['p99_ms'] for x in R[(s, best)].values()]))} | " + " | ".join(row) +
          f" | {', '.join(verdict) or 'no'} |")

print("\n## Today's greedy (split_agent) vs the best rule\n")
print("| scenario | greedy p99 (median) | greedy loss | best rule | gap greedy->best rule |")
print("|---|---|---|---|---|")
for s in scen:
    best = min(RULES, key=lambda p: (med([x["p99_ms"] for x in R[(s, p)].values()]),
                                     statistics.mean([x["loss_pct"] for x in R[(s, p)].values()])))
    g = [gap(R[(s, "greedy")][n]["p99_ms"], R[(s, best)][n]["p99_ms"]) for n in sorted(R[(s, best)])]
    m, lo, hi = boot(g)
    print(f"| {s} | {f(med([x['p99_ms'] for x in R[(s, 'greedy')].values()]))} | "
          f"{statistics.mean([x['loss_pct'] for x in R[(s, 'greedy')].values()]):.1f}% | {best} | {100*m:.0f}% [{100*lo:.0f}, {100*hi:.0f}] |")
