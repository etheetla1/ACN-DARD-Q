#!/usr/bin/env python3
"""opt_slow_sf with refresh-aligned rate estimates: the control in PLAN_HEADROOM_V3.md. Usage: opt_aligned.py selftest | tune | report"""
import itertools, json, os, statistics, sys
from multiprocessing import Pool
import headroom_v3 as V
H, A = V.H, V.A
TUNED = os.path.join(V.HERE, "results", "opt_aligned_tuned.json")
ROWS = os.path.join(V.HERE, "results", "v3_aligned.jsonl")
GRID = list(itertools.product((0.25, 0.5), (0.5, 1.0, 1.5), (0.95, 0.85)))      # every, window, move only if score < keep * current

def aligned(hist, window, shortest=0.4):
    """Per-flow Mb/s between two counter refreshes at least `window` s apart (else the longest span), or None."""
    ref = [b for a, b in zip(hist, hist[1:]) if a[1] != b[1]]                   # first snapshot that shows each refresh
    if len(ref) < 2: return None
    b = ref[-1]; a = next((x for x in reversed(ref) if b[0] - x[0] >= window - 0.06), ref[0])
    if b[0] - a[0] < shortest: return None                                      # snapshots are 50 ms apart: short spans are noisy
    k = H.PKT_BITS * 1e-6 / (b[0] - a[0])
    return [(y - x) * k for x, y in zip(a[1], b[1])]

class OptAligned(H.Policy):
    every, window, keep, search, smart_fo = 0.5, 1.0, 0.95, True, True
    def rates(self, obs, window):
        r, l = super().rates(obs, window)
        return aligned(obs["hist"], self.window) or r, l                        # start of run: the ordinary estimate
    def decide(self, obs):
        r, _ = self.rates(obs, self.window)
        if r is None: return None
        cur, al = obs["assign"], obs["alive"]
        new = H.best_assign(self.sc, r, cur, al)
        return new if H.score(self.sc, r, new, al, cur)[0] < self.keep * H.score(self.sc, r, cur, al, cur)[0] else None

def make(c): return type("OptAligned_", (OptAligned,), dict(every=c[0], window=c[1], keep=c[2]))

def job(a):
    s, c, n = a; H.POLICIES["_al"] = make(c)
    r = H.simulate(s, "_al", n, refresh=0.5)
    return dict(scenario=s, policy="opt_aligned", cfg=c, seed=n, p99=r["p99_ms"], loss=r["loss_pct"])

def selftest():
    # 10 pkt per 10 ms flow; counters refresh at irregular times; the estimate must be within 10% of truth where plain differencing is not
    R, t, seen = [0.0, 0.5, 0.63, 1.13, 1.63], 0.0, 0
    hist = [(k * 0.05, [round(1000 * max(x for x in R if x <= k * 0.05 + 1e-9))], {"A": 0}) for k in range(38)]
    true = 1000 * H.PKT_BITS * 1e-6
    assert abs(aligned(hist, 1.0)[0] / true - 1) < 0.1, aligned(hist, 1.0)
    assert aligned(hist[:5], 1.0) is None
    print("selftest ok")

if __name__ == "__main__":
    cmd = sys.argv[1]
    if cmd == "selftest": selftest()
    elif cmd == "tune":
        with Pool(12) as p: rows = p.map(job, [(s, c, n) for s in A.TRAIN_FAMILIES for c in GRID for n in A.VAL_SEEDS], chunksize=2)
        m = lambda c: statistics.mean(A.cost(x["p99"]) for x in rows if tuple(x["cfg"]) == c)
        for c in sorted(GRID, key=m): print(c, round(m(c), 3))
        old = json.load(open(os.path.join(A.OUT, "rule_tuning_default.json"))); sc = json.load(open(os.path.join(A.OUT, "rule_scales_default.json")))
        for r in V.RULES: print(r, round(statistics.mean(A.cost(x["p99"]) for x in old if x["rule"] == r and x["scale"] == sc[r]), 3))
        json.dump(min(GRID, key=m), open(TUNED, "w"))
    else:
        c = json.load(open(TUNED))
        with Pool(12) as p: rows = p.map(job, [(s, c, n) for s in H.SCENARIOS for n in V.SEEDS], chunksize=2)
        open(ROWS, "w").writelines(json.dumps(r) + "\n" for r in rows)
        D = {}
        for r in list(map(json.loads, open(V.OUT))) + rows: D.setdefault(r["scenario"], {}).setdefault(r["policy"], {})[r["seed"]] = (r["p99"], r["loss"])
        print("opt_aligned", c, "\n\n| workload | best old rule | p99 | opt_aligned p99 | gap [CI] | selector p99 | gap [CI] | oracle_now p99 | gap [CI] |")
        V.table(D, H.SCENARIOS, V.RULES, ["opt_aligned"] + V.BOUNDS)
        print("\n| workload | opt_aligned as the baseline | p99 | selector p99 | gap [CI] | oracle_now p99 | gap [CI] |")
        V.table(D, H.SCENARIOS, ["opt_aligned"], V.BOUNDS)
        print("\n| workload | best rule incl. opt_aligned | p99 | selector p99 | gap [CI] | oracle_now p99 | gap [CI] |")
        V.table(D, H.SCENARIOS, V.RULES + ["opt_aligned"], V.BOUNDS)
