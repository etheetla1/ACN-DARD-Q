#!/usr/bin/env python3
"""Simulator vs Mininet on the same (tier, scenario, policy, seed). Runs the simulator for every Mininet row.
Ranking key per run: (p99 with loss = inf, then loss %). Per (tier, scenario): Spearman correlation of the policies'
median rank keys, and the share of (seed, policy pair) orderings that agree.
Usage: compare.py mn_dir out.md
"""
import glob, itertools, json, math, os, statistics, sys
from multiprocessing import Pool
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "dardq-headroom"))
import headroom_sim as H

REFRESH = {500: 0.5, 100: 0.1}

def sim(row):
    r = H.simulate(row["scenario"], row["policy"], row["seed"], refresh=REFRESH[row["revalidator"]])
    return row, r

def key(r): return (min(r["p99_ms"], 1e6), r["loss_pct"])

def ranks(vals):
    order = sorted(range(len(vals)), key=lambda i: vals[i]); rk = [0.0] * len(vals); i = 0
    while i < len(order):
        j = i
        while j + 1 < len(order) and vals[order[j + 1]] == vals[order[i]]: j += 1
        for x in range(i, j + 1): rk[order[x]] = (i + j) / 2
        i = j + 1
    return rk

def spearman(a, b):
    ra, rb = ranks(a), ranks(b); ma, mb = statistics.mean(ra), statistics.mean(rb)
    num = sum((x - ma) * (y - mb) for x, y in zip(ra, rb))
    den = math.sqrt(sum((x - ma) ** 2 for x in ra) * sum((y - mb) ** 2 for y in rb))
    return num / den if den else float("nan")

def f(x): return "inf" if math.isinf(x) else f"{x:.1f}"

def main(d, out):
    rows = [json.load(open(p)) for p in sorted(glob.glob(os.path.join(d, "*.json")))]
    with Pool(12) as p: pairs = p.map(sim, rows)
    json.dump([dict(mn=a, sim=b) for a, b in pairs], open(os.path.join(os.path.dirname(out), "sim_vs_mn.json"), "w"))
    by = {}
    for a, b in pairs: by.setdefault((a["revalidator"], a["scenario"]), {}).setdefault(a["policy"], []).append((a, b))
    L = ["# Simulator vs Mininet (same scenario, policy, seed and counter tier)\n",
         "Cells: median p99 ms (loss = inf) / mean loss % over seeds. Rank key = (p99, loss).\n"]
    summary = []
    for (rv, scn), pol in sorted(by.items()):
        tier = "default (0.5 s counters)" if rv == 500 else "tuned (0.1 s counters)"
        L += [f"\n## {scn}, {tier}\n", "| policy | Mininet p99 / loss | sim p99 / loss | Mininet worst-flow loss | ctl overruns |", "|---|---|---|---|---|"]
        names = sorted(pol)
        mk, sk = [], []
        for n in names:
            m = [x[0] for x in pol[n]]; s = [x[1] for x in pol[n]]
            mp, sp = statistics.median(r["p99_ms"] for r in m), statistics.median(r["p99_ms"] for r in s)
            ml, sl = statistics.mean(r["loss_pct"] for r in m), statistics.mean(r["loss_pct"] for r in s)
            mk.append((min(mp, 1e6), ml)); sk.append((min(sp, 1e6), sl))
            L.append(f"| {n} | {f(mp)} / {ml:.2f}% | {f(sp)} / {sl:.2f}% | {statistics.mean(r['worst_flow_loss_pct'] for r in m):.2f}% | "
                     f"{statistics.mean(r['ctl_overrun'] for r in m):.0f} |")
        rho = spearman(mk, sk)
        agree = tot = 0
        seeds = {r[0]["seed"] for n in names for r in pol[n]}
        for sd in seeds:
            per = {n: next((x for x in pol[n] if x[0]["seed"] == sd), None) for n in names}
            for a, b in itertools.combinations([n for n in names if per[n]], 2):
                km, kn = key(per[a][0]), key(per[b][0]); ks, kt = key(per[a][1]), key(per[b][1])
                if km == kn or ks == kt: continue
                tot += 1; agree += (km < kn) == (ks < kt)
        best_m, best_s = names[min(range(len(names)), key=lambda i: mk[i])], names[min(range(len(names)), key=lambda i: sk[i])]
        L.append(f"\nSpearman (medians) = **{rho:.2f}**; per-seed pairwise agreement = {agree}/{tot} ({100 * agree / max(1, tot):.0f}%); "
                 f"best in Mininet = {best_m}, best in sim = {best_s}")
        summary.append((scn, tier, rho, agree / max(1, tot), best_m, best_s))
    L.insert(2, "\n## Summary\n\n| scenario | tier | Spearman | pairwise agreement | best (Mininet) | best (sim) |\n|---|---|---|---|---|---|\n" +
             "\n".join(f"| {a} | {b} | {c:.2f} | {100 * d:.0f}% | {e} | {g} |" for a, b, c, d, e, g in summary) + "\n")
    open(out, "w").write("\n".join(L)); print("\n".join(L[:3]))

if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
