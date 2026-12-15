#!/usr/bin/env python3
"""Mininet vs simulator for one policy with many repeats per seed (v2/ r1-r2 + extra/ r3-r8, seeds 11-20).
Permutation test on the per-seed difference of mean log p99. Usage: hula_bias.py POLICY SCENARIO..."""
import glob, itertools, json, math, statistics as st, sys
from multiprocessing import Pool
from compare_v2 import sim, val

if __name__ == "__main__":
    p = sys.argv[1]
    with Pool(12) as P:
        for sc in sys.argv[2:]:
            S = {}
            for a, v in P.imap_unordered(sim, [("default", sc, p, s, r) for s in range(11, 21) for r in range(1, 25)]): S.setdefault(a[3], []).append(v[0])
            D, m2 = [], {}
            for s in range(11, 21):
                m = [val(json.load(open(f)))[0] for f in sorted(glob.glob(f"v2/default-{sc}-{p}-{s}-r*.json")) + sorted(glob.glob(f"extra/default-{sc}-{p}-{s}-r*.json"))]
                D.append(st.mean(m) - st.mean(S[s])); m2[s] = m
            obs = abs(sum(D)); pv = sum(abs(sum(x * y for x, y in zip(D, sg))) >= obs - 1e-12 for sg in itertools.product((1, -1), repeat=10)) / 1024
            hi = lambda V: 100 * st.mean(x > math.log(60) for v in V.values() for x in v)
            print(f"{sc} {p}: Mininet/sim {100 * (math.exp(st.mean(D)) - 1):+.0f}%  sign-flip p = {pv:.3f}  runs with p99 > 60 ms: Mininet {hi(m2):.0f}% of {sum(map(len, m2.values()))}, sim {hi(S):.0f}% of {sum(map(len, S.values()))}  first-2-repeats only {100 * (math.exp(st.mean(st.mean(m2[s][:2]) - st.mean(S[s]) for s in m2)) - 1):+.0f}%")
            print("   per seed Mininet/sim %:", [round(100 * (math.exp(d) - 1)) for d in D])
