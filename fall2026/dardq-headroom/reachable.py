#!/usr/bin/env python3
"""PLAN_REACHABLE.md. Usage: reachable.py selftest | tune | run"""
import itertools, json, os, statistics, sys
from multiprocessing import Pool
import headroom_v3 as V, opt_aligned as O
H, A = V.H, V.A
TUNED = os.path.join(V.HERE, "results", "reach_measured.json")
GRID = list(itertools.product((0.05, 0.25, 0.5), (0.5, 1.0), (1.0, 0.85)))         # every, window, keep
SPAN = dict(past100=(0.1, 0.0), past500=(0.5, 0.0), stale=(0.75, 0.25))

def true_mean(sc, t, back, until):
    a, b = max(0, int((t - back) / H.DT)), max(1, int((t - until) / H.DT))
    return [sum(f["rate"][a:b]) / max(1, b - a) for f in sc.flows]

class Reach(V.TierSelector):
    info, window, keep = "future", 1.0, 1.0
    def decide(self, obs):
        real = obs["future"]
        if self.info == "measured":
            r = O.aligned(obs["hist"], self.window) or self.rates(obs, self.window)[0]
            if r is None: return None
        elif self.info in SPAN: r = true_mean(self.sc, obs["t"], *SPAN[self.info])
        else: r = real(0.25 if self.info == "future" else H.DT)
        cur, al = obs["assign"], obs["alive"]
        new = super().decide(dict(obs, future=lambda w: r))
        return new if H.score(self.sc, r, new, al, cur)[0] < self.keep * H.score(self.sc, r, cur, al, cur)[0] or self.keep == 1.0 else None

def job(a):
    s, n, info, c, rep = a
    if info in V.RULES: H.POLICIES["_x"] = A.tuned_rules("default")[info]
    elif info == "opt_aligned": H.POLICIES["_x"] = O.make(c)
    else: H.POLICIES["_x"] = type("Reach_", (Reach,), dict(info=info, every=c[0], window=c[1], keep=c[2]))
    r = H.simulate(s, "_x", n, refresh=0.5, rep=rep)
    return dict(s=s, n=n, info=info, c=c, rep=rep, p99=r["p99_ms"], loss=r["loss_pct"], moves=r["moves"])

def selftest():
    sc = H.Scenario("shift2", 1); h = 15.0
    assert true_mean(sc, h, 0.5, 0.0) == [f["rate"][0] for f in sc.flows]           # nothing after t leaks in
    assert abs(true_mean(sc, h + 0.5, 0.75, 0.25)[0] - (sc.flows[0]["rate"][0] + sc.flows[0]["rate"][-1]) / 2) < 1e-6
    a = job(("fail3", 1, "future", (0.05, 1.0, 1.0), 0)); H.POLICIES["_t"] = V.TierSelector
    assert a["p99"] == H.simulate("fail3", "_t", 1, refresh=0.5)["p99_ms"]           # rung 1 is the published bound
    sel = type("M", (Reach,), dict(info="measured"))(sc, 1)                         # measured must not call the truth
    def boom(w): raise AssertionError("measured read the truth")
    hist = [(k * 0.05, [k * 10] * 8, {l: k * 40 for l in sc.links}) for k in range(40)]
    sel.decide(dict(t=2.0, hist=hist, alive={l: True for l in sc.links}, assign=[0] * 8, future=boom, perf=None))
    print("selftest ok")

if __name__ == "__main__":
    cmd = sys.argv[1]
    if cmd == "selftest": selftest(); sys.exit()
    if cmd == "tune":
        with Pool(12) as p: R = p.map(job, [(s, n, "measured", c, 0) for s in A.TRAIN_FAMILIES for n in A.TRAIN_SEEDS for c in GRID], chunksize=4)
        m = lambda c: statistics.mean(A.cost(x["p99"]) for x in R if tuple(x["c"]) == c)
        for c in sorted(GRID, key=m): print(c, round(m(c), 3))
        json.dump(min(GRID, key=m), open(TUNED, "w")); sys.exit()
    S, mc, oc = range(501, 531), json.load(open(TUNED)), json.load(open(O.TUNED))
    rungs = ["future", "now", "past100", "past500", "stale"]
    todo = [(s, n, r, None, rep) for s in H.SCENARIOS for n in S for r in V.RULES for rep in (0, 1)]
    todo += [(s, n, "opt_aligned", oc, rep) for s in H.SCENARIOS for n in S for rep in (0, 1)]
    todo += [(s, n, r, (0.05, 1.0, k), 1) for s in H.SCENARIOS for n in S for r in rungs for k in (1.0, 0.85)]
    todo += [(s, n, "measured", mc, 1) for s in H.SCENARIOS for n in S]
    with Pool(12) as p: R = p.map(job, todo, chunksize=4)
    open(os.path.join(V.HERE, "results", "reachable.jsonl"), "w").writelines(json.dumps(x) + "\n" for x in R)
    D = {s: {} for s in H.SCENARIOS}; rules = V.RULES + ["opt_aligned"]; r0 = {}
    for x in R:
        if x["info"] in rules and x["rep"] == 0: r0[x["s"], x["n"], x["info"]] = (x["p99"], x["loss"]); continue
        name = x["info"] + (" m" if x["info"] in rungs and x["c"][2] < 1 else ""); D[x["s"]].setdefault(name, {})[x["n"]] = (x["p99"], x["loss"])
    for s in D: D[s]["hindsight"] = {n: D[s][min(rules, key=lambda q: r0[s, n, q])][n] for n in S}
    cols = [r + v for r in rungs for v in ("", " m")] + ["measured", "hindsight"]
    print("measured setting", mc, "\n\n| workload | best rule | p99 | " + " | ".join(f"{c} p99 | gap" for c in cols) + " |\n" + "|---" * (3 + 2 * len(cols)) + "|")
    V.table(D, V.GATED + ["burst_rand2", "equal2", "leafspine_asym"], rules, cols)
