#!/bin/bash
# Mininet validation matrix. Resumable: skips runs whose JSON exists. Run as root in the VM.
cd "$(dirname "$0")"; mkdir -p mn
run() { # tier revalidator policies
  for sc in shift2 unequal2 fail3 burst_per2; do for seed in 1 2 3 4 5; do for p in $3; do
    f="mn/$1-$sc-$p-$seed.json"; [ -s "$f" ] && continue
    mn -c >/dev/null 2>&1
    timeout 150 python3 mn_validate.py run --scenario $sc --policy $p --seed $seed --revalidator $2 --out "$f" 2>&1 | grep -v htb | tail -1 || echo "FAIL $f"
  done; done; done
}
run default 500 "ecmp greedy greedy_cap local hula opt_slow opt_slow_sf opt_fast oracle_now"
run tuned 100 "greedy_fast local hula opt_fast opt_fast_sf oracle_now"
echo ALLDONE
