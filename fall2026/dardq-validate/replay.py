#!/usr/bin/env python3
"""Data-plane check: replay the rule changes Mininet actually applied (from --trace) through the simulator's
traffic model and compare p99 and loss with that same Mininet run. No controller is simulated, so any error left is
in the traffic model. Usage: replay.py DIR_WITH_JSON_AND_TRACE"""
import glob, json, math, os, statistics as st, sys
from multiprocessing import Pool
from compare import H

CMD_TAIL = 0.002          # s between the switch using the new rule and the command returning (the logged time)
def one(f):
    m = json.load(open(f)); ap = json.load(open(f[:-5] + ".trace"))["applied"]
    s = H.simulate(m["scenario"], m["policy"], m["seed"], refresh=0.5, script=[(t - CMD_TAIL, a) for t, a in ap])
    return m, s

if __name__ == "__main__":
    with Pool(12) as P: R = P.map(one, sorted(glob.glob(os.path.join(sys.argv[1], "*-r1.json"))))
    print("| workload | policy | runs | median |p99 error| | mean log-ratio Mininet/sim | max |loss error| (points) |\n|---|---|---|---|---|---|")
    c = lambda r: min(r["p99_ms"], 1000.0)
    for k in sorted({(m["scenario"], m["policy"]) for m, _ in R}):
        x = [(m, s) for m, s in R if (m["scenario"], m["policy"]) == k]; e = [math.log(c(m) / c(s)) for m, s in x]
        print(f"| {k[0]} | {k[1]} | {len(x)} | {100 * st.median(map(abs, e)):.1f}% | {100 * st.mean(e):+.1f}% | {max(abs(m['loss_pct'] - s['loss_pct']) for m, s in x):.2f} |")
    e = [abs(math.log(c(m) / c(s))) for m, s in R]; print(f"all {len(R)} runs: median |p99 error| {100 * st.median(e):.1f}%, 90th percentile {100 * sorted(e)[int(.9 * len(e))]:.1f}%")
