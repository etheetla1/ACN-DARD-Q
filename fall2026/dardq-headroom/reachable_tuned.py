#!/usr/bin/env python3
"""Tuned-tier part of PLAN_REACHABLE.md. Usage: reachable_tuned.py tune | run   (after agent.py tune-rules --tier tuned)"""
import itertools, json, os, statistics, sys
from multiprocessing import Pool
import reachable as X
V, O, H, A = X.V, X.O, X.H, X.A
TUNED = os.path.join(V.HERE, "results", "reach_tuned_measured.json")
GRID = list(itertools.product((0.1, 0.2, 0.5, 1.0), (1.0, 0.85)))                 # window, keep
RULES = A.TIERS["tuned"]["rules"]
X.SPAN["stale_t"] = (0.15, 0.05)

class ReachT(X.Reach):
    every = 0.05
    def __init__(self, sc, seed):
        super().__init__(sc, seed); self.rules = [c(sc, seed) for c in A.tuned_rules("tuned").values()]
    def decide(self, obs):
        if self.info != "measured": return super().decide(obs)
        r = O.aligned(obs["hist"], self.window, 0.09) or self.rates(obs, self.window)[0]
        if r is None: return None
        cur, al = obs["assign"], obs["alive"]; new = H.RuleOracle.decide(self, dict(obs, future=lambda w: r))
        return new if self.keep == 1.0 or H.score(self.sc, r, new, al, cur)[0] < self.keep * H.score(self.sc, r, cur, al, cur)[0] else None

def job(a):
    s, n, info, c = a
    H.POLICIES["_y"] = A.tuned_rules("tuned")[info] if info in RULES else type("ReachT_", (ReachT,), dict(info=info, window=c[0], keep=c[1]))
    r = H.simulate(s, "_y", n, refresh=0.1, rep=1)
    return dict(s=s, n=n, info=info, c=c, p99=r["p99_ms"], loss=r["loss_pct"], moves=r["moves"])

if __name__ == "__main__":
    if sys.argv[1] == "tune":
        with Pool(12) as p: R = p.map(job, [(s, n, "measured", c) for s in A.TRAIN_FAMILIES for n in range(101, 116) for c in GRID], chunksize=2)
        m = lambda c: statistics.mean(A.cost(x["p99"]) for x in R if tuple(x["c"]) == c)
        for c in sorted(GRID, key=m): print(c, round(m(c), 3))
        json.dump(min(GRID, key=m), open(TUNED, "w")); sys.exit()
    S, scen, mc = range(531, 561), V.GATED + ["burst_rand2"], json.load(open(TUNED))
    cols = ["future", "stale_t", "measured"]
    todo = [(s, n, r, None) for s in scen for n in S for r in RULES] + [(s, n, r, mc if r == "measured" else (0.1, 0.85)) for s in scen for n in S for r in cols]
    with Pool(12) as p: R = p.map(job, todo, chunksize=2)
    open(os.path.join(V.HERE, "results", "reachable_tuned.jsonl"), "w").writelines(json.dumps(x) + "\n" for x in R)
    D = {}
    for x in R: D.setdefault(x["s"], {}).setdefault(x["info"], {})[x["n"]] = (x["p99"], x["loss"])
    print("measured setting", mc, "\n\n| workload | best rule | p99 | " + " | ".join(f"{c} p99 | gap" for c in cols) + " |\n" + "|---" * 9 + "|")
    V.table(D, scen, RULES, cols)
