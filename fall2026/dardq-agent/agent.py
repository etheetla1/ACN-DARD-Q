#!/usr/bin/env python3
"""Stage 1 learned agent for DARD-Q: a contextual-bandit RULE SELECTOR (plan: PLAN.md, fixed before training).

Every `epoch` seconds the agent reads measurable features, picks one of its tier's rules (or "keep"), and that
rule controls routing until the next epoch. Features use only port counters, the controller's own (stale)
flow counters and link up/down state. obs["perf"] (simulator ground truth) is read ONLY in reward().

Commands:
  tune-rules --tier T            pick each rule's knob scale on validation seeds (same budget as the agent: 4)
  train --tier T --cfg C --lseed L
  eval --tier T                  frozen agents + random selector + tuned rules on test seeds (opened once)
  selftest
"""
import argparse, glob, json, math, os, random, statistics, sys
from multiprocessing import Pool
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "dardq-headroom"))
import headroom_sim as H

TIERS = {
    "default": dict(refresh=0.5, rules=["ecmp", "greedy", "greedy_cap", "local", "hula", "opt_slow", "opt_slow_sf"]),
    "tuned": dict(refresh=0.1, rules=["ecmp", "greedy", "greedy_cap", "local", "hula", "opt_slow", "opt_slow_sf",
                                      "greedy_fast", "opt_fast", "opt_fast_sf"]),
}
TRAIN_FAMILIES = ["equal2", "shift2", "burst_rand2", "burst_per2", "fail3", "leafspine_asym"]
HELD_OUT = ["unequal2"]
TRAIN_SEEDS, VAL_SEEDS, TEST_SEEDS = range(101, 131), range(201, 211), range(301, 331)
TEST_CONDITIONS = {"std": {}, "shifted": dict(load=1.15, period=0.6, capB=7.5)}
CFGS = {"e25_x10": dict(epoch=0.25, eps=0.10), "e25_x20": dict(epoch=0.25, eps=0.20),
        "e50_x10": dict(epoch=0.50, eps=0.10), "e50_x20": dict(epoch=0.50, eps=0.20)}
SCALES = [0.5, 1.0, 1.5, 2.0]          # rule knob budget = 4, same as the agent's 4 configs
FEATURES = ["umax", "spread", "event", "change", "periodic"]
OUT = os.path.join(HERE, "runs")

def cost(p99):
    """Aggregate used for choosing rules/configs on validation: log of p99, with >1% loss (inf) as 1000 ms."""
    return math.log(min(p99, 1000.0))

# ---------------------------------------------------------------- rule knobs
def scaled(rule, scale):
    base = H.POLICIES[rule]
    if scale == 1.0: return base
    attrs = {}
    for a in ("every", "window", "cool"):
        if a in vars(base) or any(a in vars(c) for c in base.__mro__[1:-1]):
            v = getattr(base, a) * scale
            attrs[a] = max(0.05, v) if a == "every" else v
    return type(f"{base.__name__}_x{scale}", (base,), attrs)

def tuned_rules(tier):
    f = os.path.join(OUT, f"rule_scales_{tier}.json")
    sc = json.load(open(f)) if os.path.exists(f) else {}
    return {r: scaled(r, sc.get(r, 1.0)) for r in TIERS[tier]["rules"]}

# ---------------------------------------------------------------- features (measurable only)
def features(obs, sc, st, ablate=()):
    hist, t = obs["hist"], obs["t"]
    def at(back):           # newest snapshot at least `back` s old
        c = [x for x in hist if t - x[0] >= back - 1e-9]
        return c[-1] if c else None
    now, h01 = (hist[-1] if hist else None), at(0.1)
    umax = spread = 0.0
    if now and h01 and now[0] > h01[0]:
        k = H.PKT_BITS * 1e-6 / (now[0] - h01[0])
        u = [(now[2][l] - h01[2][l]) * k / sc.links[l] for l in sc.links]
        umax, spread = max(u), max(u) - min(u)
    alive = obs["alive"]
    key = tuple(sorted(l for l, v in alive.items() if not v))
    if key != st.setdefault("down_key", ()): st["down_key"], st["event_t"] = key, t   # start state: nothing down
    event = int(bool(key) or t - st.get("event_t", -99) < 2.0)
    change = 0
    a, b, c = at(0.0), at(0.5), at(1.0)
    if a and b and c and a[0] > b[0] > c[0]:
        r1 = [(x - y) / (a[0] - b[0]) for x, y in zip(a[1], b[1])]
        r0 = [(x - y) / (b[0] - c[0]) for x, y in zip(b[1], c[1])]
        tot = sum(r0) + sum(r1)
        change = int(tot > 0 and sum(abs(x - y) for x, y in zip(r1, r0)) / (tot / 2) > 0.3)
    periodic = 0
    first = [l for l in sc.links if sc.stage[l] == 0]
    series = [sum(x[2][l] for l in first) for x in hist]            # ~50 ms snapshots over the last <= 2 s
    d = [y - x for x, y in zip(series, series[1:])]
    if len(d) >= 30:
        m = statistics.mean(d); v = sum((x - m) ** 2 for x in d)
        if v > 0:
            ac = max(sum((d[i] - m) * (d[i + g] - m) for i in range(len(d) - g)) / v for g in range(5, 21))
            periodic = int(ac > 0.4)
    f = dict(umax=0 if umax < 0.7 else 1 if umax < 0.9 else 2 if umax < 1.0 else 3,
             spread=0 if spread < 0.15 else 1 if spread < 0.4 else 2,
             event=event, change=change, periodic=periodic)
    return "|".join(str(0 if n in ablate else f[n]) for n in FEATURES)

# ---------------------------------------------------------------- the selector
class Selector(H.Policy):
    every = 0.05
    def __init__(self, sc, seed, tier, cfg, Q, N, rng, learn, mode="bandit", ablate=()):
        super().__init__(sc, seed)
        rules = tuned_rules(tier)
        self.names = list(rules); self.rules = [rules[r](sc, seed) for r in self.names]
        self.K = len(self.rules) + 1                      # last action = keep current routing
        self.cfg, self.Q, self.N, self.rng, self.learn, self.mode, self.ablate = cfg, Q, N, rng, learn, mode, ablate
        self.a, self.ctx, self.e, self.p0, self.st, self.rt = None, None, -1, None, {}, {}
        self.log = []
    def start(self, alive): return self.rules[0].start(alive)
    @property
    def smart_fo(self):
        return self.a is not None and self.a < len(self.rules) and getattr(self.rules[self.a], "smart_fo", False)
    def failover(self, i, obs, opts):
        r = self.rules[self.a] if self.a is not None and self.a < len(self.rules) else H.Policy
        return r.failover(i, obs, opts) if r is not H.Policy else H.Policy.failover(self, i, obs, opts)
    def reward(self, obs):           # ground truth, training only
        p, q = obs["perf"], self.p0
        n = max(1, p["wn"] - q["wn"])
        return -((p["wsum"] - q["wsum"]) / n + 5000.0 * (p["lost"] - q["lost"]) / max(1.0, p["sent"] - q["sent"]))
    def choose(self, ctx):
        if self.mode == "random": return self.rng.randrange(self.K)
        if self.learn and self.rng.random() < self.cfg["eps"]: return self.rng.randrange(self.K)
        q = self.Q.get(ctx, [0.0] * self.K)               # 0 is optimistic (rewards are negative): try every action
        best = max(q); return self.rng.choice([i for i, v in enumerate(q) if v == best])
    def decide(self, obs):
        t = obs["t"]; e = int(t / self.cfg["epoch"]); self.search = False
        if e != self.e:
            self.e = e
            if self.learn and self.ctx is not None and self.mode == "bandit":
                r = self.reward(obs)
                q = self.Q.setdefault(self.ctx, [0.0] * self.K); n = self.N.setdefault(self.ctx, [0] * self.K)
                n[self.a] += 1; q[self.a] += (r - q[self.a]) / n[self.a]
            self.ctx = features(obs, self.sc, self.st, self.ablate)
            self.a = self.choose(self.ctx); self.rt = {}
            if self.learn: self.p0 = dict(obs["perf"])
            self.log.append(self.a)
        if self.a == len(self.rules): return None
        rule = self.rules[self.a]; d = int(t / rule.every)
        if self.rt.get(self.a) == d: return None
        self.rt[self.a] = d; self.search = rule.search    # the simulator charges the rule's search time to the controller
        return rule.decide(obs)

def run_one(family, seed, tier, policy, params=None, Q=None, cfg=None, rng=None, learn=False, mode="bandit", ablate=()):
    sc = H.Scenario(family, seed, **(params or {}))
    if policy == "agent":
        holder = {}
        def mk(sc_, seed_):
            holder["p"] = Selector(sc_, seed_, tier, cfg, Q, {} if not learn else holder["N"], rng, learn, mode, ablate)
            return holder["p"]
        holder["N"] = run_one.N if learn else {}
        H.POLICIES["_agent"] = mk
        r = H.simulate(family, "_agent", seed, sc=sc, refresh=TIERS[tier]["refresh"])
        acts = holder["p"].log
        r["action_share"] = {holder["p"].names[i] if i < len(holder["p"].names) else "keep": round(acts.count(i) / max(1, len(acts)), 3)
                             for i in set(acts)}
    else:
        H.POLICIES["_rule"] = tuned_rules(tier)[policy] if policy in TIERS[tier]["rules"] else H.POLICIES[policy]
        r = H.simulate(family, "_rule", seed, sc=sc, refresh=TIERS[tier]["refresh"])
    r["policy"] = policy
    return r

# ---------------------------------------------------------------- jobs
def _tune_job(a):
    tier, rule, scale, fam, seed = a
    H.POLICIES["_r"] = scaled(rule, scale)
    r = H.simulate(fam, "_r", seed, sc=H.Scenario(fam, seed), refresh=TIERS[tier]["refresh"])
    return dict(tier=tier, rule=rule, scale=scale, family=fam, seed=seed, p99=r["p99_ms"], loss=r["loss_pct"])

def tune_rules(tier, jobs):
    todo = [(tier, r, s, f, n) for r in TIERS[tier]["rules"] for s in SCALES for f in TRAIN_FAMILIES for n in VAL_SEEDS]
    with Pool(jobs) as p: rows = p.map(_tune_job, todo, chunksize=4)
    json.dump(rows, open(os.path.join(OUT, f"rule_tuning_{tier}.json"), "w"))
    best = {}
    for r in TIERS[tier]["rules"]:
        best[r] = min(SCALES, key=lambda s: (statistics.mean(cost(x["p99"]) for x in rows if x["rule"] == r and x["scale"] == s), abs(s - 1)))
    json.dump(best, open(os.path.join(OUT, f"rule_scales_{tier}.json"), "w"), indent=1)
    # best single fixed rule (primary baseline) and best rule per family, both on validation seeds
    tuned = [x for x in rows if x["scale"] == best[x["rule"]]]
    single = min(best, key=lambda r: statistics.mean(cost(x["p99"]) for x in tuned if x["rule"] == r))
    per_fam = {f: min(best, key=lambda r: statistics.mean(cost(x["p99"]) for x in tuned if x["rule"] == r and x["family"] == f))
               for f in TRAIN_FAMILIES}
    json.dump(dict(single=single, per_family=per_fam, scales=best), open(os.path.join(OUT, f"baselines_{tier}.json"), "w"), indent=1)
    print(tier, "scales", best, "single", single, "per_family", per_fam)

def train(tier, cfg_name, lseed):
    cfg = CFGS[cfg_name]
    rng = random.Random(f"learner-{tier}-{cfg_name}-{lseed}")
    Q, N = {}, {}
    run_one.N = N
    eps = [(f, s) for f in TRAIN_FAMILIES for s in TRAIN_SEEDS]; rng.shuffle(eps)
    curve = []
    for j, (fam, seed) in enumerate(eps):
        params = dict(load=rng.uniform(0.85, 1.05), period=rng.uniform(0.8, 1.5))   # test values (1.15, 0.6) excluded
        r = run_one(fam, seed, tier, "agent", params, Q, cfg, rng, learn=True)
        curve.append(dict(i=j, family=fam, seed=seed, p99=r["p99_ms"], loss=r["loss_pct"]))
    json.dump(dict(tier=tier, cfg=cfg_name, lseed=lseed, Q=Q, N=N, curve=curve),
              open(os.path.join(OUT, f"agent_{tier}_{cfg_name}_L{lseed}.json"), "w"))
    return f"{tier} {cfg_name} L{lseed}: {len(Q)} contexts"

def _train_job(a): return train(*a)

def load_agent(tier, cfg_name, lseed):
    d = json.load(open(os.path.join(OUT, f"agent_{tier}_{cfg_name}_L{lseed}.json"))); return d["Q"]

def _eval_job(a):
    tier, cond, fam, seed, pol, cfg_name, lseed, mode, ablate = a
    params = TEST_CONDITIONS.get(cond, {})
    if pol == "agent":
        Q = load_agent(tier, cfg_name, lseed) if mode == "bandit" else {}
        rng = random.Random(f"eval-{tier}-{cond}-{fam}-{seed}-{lseed}-{mode}")
        r = run_one(fam, seed, tier, "agent", params, Q, CFGS[cfg_name], rng, learn=False, mode=mode, ablate=ablate)
    else:
        r = run_one(fam, seed, tier, pol, params)
    r.update(tier=tier, condition=cond, family=fam, seed=seed, policy=pol if pol != "agent" else f"agent_{mode}",
             cfg=cfg_name, lseed=lseed, ablate=list(ablate))
    return r

def run_jobs(todo, out, jobs):
    with Pool(jobs) as p, open(out, "a") as f:
        for i, r in enumerate(p.imap_unordered(_eval_job, todo, chunksize=2)):
            f.write(json.dumps(r) + "\n"); f.flush()
            if i % 200 == 0: print(f"{i + 1}/{len(todo)}", file=sys.stderr, flush=True)

def selftest():
    sc = H.Scenario("equal2", 1)
    assert features(dict(hist=[], t=1.0, alive={l: True for l in sc.links}), sc, {}) == "0|0|0|0|0"
    st = {}
    f = features(dict(hist=[], t=5.0, alive={**{l: True for l in sc.links}, "A": False}), sc, st)
    assert f.split("|")[2] == "1", f
    assert features(dict(hist=[], t=5.0, alive={l: True for l in sc.links}), sc, {}, ablate=("umax",)) == "0|0|0|0|0"
    # bandit update moves Q toward the reward; leakage guard: features() never touches obs["perf"]
    import inspect
    assert "perf" not in inspect.getsource(features)
    assert scaled("greedy", 2.0).window == 3.0 and scaled("opt_fast", 0.5).every == 0.05
    # periodic must fire on a 1 s square wave and stay off for steady load, with the real ~52 ms snapshot cycle
    def wave(f):
        h, c = [], 0.0
        for k in range(39): c += f(k * 0.052); h.append((k * 0.052, [0] * len(sc.flows), {l: c for l in sc.links}))
        return features(dict(hist=h, t=h[-1][0], alive={l: True for l in sc.links}), sc, {}).split("|")[4]
    noise = random.Random(0)
    assert wave(lambda t: 100.0 * (t % 1.0 < 0.5)) == "1" and wave(lambda t: 50 + noise.gauss(0, 5)) == "0"
    # the agent pays the same controller time as the rule it picked
    s3 = H.Scenario("fail3", 101); sel = Selector(s3, 101, "default", CFGS["e25_x10"], {}, {}, random.Random(0), False)
    for name in ("opt_slow", "greedy"):
        sel.choose = lambda ctx, i=sel.names.index(name): i; sel.e = -1
        sel.decide(dict(t=5.0, hist=[], alive={l: True for l in s3.links}, assign=[0] * 8)); assert sel.search == (name == "opt_slow"), name
    r = run_one("equal2", 101, "default", "agent", {}, {}, CFGS["e25_x10"], random.Random(0), learn=False)
    assert r["loss_pct"] < 1 and r["action_share"], r
    print("selftest ok")

def main():
    ap = argparse.ArgumentParser(); sp = ap.add_subparsers(dest="cmd", required=True)
    t = sp.add_parser("tune-rules"); t.add_argument("--tier"); t.add_argument("--jobs", type=int, default=12)
    t = sp.add_parser("train"); t.add_argument("--tier"); t.add_argument("--jobs", type=int, default=12)
    t.add_argument("--cfgs", default=",".join(CFGS)); t.add_argument("--lseeds", default="1,2,3,4,5")
    v = sp.add_parser("validate"); v.add_argument("--tier"); v.add_argument("--jobs", type=int, default=12)
    e = sp.add_parser("eval"); e.add_argument("--tier"); e.add_argument("--jobs", type=int, default=12)
    e.add_argument("--ablation", action="store_true")
    sp.add_parser("selftest")
    a = ap.parse_args(); os.makedirs(OUT, exist_ok=True)
    if a.cmd == "selftest": return selftest()
    if a.cmd == "tune-rules": return tune_rules(a.tier, a.jobs)
    if a.cmd == "train":
        todo = [(a.tier, c, int(l)) for c in a.cfgs.split(",") for l in a.lseeds.split(",")]
        with Pool(min(a.jobs, len(todo))) as p:
            for m in p.imap_unordered(_train_job, todo): print(m, flush=True)
        return
    if a.cmd == "validate":       # choose the agent config on validation seeds (train families only)
        todo = [(a.tier, "std", f, s, "agent", c, l, "bandit", ()) for c in CFGS for l in range(1, 6)
                for f in TRAIN_FAMILIES for s in VAL_SEEDS]
        out = os.path.join(OUT, f"validate_{a.tier}.jsonl"); open(out, "w").close(); run_jobs(todo, out, a.jobs)
        rows = [json.loads(x) for x in open(out)]
        best = min(CFGS, key=lambda c: statistics.median(
            statistics.mean(cost(x["p99_ms"]) for x in rows if x["cfg"] == c and x["lseed"] == l) for l in range(1, 6)))
        json.dump(dict(cfg=best), open(os.path.join(OUT, f"agent_cfg_{a.tier}.json"), "w")); print("best cfg", best)
        return
    if a.cmd == "eval":
        cfg = json.load(open(os.path.join(OUT, f"agent_cfg_{a.tier}.json")))["cfg"]
        fams = TRAIN_FAMILIES + HELD_OUT
        if a.ablation:
            todo = [(a.tier, c, f, s, "agent", cfg, l, "bandit", (g,)) for g in FEATURES for c in TEST_CONDITIONS
                    for f in fams for s in TEST_SEEDS for l in range(1, 6)]
            # shortcut: ablated agents reuse the full agent's Q-table with one feature zeroed at decision time,
            # not retrained; retrain per ablation if the agent passes the kill rule.
            out = os.path.join(OUT, f"ablation_{a.tier}.jsonl")
        else:
            todo = [(a.tier, c, f, s, r, cfg, 0, "", ()) for c in TEST_CONDITIONS for f in fams for s in TEST_SEEDS
                    for r in TIERS[a.tier]["rules"]]
            todo += [(a.tier, c, f, s, "agent", cfg, l, "bandit", ()) for c in TEST_CONDITIONS for f in fams
                     for s in TEST_SEEDS for l in range(1, 6)]
            todo += [(a.tier, c, f, s, "agent", cfg, 1, "random", ()) for c in TEST_CONDITIONS for f in fams for s in TEST_SEEDS]
            out = os.path.join(OUT, f"test_{a.tier}.jsonl")
        if os.path.exists(out): raise SystemExit(f"{out} exists: test seeds are opened once")
        run_jobs(todo, out, a.jobs)

if __name__ == "__main__":
    main()
