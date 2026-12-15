#!/usr/bin/env python3
"""Apply the PLAN_V2.md gate to the repeated Mininet runs. Usage: compare_v2.py v2 VALIDATION_V2.md [--jobs N]
The simulator is run here, twice per (workload, tier, policy, seed); it must match the hash in v2/FROZEN.txt."""
import glob, hashlib, itertools, json, math, os, random, statistics as st, sys
from multiprocessing import Pool
from compare import H, spearman

REFRESH, LIM = dict(default=0.5, tuned=0.1), math.log(1000)
GAP = -math.log(0.9)                                   # 10% lower p99

def val(r): return (min(math.log(r["p99_ms"]), LIM), r["loss_pct"])
def sim(a): tier, sc, p, s, rep = a; return a, val(H.simulate(sc, p, s, refresh=REFRESH[tier], rep=rep))

def med(D, side, pol, seeds, reps=(1, 2)):
    """One (log p99, loss) key per policy: median over seeds of the mean over repeats; mean loss breaks ties."""
    return [(round(st.median(sum(D[side, p, s, r][0] for r in reps) / len(reps) for s in seeds), 4),
             st.mean(D[side, p, s, r][1] for s in seeds for r in reps)) for p in pol]

def stats(D, pol, seeds):
    rho = spearman(med(D, "sim", pol, seeds), med(D, "mn", pol, seeds))
    m, s = [med(D, "mn", pol, seeds, (r,)) for r in (1, 2)], [med(D, "sim", pol, seeds, (r,)) for r in (1, 2)]
    return rho, st.mean(spearman(a, b) for a in s for b in m), spearman(*m)

def ci(x): x = sorted(x); return x[int(0.025 * len(x))], x[int(0.975 * len(x)) - 1]

def gate(D, pol, seeds, draws=10000, rng=None):
    rng = rng or random.Random(0)
    rho, sm, mm = stats(D, pol, seeds)
    boot = [rng.choices(seeds, k=len(seeds)) for _ in range(draws)]
    lo, hi = ci([spearman(med(D, "sim", pol, b), med(D, "mn", pol, b)) for b in boot])
    d = {(side, p, s): (D[side, p, s, 1][0] + D[side, p, s, 2][0]) / 2 for side in ("mn", "sim") for p in pol for s in seeds}
    wrong, n = [], 0
    for a, b in itertools.combinations(pol, 2):
        g = {side: {s: d[side, a, s] - d[side, b, s] for s in seeds} for side in ("mn", "sim")}
        m = st.mean(g["mn"].values()); l, h = ci([st.mean(g["mn"][s] for s in x) for x in boot[:2000]])
        if abs(m) >= GAP and l * h > 0:
            n += 1; q = st.mean(g["sim"].values())
            if q * m <= 0: wrong.append(f"{a} vs {b} (Mininet {100 * (math.exp(m) - 1):+.0f}%, sim {100 * (math.exp(q) - 1):+.0f}%)")
    rules = [p for p in pol if p != "oracle_now"]
    km, ks = dict(zip(pol, med(D, "mn", pol, seeds))), dict(zip(pol, med(D, "sim", pol, seeds)))
    bm, bs = min(rules, key=km.get), min(rules, key=ks.get); regret = math.exp(km[bs][0] - km[bm][0]) - 1
    c1, c2, c3, c4 = rho >= 0.8, lo >= 0.8 or sm >= mm - 0.05, n == 0 or 1 - len(wrong) / n >= 0.9, regret <= 0.10
    verdict = "FAIL" if not (c1 and c3 and c4) else "PASS" if c2 else "INCONCLUSIVE"
    return dict(rho=rho, lo=lo, hi=hi, sm=sm, mm=mm, n=n, wrong=wrong, bm=bm, bs=bs, regret=regret, verdict=verdict, km=km, ks=ks)

def selftest():
    rng = random.Random(1); pol, seeds = list("abcdefg"), list(range(10))
    def data(f): return {(sd, p, s, r): (f(sd, i) + rng.gauss(0, 0.1), 0.0) for sd in ("mn", "sim") for i, p in enumerate(pol) for s in seeds for r in (1, 2)}
    assert gate(data(lambda sd, i: 2 + i / 3), pol, seeds, 300)["verdict"] == "PASS"
    bad = gate(data(lambda sd, i: 2 + (i if sd == "mn" else 6 - i) / 3), pol, seeds, 300)
    assert bad["verdict"] == "FAIL" and len(bad["wrong"]) == bad["n"] > 0, bad
    print("selftest ok")

def main(d, out, jobs=12):
    want = open(os.path.join(d, "FROZEN.txt")).read()
    assert hashlib.sha256(open(H.__file__, "rb").read()).hexdigest() in want, "simulator changed since it was frozen: use new seeds"
    mn = {}
    for f in glob.glob(os.path.join(d, "*.json")):
        tier, sc, p, s, r = os.path.basename(f)[:-5].split("-"); x = json.load(open(f))
        if x["ctl_errors"]: print("controller errors", f, x["ctl_errors"][:1])
        mn[tier, sc, p, int(s), int(r[1:])] = val(x)
    with Pool(jobs) as P: sm = dict(P.imap_unordered(sim, sorted(mn), chunksize=4))
    L = ["# Validation v2: simulator vs repeated Mininet runs", "", "Rules fixed in `PLAN_V2.md` before the data. Made by `compare_v2.py`.", "",
         "| tier | workload | seeds | Spearman sim-Mininet [95% CI] | sim rep vs Mininet rep | Mininet r1 vs r2 | separated pairs right | best rule Mininet / sim (cost) | verdict |",
         "|---|---|---|---|---|---|---|---|---|"]
    det = []
    for tier, sc in sorted({k[:2] for k in mn}):
        keys = [k for k in mn if k[:2] == (tier, sc)]; pol = sorted({k[2] for k in keys})
        seeds = [s for s in sorted({k[3] for k in keys}) if all((tier, sc, p, s, r) in mn for p in pol for r in (1, 2))]
        if len(seeds) < 3: print("too few complete seeds", tier, sc, seeds); continue
        D = {(side, p, s, r): src[tier, sc, p, s, r] for side, src in (("mn", mn), ("sim", sm)) for p in pol for s in seeds for r in (1, 2)}
        g = gate(D, pol, seeds)
        L.append(f"| {tier} | {sc} | {len(seeds)} | {g['rho']:.2f} [{g['lo']:.2f}, {g['hi']:.2f}] | {g['sm']:.2f} | {g['mm']:.2f} | "
                 f"{g['n'] - len(g['wrong'])}/{g['n']} | {g['bm']} / {g['bs']} ({100 * g['regret']:.0f}%) | **{g['verdict']}** |")
        det += ["", f"## {tier}, {sc}", "", "| policy | Mininet p99 ms / loss | sim p99 ms / loss |", "|---|---|---|"]
        det += [f"| {p} | {math.exp(g['km'][p][0]):.1f} / {g['km'][p][1]:.2f}% | {math.exp(g['ks'][p][0]):.1f} / {g['ks'][p][1]:.2f}% |" for p in sorted(pol, key=g["km"].get)]
        if g["wrong"]: det += ["", "Wrong direction: " + "; ".join(g["wrong"])]
    open(out, "w").write("\n".join(L + det) + "\n"); print("\n".join(L + det))

if __name__ == "__main__":
    if sys.argv[1:] == ["selftest"]: selftest()
    else: main(sys.argv[1], sys.argv[2], int(sys.argv[4]) if len(sys.argv) > 4 else 12)
