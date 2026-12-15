#!/usr/bin/env python3
"""Headroom test: where, if anywhere, can a routing policy beat the best hand-written rule by >= 10% at p99?

Per-packet FIFO simulator: Poisson packet arrivals drawn per 1 ms slot (1066-byte wire packets), drop-tail
queues of QUEUE packets, 1 ms propagation per link, htb-like shaping. Control runs on the 1 ms slots. This is a fast model to find WHERE a learned agent
could help; any promising case must be re-checked in Mininet/OVS before it counts.

Arrivals are generated from (scenario, seed) only, so every policy sees the identical packet stream.

Policy layers (see ../../STATUS.md for why each exists):
  rules today : direct, ecmp, old_agent (Stage A), greedy (split_agent from the ECMP test)
  rules added : greedy_cap (capacity-normalised), greedy_fast (faster counters), local (own links only),
                hula (HULA-like: probe-measured path utilisation, one move per probe period)
  bounds      : rule_oracle  - each epoch picks the best proposal of the rules, judged on TRUE future rates
                               (upper bound for an agent that only chooses among rules)
                oracle_now   - best assignment for the TRUE CURRENT rates (perfect measurement, no prediction)
                oracle       - best assignment for the TRUE mean rates of the NEXT epoch (adds prediction)
All policies share the same failure detection (50 ms) and fast failover; oracles do not foresee failures.

Usage: headroom_sim.py one --scenario S --policy P --seed N
       headroom_sim.py matrix --seeds 10 --out results.jsonl [--jobs 12]
       headroom_sim.py selftest
Stdlib only.
"""
import argparse, heapq, itertools, json, math, random, sys
from collections import deque
from multiprocessing import Pool

DT = 1e-3                 # s per slot
PKT_BITS = 1066 * 8       # 1024 B UDP payload + headers, as in the Mininet runs
QUEUE = 100               # packets per link queue
PROP_MS = 1.0             # per link
ACCESS_MS = 2.1           # h1-s1 and s2-h2 links in Mininet (1 ms each + serialisation at 100 Mb/s)
BURST = 1.5               # packets a link may send back to back: Mininet's htb cburst is 1600 B (tc class show)
SEND_GAP = 1.2e-5         # s between packets the sender emits in the same slot
WARM = 2.0                # s excluded from delay/loss stats
# The Mininet controller is one sequential loop (dardq-validate/mn_validate.py); times fitted to its traces (P33):
TICK = 0.010              # s between loop starts, unless the last one is still busy
SNAP = 0.05               # s: a loop start takes a counter snapshot if the last one is at least this old
READ_FLOWS, READ_PORTS = 0.003, 0.0062   # s after the loop start at which flow and port counters are read
READ_REST, READ_TAIL = 0.0023, 0.0025    # s from there to the end of the snapshot: fixed part, mean of the exponential tail
SOLVE = 4.4e-6            # s per candidate assignment in the exhaustive search (opt_*, oracles): 3^8 candidates take 29 ms
INSTALL_CMD = 0.0065      # s the loop is blocked by one rule change
DETECT = 0.05             # s until a controller knows a link went down/up
INSTALL = 0.005           # s from decision to rule in the data path: measured 5.1 ms median on OVS 3.3.9 (dardq-validate)
DUR = 30.0
SKEW = [5.0, 3.5, 2.0, 1.5, 1.0, 0.8, 0.7, 0.5]   # sums to 15, same as the ECMP test

def pps(mbps): return mbps * 1e6 / PKT_BITS


# ---------------------------------------------------------------- scenarios
class Scenario:
    def __init__(self, name, seed, load=1.0, period=1.0, capB=None):
        """load scales all rates; period is the periodic-burst period (s); capB overrides the B-path capacity."""
        self.name, self.seed, self.period, self.capB = name, seed, period, capB
        self.links, self.stage = {}, {}       # link -> capacity Mb/s, link -> hop index
        self.flows = []                       # dict(group, paths=[tuple(links)], rate=[Mb/s per slot])
        self.failures = []                    # (t0, t1, link)
        self.nslots = int(DUR / DT)
        getattr(self, "_" + name)(random.Random(f"wl-{name}-{seed}"))
        if load != 1.0:
            for f in self.flows: f["rate"] = [r * load for r in f["rate"]]
        self._arrivals(random.Random(f"pk-{name}-{seed}"))

    def link(self, name, cap, stage): self.links[name], self.stage[name] = cap, stage

    def two_paths(self, ca=10.0, cb=10.0):
        cb = self.capB or cb
        self.link("A", ca, 0); self.link("B1", cb, 0); self.link("B2", cb, 1)
        return [("A",), ("B1", "B2")]

    def const(self, r): return [r] * self.nslots

    def shift(self, a, b):
        h = self.nslots // 2
        return [a] * h + [b] * (self.nslots - h)

    def onoff(self, mean, rng, periodic):
        on_rate, out, t, on = 2 * mean, [], 0, rng.random() < 0.5
        if periodic:                               # `period` s, 50% duty, random phase: predictable
            P = int(round(getattr(self, "period", 1.0) * 1000)); ph = rng.randrange(P)
            return [on_rate if ((k + ph) % P) < P // 2 else 0.0 for k in range(self.nslots)]
        while len(out) < self.nslots:              # exponential on/off, mean 0.5 s each: unpredictable
            n = max(1, int(rng.expovariate(1 / 0.5) / DT))
            out += [on_rate if on else 0.0] * n; on = not on
        return out[:self.nslots]

    def _equal2(self, rng):
        P = self.two_paths()
        self.flows = [dict(group=0, paths=P, rate=self.const(15 / 8)) for _ in range(8)]

    def _shift2(self, rng):
        P = self.two_paths(); a, b = rng.sample(SKEW, 8), rng.sample(SKEW, 8)
        self.flows = [dict(group=0, paths=P, rate=self.shift(x, y)) for x, y in zip(a, b)]

    def _burst_rand2(self, rng):
        P = self.two_paths()
        self.flows = [dict(group=0, paths=P, rate=self.onoff(r * 12 / 15, rng, False)) for r in rng.sample(SKEW, 8)]

    def _burst_per2(self, rng):
        P = self.two_paths()
        self.flows = [dict(group=0, paths=P, rate=self.onoff(r * 12 / 15, rng, True)) for r in rng.sample(SKEW, 8)]

    def _unequal2(self, rng):
        P = self.two_paths(10.0, 5.0); a, b = rng.sample(SKEW, 8), rng.sample(SKEW, 8)
        self.flows = [dict(group=0, paths=P, rate=self.shift(x * 12 / 15, y * 12 / 15)) for x, y in zip(a, b)]

    def _fail3(self, rng):
        P = self.two_paths(); self.link("C1", 10.0, 0); self.link("C2", 10.0, 1); P = P + [("C1", "C2")]
        a, b = rng.sample(SKEW, 8), rng.sample(SKEW, 8)
        self.flows = [dict(group=0, paths=P, rate=self.shift(x * 18 / 15, y * 18 / 15)) for x, y in zip(a, b)]
        self.failures = [(10.0, 20.0, "B1")]

    def _leafspine_asym(self, rng):
        # 4 leaves, 2 spines, 10 Mb/s links except S2->L4 = 5 Mb/s (degraded): CONGA's asymmetric case.
        for l in (1, 2, 3, 4):
            for s in (1, 2):
                self.link(f"L{l}S{s}", 10.0, 0); self.link(f"S{s}L{l}", 5.0 if (s, l) == (2, 4) else 10.0, 1)
        def paths(a, b): return [(f"L{a}S{s}", f"S{s}L{b}") for s in (1, 2)]
        for grp, (a, b), tot in ((1, (1, 4), 7.0), (2, (2, 4), 6.0), (3, (3, 2), 6.0)):
            x, y = rng.sample(SKEW, 4), rng.sample(SKEW, 4)
            sx, sy = sum(x), sum(y)
            self.flows += [dict(group=grp, paths=paths(a, b), rate=self.shift(u * tot / sx, v * tot / sy))
                           for u, v in zip(x, y)]

    def _arrivals(self, rng):
        def poisson(lam):
            if lam <= 0: return 0
            L, k, p = math.exp(-lam), 0, rng.random()
            while p > L: k += 1; p *= rng.random()
            return k
        for f in self.flows:
            f["arr"] = [poisson(pps(r) * DT) for r in f["rate"]]

    def down(self, l, t): return any(t0 <= t < t1 and l == x for t0, t1, x in self.failures)


SCENARIOS = ["equal2", "shift2", "burst_rand2", "burst_per2", "unequal2", "fail3", "leafspine_asym"]


# ---------------------------------------------------------------- shared helpers for policies
def loads(sc, rates, assign, flows=None):
    L = {l: 0.0 for l in sc.links}
    for i in (flows if flows is not None else range(len(sc.flows))):
        for l in sc.flows[i]["paths"][assign[i]]: L[l] += rates[i]
    return L

def score(sc, rates, assign, alive, cur):
    """Lower is better: (worst path delay, rate-weighted mean delay, flows moved), with M/M/1 link delay
    1/(C - load). Overloaded links get a large penalty that still grows with the overload. Dead link = inf.
    shortcut: M/M/1 is a proxy for p99 delay, not the true optimum; replace with simulated p99 if it misleads."""
    L = loads(sc, rates, assign)
    if any(L[l] > 0 and not alive[l] for l in L): return (math.inf, math.inf, 0)
    d = {l: (1.0 / (sc.links[l] - L[l]) if L[l] < sc.links[l] * 0.999 else 1e3 * (1 + L[l] - sc.links[l]))
         for l in L}
    worst, tot = 0.0, 0.0
    for i, f in enumerate(sc.flows):
        if rates[i] <= 0: continue
        pd = sum(d[l] for l in f["paths"][assign[i]])
        worst = max(worst, pd); tot += rates[i] * pd
    return (round(worst, 6), round(tot, 6), sum(a != b for a, b in zip(assign, cur)))

def usable(sc, i, alive): return [p for p, path in enumerate(sc.flows[i]["paths"]) if all(alive[l] for l in path)]

def greedy_assign(sc, rates, cur, alive, normalise, flows=None, base=None):
    """Largest flow first onto the path whose worst link ends up least loaded; ties keep the flow where it is."""
    flows = list(range(len(sc.flows))) if flows is None else flows
    L = dict(base) if base else {l: 0.0 for l in sc.links}
    out = list(cur)
    for i in sorted(flows, key=lambda i: -rates[i]):
        def cost(p):
            return max((L[l] + rates[i]) / (sc.links[l] if normalise else 1.0) for l in sc.flows[i]["paths"][p])
        opts = usable(sc, i, alive) or [cur[i]]
        best = min(opts, key=lambda p: (round(cost(p), 9), p != cur[i]))
        out[i] = best
        for l in sc.flows[i]["paths"][best]: L[l] += rates[i]
    return out

def best_assign(sc, rates, cur, alive):
    opts = [usable(sc, i, alive) or [cur[i]] for i in range(len(sc.flows))]
    if math.prod(len(o) for o in opts) <= 20000:
        return list(min(itertools.product(*opts), key=lambda a: score(sc, rates, a, alive, cur)))
    a = greedy_assign(sc, rates, cur, alive, True)       # shortcut: hill-climb when exhaustive is too big
    improved = True
    while improved:
        improved = False
        for i in range(len(a)):
            for p in opts[i]:
                b = a[:i] + [p] + a[i + 1:]
                if score(sc, rates, b, alive, cur) < score(sc, rates, a, alive, cur): a, improved = b, True
    return a


# ---------------------------------------------------------------- policies
class Policy:
    every = 0.1          # s between decisions
    search = False       # decides by exhaustive search, which costs controller time
    def __init__(self, sc, seed):
        self.sc, self.hist = sc, []
        self.hrng = random.Random(f"hash-{seed}")
        self.hash = [self.hrng.randrange(1 << 30) for _ in sc.flows]
    def start(self, alive): return [0 if 0 in usable(self.sc, i, alive) else usable(self.sc, i, alive)[0]
                                    for i in range(len(self.sc.flows))]
    def rates(self, obs, window):
        """Measured per-flow Mb/s and per-link offered Mb/s over the last `window` s (counter differences)."""
        # baseline = newest snapshot at least `window` old: robust to snapshot jitter (P24: a strict
        # "both inside the window" test returned None forever when real snapshots came every 50-60 ms)
        h = obs["hist"]
        old = [x for x in h if obs["t"] - x[0] >= window - 1e-9]
        if len(h) < 2: return None, None
        (t0, f0, l0), (t1, f1, l1) = (old[-1] if old else h[0]), h[-1]
        if t1 - t0 < 0.5 * window: return None, None   # start of run: as before, need half a window
        k = PKT_BITS * 1e-6 / (t1 - t0)
        return [(b - a) * k for a, b in zip(f0, f1)], {l: (l1[l] - l0[l]) * k for l in l0}
    def failover(self, i, obs, opts):
        _, lr = self.rates(obs, 0.1)
        if not lr: return opts[0]
        return min(opts, key=lambda p: max(lr[l] / self.sc.links[l] for l in self.sc.flows[i]["paths"][p]))
    def decide(self, obs): return None

class Direct(Policy):
    def failover(self, i, obs, opts): return opts[0]

class ECMP(Policy):
    def start(self, alive): return [self.pick(i, alive) for i in range(len(self.sc.flows))]
    def pick(self, i, alive):
        o = usable(self.sc, i, alive); return o[self.hash[i] % len(o)]
    def failover(self, i, obs, opts): return opts[self.hash[i] % len(opts)]
    def decide(self, obs):   # rehash over the live paths whenever the live set changes (also on recovery)
        a = [self.pick(i, obs["alive"]) for i in range(len(self.sc.flows))]
        return a if a != obs["assign"] else None

class OldAgent(Policy):      # Stage A: per source, all traffic moves together; > 7 Mb/s go alt, < 5.95 come back
    def __init__(self, sc, seed):
        super().__init__(sc, seed); self.mode, self.last = {}, {}
    def decide(self, obs):
        r, _ = self.rates(obs, 0.1)
        if r is None: return None
        a = list(obs["assign"])
        for g in {f["group"] for f in self.sc.flows}:
            ids = [i for i, f in enumerate(self.sc.flows) if f["group"] == g]
            d, m = sum(r[i] for i in ids), self.mode.get(g, 0)
            want = 1 if d > 7 else 0 if d < 5.95 else m
            if want != m and obs["t"] - self.last.get(g, -9) >= 1.0:
                self.mode[g], self.last[g] = want, obs["t"]
            for i in ids:
                if self.mode.get(g, 0) in usable(self.sc, i, obs["alive"]): a[i] = self.mode.get(g, 0)
        return a

class Greedy(Policy):
    """split_agent from the ECMP test: central, sees every flow's rate. Today's version: absolute Mb/s,
    trigger at 0.9 x 10 Mb/s, poll 0.25 s, 1.5 s window, 1.5 s cooldown."""
    every, window, cool, norm = 0.25, 1.5, 1.5, False
    def __init__(self, sc, seed):
        super().__init__(sc, seed); self.last = -9.0
    def decide(self, obs):
        if obs["t"] - self.last < self.cool: return None
        r, _ = self.rates(obs, self.window)
        if r is None: return None
        cur, al = obs["assign"], obs["alive"]
        new = greedy_assign(self.sc, r, cur, al, self.norm)
        def worst(a):
            L = loads(self.sc, r, a)
            return max(L[l] / (self.sc.links[l] if self.norm else 10.0) for l in L)
        if worst(cur) > 0.9 and worst(new) < worst(cur) - 0.05:
            self.last = obs["t"]; return new
        return None

class GreedyCap(Greedy): norm = True
class GreedyFast(Greedy): every, window, cool, norm = 0.1, 0.5, 0.5, True

class Local(Policy):
    """Each source leaf balances only its own flows on its own first-hop links (no view downstream)."""
    every, window = 0.1, 0.5
    def decide(self, obs):
        r, _ = self.rates(obs, self.window)
        if r is None: return None
        a = list(obs["assign"])
        for g in {f["group"] for f in self.sc.flows}:
            ids = [i for i, f in enumerate(self.sc.flows) if f["group"] == g]
            first = {self.sc.flows[i]["paths"][p][0] for i in ids for p in usable(self.sc, i, obs["alive"])}
            sub = Scenario.__new__(Scenario); sub.links = {l: self.sc.links[l] for l in first}
            sub.flows = [dict(paths=[(p[0],) for p in self.sc.flows[i]["paths"]]) for i in ids]
            al = {l: obs["alive"].get(l, True) for l in first}
            # a path counts as usable only if every link on it is alive
            for j, i in enumerate(ids):
                sub.flows[j]["paths"] = [(p[0],) if all(obs["alive"][l] for l in p) else ("__dead",)
                                         for p in self.sc.flows[i]["paths"]]
            sub.links["__dead"] = 1e-9; al["__dead"] = False
            new = greedy_assign(sub, [r[i] for i in ids], [a[i] for i in ids], al, True)
            cur_w = max(loads(sub, [r[i] for i in ids], [a[i] for i in ids])[l] / sub.links[l] for l in first)
            new_w = max(loads(sub, [r[i] for i in ids], new)[l] / sub.links[l] for l in first)
            if cur_w > 0.9 and new_w < cur_w - 0.05:
                for j, i in enumerate(ids): a[i] = new[j]
        return a

class Hula(Policy):
    """HULA-like: probes give each source the worst-link utilisation of every path (50 ms period).
    Per source, at most one flow moves per period, from its hottest path to the coolest, if the gap > 0.1."""
    every = 0.05
    def decide(self, obs):
        r, _ = self.rates(obs, 0.5)
        _, lr = self.rates(obs, self.every)
        if r is None or lr is None: return None
        a = list(obs["assign"])
        for g in {f["group"] for f in self.sc.flows}:
            ids = [i for i, f in enumerate(self.sc.flows) if f["group"] == g]
            def pu(i, p): return max(lr[l] / self.sc.links[l] for l in self.sc.flows[i]["paths"][p])
            best = None
            for i in ids:
                opts = usable(self.sc, i, obs["alive"])
                if a[i] not in opts or len(opts) < 2: continue
                hot, cool = pu(i, a[i]), min(opts, key=lambda p: pu(i, p))
                gap = hot - pu(i, cool)
                if gap > 0.1 and r[i] <= gap / 2 * self.sc.links[self.sc.flows[i]["paths"][cool][-1]] + 1e-9:
                    if best is None or (gap, r[i]) > best[0]: best = ((gap, r[i]), i, cool)
            if best: a[best[1]] = best[2]
        return a

class OptMeasured(Policy):
    """A rule, not an oracle: the same delay-aware exhaustive search as the oracles, but on MEASURED rates
    (0.5 s window, every 0.25 s). Moves only if the predicted worst-path delay improves by > 5%."""
    every, window, search = 0.25, 0.5, True
    def decide(self, obs):
        r, _ = self.rates(obs, self.window)
        if r is None: return None
        cur, al = obs["assign"], obs["alive"]
        new = best_assign(self.sc, r, cur, al)
        return new if score(self.sc, r, new, al, cur)[0] < 0.95 * score(self.sc, r, cur, al, cur)[0] else None

class OptMeasuredSlow(OptMeasured): every, window = 0.5, 1.5     # what today's OVS counters (~0.5 s refresh) allow
class OptMeasuredFast(OptMeasured): every, window = 0.05, 0.1   # needs data-plane counters (P4/HULA-style), not OVS today

class OptFastSF(OptMeasuredFast): smart_fo = True
class OptSlowSF(OptMeasuredSlow): smart_fo = True

class RuleOracle(Policy):
    """Every 0.05 s, take the proposals of the rules (from measured rates) and keep the one that is best
    on the TRUE mean rates of the next 0.25 s. Upper bound for an agent that only chooses among rules."""
    every, horizon = 0.05, 0.25
    def __init__(self, sc, seed):
        super().__init__(sc, seed)
        self.rules = [ECMP(sc, seed), Greedy(sc, seed), GreedyCap(sc, seed), GreedyFast(sc, seed),
                      Local(sc, seed), Hula(sc, seed), Direct(sc, seed), OptMeasured(sc, seed), OptMeasuredFast(sc, seed)]
    def decide(self, obs):
        cur, al = obs["assign"], obs["alive"]
        cands = [list(cur)]
        for p in self.rules:
            if hasattr(p, "last"): p.last = -9.0       # proposals ignore cooldowns: the selector decides
            x = p.decide(obs) if not isinstance(p, Direct) else p.start(al)
            if x: cands.append(list(x))
        r = obs["future"](self.horizon)
        return min(cands, key=lambda a: score(self.sc, r, a, al, cur))

class OracleNow(Policy):
    every, search = 0.05, True      # same cadence as the fastest rule, so the bound is never slower than a rule
    def decide(self, obs): return best_assign(self.sc, obs["future"](DT), obs["assign"], obs["alive"])

class Oracle(Policy):
    every, horizon, search = 0.05, 0.25, True
    def decide(self, obs): return best_assign(self.sc, obs["future"](self.horizon), obs["assign"], obs["alive"])

POLICIES = dict(direct=Direct, ecmp=ECMP, old_agent=OldAgent, greedy=Greedy, greedy_cap=GreedyCap,
                greedy_fast=GreedyFast, local=Local, hula=Hula, opt_measured=OptMeasured, opt_slow=OptMeasuredSlow, opt_fast=OptMeasuredFast, opt_fast_sf=OptFastSF, opt_slow_sf=OptSlowSF,
                rule_oracle=RuleOracle, oracle_now=OracleNow, oracle=Oracle)
RULES = ["direct", "ecmp", "old_agent", "greedy", "greedy_cap", "greedy_fast", "local", "hula", "opt_measured", "opt_slow", "opt_fast", "opt_fast_sf", "opt_slow_sf"]
BOUNDS = ["rule_oracle", "oracle_now", "oracle"]


# ---------------------------------------------------------------- simulator
def simulate(scenario, policy, seed, sc=None, refresh=0.0, rep=0, script=None):
    """refresh: per-flow counter refresh period seen by controllers (OVS default 0.5 s, tuned 0.1 s,
    0 = always fresh). Link (port) counters are always fresh: measured fresh at 10 ms polls.
    rep: redraws controller timing only (snapshot times, refresh phase); traffic stays the same, like a Mininet repeat.
    script: [(time, assignment)] to replay instead of running the policy's controller (dardq-validate/replay.py)."""
    script = None if script is None else list(script)
    sc = sc or Scenario(scenario, seed)
    pol = POLICIES[policy](sc, seed)
    links, F = list(sc.links), sc.flows
    ser = {l: 1 / pps(sc.links[l]) for l in links}   # s to send one packet
    tat = {l: -1.0 for l in links}                 # when the link would be idle if it never sent in bursts
    q = {l: deque() for l in links}                # departure times of packets not yet sent
    heap, n_ev = [], 0                             # packets in flight: (time, order, flow, path, hop, send time)
    assign = pol.start({l: True for l in links})
    fcount, lcount = [0] * len(F), {l: 0 for l in links}
    hist_obs, pending = [], None                    # pending: (time, assignment)
    fvis = [0] * len(F); trng = random.Random(f"tm-{seed}-{rep}")
    next_ref = trng.random() * refresh
    tick, next_tick, last_snap, last_dec = None, 0.0, -1.0, -1
    delay_hist, sent, lost, moves = {}, 0, 0, 0
    perf = dict(sent=0.0, lost=0.0, wsum=0.0, wn=0)  # TRAINING REWARD ONLY: never a feature (see dardq-agent/PLAN.md)
    flow_sent, flow_lost = [0.0] * len(F), [0.0] * len(F)
    warm = int(WARM / DT)
    for k in range(sc.nslots):
        t = k * DT
        before = list(assign)
        if t >= next_ref: fvis = list(fcount); next_ref = t + refresh + trng.uniform(-0.001, 0.002)
        while script and script[0][0] <= t: assign = list(script.pop(0)[1])
        if script is None and tick is None and t >= next_tick:      # loop start
            tick, kt, snap, fl, lk = next_tick, k, next_tick - last_snap >= SNAP, None, None
            ports_at = tick + READ_PORTS + trng.expovariate(1 / 0.0008)
            act_at = ports_at + READ_REST + trng.expovariate(1 / READ_TAIL) if snap else tick
        if tick is not None and snap and fl is None and t >= tick + READ_FLOWS: fl = list(fvis)
        if tick is not None and snap and lk is None and t >= ports_at:
            for l in links:                        # port counters count departures, so overload reads as 100% (P32)
                while q[l] and q[l][0] <= t: q[l].popleft(); lcount[l] += 1
            lk = dict(lcount)
        if tick is not None and t >= act_at:
            if snap: hist_obs = [x for x in hist_obs if tick - x[0] <= 2.0] + [(tick, fl, lk)]; last_snap = tick
            known = {l: not sc.down(l, max(0.0, tick - DETECT)) for l in links}   # link state lags reality by DETECT
            obs = dict(t=tick, hist=hist_obs, alive=known, assign=list(assign), perf=perf,
                       future=lambda w, k=kt: [sum(f["rate"][k:k + max(1, int(w / DT))]) / max(1, len(f["rate"][k:k + max(1, int(w / DT))])) for f in F])
            new = list(assign)
            broken = [i for i in range(len(F)) if not all(known[l] for l in F[i]["paths"][assign[i]])]
            if broken and getattr(pol, "smart_fo", False):
                r, _ = pol.rates(obs, 0.5)         # smart failover: re-solve ALL flows jointly on measured rates
                new = best_assign(sc, r or [1.0] * len(F), assign, known)
            for i in broken:
                opts = usable(sc, i, known)
                if opts and new[i] not in opts: new[i] = pol.failover(i, obs, opts)
            obs["assign"] = list(new)
            d = int(tick / pol.every + 1e-9)
            if tick >= 0.5 and d != last_dec:
                last_dec = d; x = pol.decide(obs)
                if pol.search: act_at += SOLVE * min(20000, math.prod(max(1, len(usable(sc, i, known))) for i in range(len(F))))
                if x: new = [n if all(known[l] for l in F[i]["paths"][n]) else new[i] for i, n in enumerate(x)]
            if new != assign: pending = (act_at + INSTALL, new); act_at += INSTALL_CMD
            next_tick = max(tick + TICK, act_at) + trng.uniform(0.0, 0.0005); tick = None
        if pending and t >= pending[0]:
            moves += sum(a != b for a, b in zip(assign, pending[1])); assign = list(pending[1]); pending = None
        if assign != before:                       # OVS: a rule change revalidates at once and restarts the refresh clock (P31)
            fvis = list(fcount); next_ref = t + refresh
        # reward: queueing delay a packet sent now would see on the worst path in use
        perf["wsum"] += max((sum(max(0.0, tat[l] - t - BURST * ser[l]) * 1e3 + PROP_MS for l in f["paths"][assign[i]])
                             for i, f in enumerate(F) if f["arr"][k]), default=0.0)
        perf["wn"] += 1
        ts = t
        for i, f in enumerate(F):
            n = f["arr"][k]
            if not n: continue
            fcount[i] += n; perf["sent"] += n
            if k >= warm: sent += n; flow_sent[i] += n
            for _ in range(n):
                heapq.heappush(heap, (ts, n_ev, i, f["paths"][assign[i]], 0, ts)); n_ev += 1; ts += SEND_GAP
        end = t + DT if k < sc.nslots - 1 else math.inf
        while heap and heap[0][0] < end:
            x, _, i, path, hop, ts0 = heapq.heappop(heap)
            counted = ts0 >= WARM - 1e-9
            # a packet is lost if the link it was queued on, or the one it is about to enter, is down
            ok = not (sc.failures and ((hop and sc.down(path[hop - 1], x)) or (hop < len(path) and sc.down(path[hop], x))))
            if ok and hop == len(path):
                if counted:
                    b = int(((x - ts0) * 1e3 + ACCESS_MS) * 10); delay_hist[b] = delay_hist.get(b, 0) + 1
                continue
            if ok:
                l = path[hop]; ql = q[l]
                while ql and ql[0] <= x: ql.popleft(); lcount[l] += 1
                ok = len(ql) < QUEUE
            if not ok:
                perf["lost"] += 1
                if counted: lost += 1; flow_lost[i] += 1
                continue
            ready = x + PROP_MS * 1e-3             # netem delay, then the htb shaper
            dep = max(ready, tat[l] - BURST * ser[l]); tat[l] = max(tat[l], ready) + ser[l]
            ql.append(dep); heapq.heappush(heap, (dep, n_ev, i, path, hop + 1, ts0)); n_ev += 1
    return dict(scenario=scenario, policy=policy, seed=seed, sent=sent, loss_pct=100 * lost / sent,
                worst_flow_loss_pct=max(100 * l / s for l, s in zip(flow_lost, flow_sent) if s > 0),
                p50_ms=pct(delay_hist, lost, 0.50), p99_ms=pct(delay_hist, lost, 0.99),
                p99_delivered_ms=pct(delay_hist, 0.0, 0.99), moves=moves)

def pct(hist, lost, p):
    """Percentile of one-way delay with lost packets counted as infinite delay."""
    total = sum(hist.values()) + lost
    rank, acc = p * total, 0.0
    for b in sorted(hist):
        acc += hist[b]
        if acc >= rank: return (b + 1) / 10
    return math.inf


# ---------------------------------------------------------------- driver
def _job(args):
    s, p, n, rf = args
    r = simulate(s, p, n, refresh=rf); r["refresh"] = rf; return r

def selftest():
    # one flow over one link: conservation, overload loss ~ 1 - C/demand, full-queue delay ~ QUEUE x 0.853 ms
    class One(Scenario):
        def __init__(self, demand):
            self.name, self.seed, self.links, self.stage, self.failures = "one", 0, {}, {}, []
            self.nslots = int(10 / DT); self.link("A", 10.0, 0)
            self.flows = [dict(group=0, paths=[("A",)], rate=self.const(demand))]
            self._arrivals(random.Random(1))
    r = simulate("one", "direct", 0, One(15.0))
    assert abs(r["loss_pct"] - 33.3) < 1.5, r
    full = QUEUE * PKT_BITS / 10e6 * 1000
    hop = PROP_MS + PKT_BITS / 10e3
    assert abs(r["p99_delivered_ms"] - (full + hop + ACCESS_MS)) < 3, r
    r = simulate("one", "direct", 0, One(5.0))
    assert r["loss_pct"] < 0.01 and r["p99_ms"] < 9, r
    # tandem: 15 Mb/s into 10 then 10 Mb/s -> only the first queue fills
    t2 = One(15.0); t2.link("A2", 10.0, 1); t2.flows[0]["paths"] = [("A", "A2")]
    r = simulate("one", "direct", 0, t2)
    assert abs(r["loss_pct"] - 33.3) < 1.5 and abs(r["p99_delivered_ms"] - (full + 2 * hop + ACCESS_MS)) < 3, r
    # a port counter reads at most ~100% however overloaded the link is (Mininet: 196% offered reads 101%, P32)
    util = []
    class Util(Policy):
        def decide(self, obs):
            _, x = self.rates(obs, 0.5)
            if x and obs["t"] > 2: util.append(x["A"] / 10)
    POLICIES["_util"] = Util; simulate("one", "_util", 0, One(15.0)); del POLICIES["_util"]
    assert 0.97 < min(util) and max(util) < 1.03, (min(util), max(util))
    # delay distribution vs a recorded Mininet run without rule changes (dardq-validate/cal/shift2-ecmp-3)
    r = simulate("shift2", "ecmp", 3, refresh=0.5)
    assert abs(r["p50_ms"] - 4.1) < 0.3 and abs(r["p99_ms"] - 10.4) < 0.5 and r["loss_pct"] == 0, r
    assert pct({10: 99.0}, 1.0, 0.99) == 1.1 and pct({10: 98.0}, 2.0, 0.99) == math.inf
    # counter aliasing (P31): rule changes restart the 0.5 s counter clock, so frequent movers misread the total rate.
    # Share of HULA decisions off by > 20% on unequal2: 39% in Mininet (seeds 11-20)
    off = []
    class Probe(Hula):
        def decide(self, obs):
            x, _ = self.rates(obs, 0.5)
            if x and obs["t"] > 3: off.append(abs(sum(x) / 12 - 1) > 0.2)
            return super().decide(obs)
    POLICIES["_probe"] = Probe
    for n in (11, 12, 13): simulate("unequal2", "_probe", n, refresh=0.5)
    del POLICIES["_probe"]
    assert 0.25 < sum(off) / len(off) < 0.50, sum(off) / len(off)
    # greedy assignment: 5,3,2 onto 2x10 -> {5},{3,2}
    sc = Scenario("equal2", 1)
    al = {l: True for l in sc.links}
    a = greedy_assign(sc, [5, 3, 2, 0, 0, 0, 0, 0], [0] * 8, al, True)
    assert a[0] != a[1] and a[1] == a[2], a
    # oracle is never worse than a rule on its own score
    r = [x for x in SKEW]
    assert score(sc, r, best_assign(sc, r, [0] * 8, al), al, [0] * 8) <= score(sc, r, a, al, [0] * 8)
    print("selftest ok")

def main():
    ap = argparse.ArgumentParser(); sp = ap.add_subparsers(dest="cmd", required=True)
    o = sp.add_parser("one"); o.add_argument("--scenario"); o.add_argument("--policy"); o.add_argument("--seed", type=int); o.add_argument("--refresh", type=float, default=0.0)
    m = sp.add_parser("matrix"); m.add_argument("--seeds", type=int, default=10); m.add_argument("--out")
    m.add_argument("--jobs", type=int, default=12); m.add_argument("--refresh", type=float, default=0.0)
    m.add_argument("--seed0", type=int, default=1)
    m.add_argument("--scenarios", default=",".join(SCENARIOS)); m.add_argument("--policies", default=",".join(RULES + BOUNDS))
    sp.add_parser("selftest")
    a = ap.parse_args()
    if a.cmd == "selftest": return selftest()
    if a.cmd == "one": return print(json.dumps(simulate(a.scenario, a.policy, a.seed, refresh=a.refresh)))
    jobs = [(s, p, n, a.refresh) for s in a.scenarios.split(",") for n in range(a.seed0, a.seed0 + a.seeds) for p in a.policies.split(",")]
    with Pool(a.jobs) as pool, open(a.out, "w") as f:
        for i, r in enumerate(pool.imap_unordered(_job, jobs)):
            f.write(json.dumps(r) + "\n"); f.flush()
            if i % 50 == 0: print(f"{i + 1}/{len(jobs)}", file=sys.stderr, flush=True)

if __name__ == "__main__":
    main()
