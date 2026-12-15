#!/bin/bash
# Validation v2 (PLAN_V2.md). Run as root in a VM: [OUT=v3] [SCEN="burst_rand2"] run_v2.sh SHARD NSHARDS SEED0 SEED1 TIER. Resumable.
cd "$(dirname "$0")"; O=${OUT:-v2}; mkdir -p $O
python3 - "$@" <<'P' > "/tmp/jobs_$O"
import os, random, sys
shard, n, s0, s1 = map(int, sys.argv[1:5]); tier = sys.argv[5]
base = dict(default="ecmp greedy local hula opt_slow opt_fast oracle_now", tuned="greedy_fast local hula opt_fast oracle_now")[tier].split()
extra = dict(default=dict(unequal2=["greedy_cap"], fail3=["opt_slow_sf"]), tuned=dict(fail3=["opt_fast_sf"]))[tier]
for rep in (1, 2):
    jobs = [(sc, p, s) for s in range(s0, s1 + 1) if (s + rep) % n == shard
            for sc in os.environ.get("SCEN", "shift2 unequal2 fail3 burst_per2").split() for p in base + extra.get(sc, [])]
    random.Random(f"{shard}-{rep}").shuffle(jobs)
    for j in jobs: print(*j, rep)
P
while read -r sc p s rep; do
  f="$O/$5-$sc-$p-$s-r$rep.json"; [ -s "$f" ] && continue
  mn -c >/dev/null 2>&1
  timeout 150 python3 mn_validate.py run --scenario $sc --policy $p --seed $s --revalidator $([ $5 = default ] && echo 500 || echo 100) \
    --trace "${f%.json}.trace" --out "$f" </dev/null 2>&1 | grep -v htb | tail -1 | cut -c1-160
  [ -s "$f" ] || echo "FAIL $f"
done < "/tmp/jobs_$O"
echo ALLDONE $5
