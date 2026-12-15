#!/usr/bin/env python3
"""Would a PERFECT simulator pass the gate? Treat extra simulator repeats as "Mininet" (same model, new controller timing) and apply
compare_v2.gate to random sets of seeds. Uses no Mininet data. Usage: power.py OUT.json [burst_rand2]"""
import json, os, random, sys
from multiprocessing import Pool
from compare_v2 import gate, sim

BASE = "ecmp greedy local hula opt_slow opt_fast oracle_now".split()
POL = dict(burst_rand2=BASE) if "burst_rand2" in sys.argv else dict(shift2=BASE, burst_per2=BASE, unequal2=BASE + ["greedy_cap"], fail3=BASE + ["opt_slow_sf"])
SEEDS = list(range(1001, 1041))                       # used nowhere else

def trial(a):
    sc, n, j, D = a; rng = random.Random(f"{sc}-{n}-{j}")
    g = gate(D, POL[sc], rng.sample(SEEDS, n), draws=1000, rng=rng); return sc, n, g["verdict"], g["regret"] > 0.1, g["lo"] < 0.8

if __name__ == "__main__":
    with Pool(12) as P:
        if not os.path.exists(sys.argv[1]):
            V = P.map(sim, [("default", sc, p, s, r) for sc in POL for p in POL[sc] for s in SEEDS for r in (1, 2, 3, 4)], chunksize=2)
            json.dump(V, open(sys.argv[1], "w"))
        V = {tuple(k): tuple(v) for k, v in json.load(open(sys.argv[1]))}
        D = {sc: {("sim" if r < 3 else "mn", p, s, r if r < 3 else r - 2): v for (_, c, p, s, r), v in V.items() if c == sc} for sc in POL}
        R = P.map(trial, [(sc, n, j, D[sc]) for sc in POL for n in (10, 20, 30) for j in range(60)])
    print("| workload | seeds | PASS | INCONCLUSIVE | FAIL | choice cost > 10% | CI dips below 0.8 |\n|---|---|---|---|---|---|---|")
    for sc in POL:
        for n in (10, 20, 30):
            x = [r for r in R if r[:2] == (sc, n)]; f = lambda t: f"{100 * sum(map(t, x)) / len(x):.0f}%"
            print(f"| {sc} | {n} | {f(lambda r: r[2] == 'PASS')} | {f(lambda r: r[2] == 'INCONCLUSIVE')} | {f(lambda r: r[2] == 'FAIL')} | {f(lambda r: r[3])} | {f(lambda r: r[4])} |")
