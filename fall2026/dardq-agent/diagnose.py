#!/usr/bin/env python3
"""Why does the stage-1 agent lose on validation? Validation seeds only; test seeds are never touched."""
import json, random, statistics as st, sys
from multiprocessing import Pool
import agent as A
H = A.H; sys.path.insert(0, "../dardq-headroom"); from headroom_v3 import ci, gap

class Const(A.Selector):          # always the same rule, with the agent's own epochs and reward log
    def choose(self, ctx): return self.fixed
    def reward(self, obs): r = super().reward(obs); self.rs.append(r); return r

def job(a):
    fam, seed, mode, l = a
    names = A.TIERS["default"]["rules"]; cfg = A.CFGS["e25_x20"]; h = {}
    def mk(sc, s):
        if mode in names:
            p = Const(sc, s, "default", cfg, {}, {}, random.Random(0), True); p.fixed = names.index(mode); p.rs = []
        else:
            Q = A.load_agent("default", "e25_x20", l); p = A.Selector(sc, s, "default", cfg, Q, {}, random.Random(f"{seed}-{l}"), False)
        h["p"] = p; return p
    H.POLICIES["_d"] = mk
    r = H.simulate(fam, "_d", seed, refresh=0.5); p = h["p"]; log = p.log
    return dict(f=fam, s=seed, m=mode, l=l, p99=r["p99_ms"], loss=r["loss_pct"], moves=r["moves"], rew=st.mean(p.rs) if mode in names else None,
                sw=sum(x != y for x, y in zip(log, log[1:])) / len(log), share={(names + ["keep"])[i]: log.count(i) / len(log) for i in set(log)})

if __name__ == "__main__":
    names = A.TIERS["default"]["rules"]; m = lambda x: st.mean(x)
    with Pool(12) as P:
        R = P.map(job, [(f, s, r, 0) for f in A.TRAIN_FAMILIES for s in A.VAL_SEEDS for r in names] +
                       [(f, s, "agent", l) for f in A.TRAIN_FAMILIES for s in A.VAL_SEEDS for l in range(1, 6)], chunksize=2)
    json.dump(R, open("runs/diagnose.json", "w"))
    rules = {(x["family"], x["rule"], x["seed"]): x["p99"] for x in json.load(open("runs/rule_tuning_default.json")) if x["scale"] == json.load(open("runs/rule_scales_default.json"))[x["rule"]]}
    print("1) Per workload: does the per-epoch reward rank constant rules as p99 does?")
    for f in A.TRAIN_FAMILIES:
        g = lambda r, k: m([k(x) for x in R if x["f"] == f and x["m"] == r])
        c, w = {r: g(r, lambda x: A.cost(x["p99"])) for r in names}, {r: g(r, lambda x: x["rew"]) for r in names}
        print(f"  {f:15s} best by p99: {min(c, key=c.get):10s} best by reward: {max(w, key=w.get):10s} | p99-cost {({k: round(v, 2) for k, v in c.items()})} | reward {({k: round(v, 1) for k, v in w.items()})}")
    print("2) Agent behaviour: switches per epoch, moves per run vs constant rules, shares")
    for f in A.TRAIN_FAMILIES:
        a = [x for x in R if x["f"] == f and x["m"] == "agent"]; sh = {}
        for x in a:
            for k, v in x["share"].items(): sh[k] = sh.get(k, 0) + v / len(a)
        print(f"  {f:15s} switch {m([x['sw'] for x in a]):.2f} moves {m([x['moves'] for x in a]):.0f} loss {m([x['loss'] for x in a]):.2f}% (greedy moves {m([x['moves'] for x in R if x['f']==f and x['m']=='greedy_cap']):.0f}, loss {m([x['loss'] for x in R if x['f']==f and x['m']=='greedy_cap']):.2f}%) "
              + ", ".join(f"{k} {v:.0%}" for k, v in sorted(sh.items(), key=lambda t: -t[1])))
    print("3) Validation gap vs greedy_cap and vs the workload's best rule, per learner seed")
    B = json.load(open("runs/baselines_default.json"))["per_family"]
    for f in A.TRAIN_FAMILIES:
        for b in dict.fromkeys(("greedy_cap", B[f])):
            print(f"  {f:15s} vs {b:10s}", *["%.0f%% [%.0f, %.0f]" % tuple(100 * v for v in ci([gap(rules[f, b, x["s"]], x["p99"]) for x in R if x["f"] == f and x["m"] == "agent" and x["l"] == l], 2000)) for l in range(1, 6)], sep="  ")
