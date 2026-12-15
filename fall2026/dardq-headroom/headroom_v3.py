#!/usr/bin/env python3
"""Headroom per PLAN_HEADROOM_V3.md. Usage: headroom_v3.py run | report   (after agent.py tune-rules --tier default)"""
import glob, hashlib, json, math, os, random, statistics, sys
from multiprocessing import Pool
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [HERE, os.path.join(HERE, "..", "dardq-agent")]
import headroom_sim as H, agent as A

SIM_SHA = "c48c469f94b2448cfd60f8928182db0c0cd074a3b57bf0f080eb08466b88d540"
GATED = ["shift2", "unequal2", "fail3", "burst_per2"]
SEEDS = range(401, 431)
RULES = A.TIERS["default"]["rules"]
OUT = os.path.join(HERE, "results", "v3_default.jsonl")
MN = os.path.join(HERE, "..", "dardq-validate", "v3")

class TierSelector(H.RuleOracle):
    """RuleOracle restricted to the rules a default-tier agent may pick."""
    def __init__(self, sc, seed):
        super().__init__(sc, seed)
        self.rules = [c(sc, seed) for c in A.tuned_rules("default").values()]
H.POLICIES["tier_selector"] = TierSelector
BOUNDS = ["tier_selector", "oracle_now"]

def job(a):
    s, p, n = a
    r = A.run_one(s, n, "default", p)
    return dict(scenario=s, policy=p, seed=n, p99=r["p99_ms"], loss=r["loss_pct"])

def gap(a, b):
    if math.isinf(a): return 0.0 if math.isinf(b) else 1.0
    return -1.0 if math.isinf(b) else (a - b) / a

def ci(xs, n=10000):
    rng = random.Random(0)
    m = sorted(statistics.mean(rng.choices(xs, k=len(xs))) for _ in range(n))
    return statistics.mean(xs), m[int(.025 * n)], m[int(.975 * n)]

def table(D, scen, rules, bounds):
    """D[scenario][policy][seed] = (p99, loss)"""
    for s in scen:
        med = {p: (statistics.median(x[0] for x in D[s][p].values()), statistics.mean(x[1] for x in D[s][p].values()))
               for p in rules + bounds if p in D[s]}
        best = min((p for p in rules if p in med), key=med.get)
        row = []
        for b in bounds:
            m, lo, hi = ci([gap(D[s][best][n][0], D[s][b][n][0]) for n in sorted(D[s][best])])
            row.append(f"{med[b][0]:.1f} | {100*m:.0f}% [{100*lo:.0f}, {100*hi:.0f}]{' **yes**' if lo >= .10 else ''}")
        print(f"| {s} | {best} | {med[best][0]:.1f} | " + " | ".join(row) + " |")

def main():
    if sys.argv[1] == "run":
        assert hashlib.sha256(open(H.__file__, "rb").read()).hexdigest() == SIM_SHA, "not the validated simulator"
        assert os.path.exists(os.path.join(A.OUT, "rule_scales_default.json")), "tune the rules first"
        todo = [(s, p, n) for s in H.SCENARIOS for p in RULES + BOUNDS for n in SEEDS]
        with Pool(12) as pool: rows = pool.map(job, todo, chunksize=2)
        with open(OUT, "w") as f: f.writelines(json.dumps(r) + "\n" for r in rows)
        return
    D = {}
    for r in map(json.loads, open(OUT)): D.setdefault(r["scenario"], {}).setdefault(r["policy"], {})[r["seed"]] = (r["p99"], r["loss"])
    assert all(len(D[s][p]) == len(SEEDS) for s in H.SCENARIOS for p in RULES + BOUNDS)
    print("## Simulator, tuned rules, seeds 401-430 (first four rows decide)\n")
    print("| workload | best rule | p99 ms | selector p99 | selector gap [95% CI] | oracle_now p99 | oracle_now gap [95% CI] |\n" + "|---" * 7 + "|")
    table(D, GATED + [s for s in H.SCENARIOS if s not in GATED], RULES, BOUNDS)
    M = {}
    for f in glob.glob(os.path.join(MN, "*.json")):
        r = json.load(open(f))
        M.setdefault(r["scenario"], {}).setdefault(r["policy"], {}).setdefault(r["seed"], []).append((r["p99_ms"], r["loss_pct"]))
    for s in M:
        for p in M[s]: M[s][p] = {n: tuple(statistics.mean(v) for v in zip(*x)) for n, x in M[s][p].items()}   # mean of the 2 repeats
    print("\n## Mininet, untuned rules, seeds 31-60 (2 repeats averaged)\n")
    print("| workload | best rule | p99 ms | oracle_now p99 | oracle_now gap [95% CI] |\n" + "|---" * 5 + "|")
    table(M, GATED, [p for p in RULES + ["opt_fast"]], ["oracle_now"])

if __name__ == "__main__": main()
