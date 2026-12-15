#!/usr/bin/env python3
"""Condition 2 of ../dardq-validate/PLAN_V4.md: headroom on fresh seeds 431-460, opt_aligned in the baseline."""
import json, os
from multiprocessing import Pool
import headroom_v3 as V, opt_aligned as O

if __name__ == "__main__":
    S, scen = range(431, 461), ["fail3", "burst_rand2"]
    c = json.load(open(O.TUNED))
    with Pool(12) as p:
        rows = p.map(V.job, [(s, q, n) for s in scen for q in V.RULES + V.BOUNDS for n in S], chunksize=2)
        rows += p.map(O.job, [(s, c, n) for s in scen for n in S], chunksize=2)
    open(os.path.join(V.HERE, "results", "v4_confirm.jsonl"), "w").writelines(json.dumps(r) + "\n" for r in rows)
    D = {}
    for r in rows: D.setdefault(r["scenario"], {}).setdefault(r["policy"], {})[r["seed"]] = (r["p99"], r["loss"])
    print("| workload | best rule | p99 | selector p99 | gap [95% CI] | oracle_now p99 | gap [95% CI] |\n" + "|---" * 7 + "|")
    V.table(D, scen, V.RULES + ["opt_aligned"], V.BOUNDS)
