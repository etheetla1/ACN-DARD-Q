#!/bin/bash
# Extra calibration repeats. Run as root in a VM: run_extra.sh OUTDIR "SCENARIOS" "POLICIES" SEED0 SEED1 "REPS". Default tier, resumable.
cd "$(dirname "$0")"; mkdir -p "$1"
for r in $6; do for s in $(seq $4 $5); do for sc in $2; do for p in $3; do
  f="$1/default-$sc-$p-$s-r$r.json"; [ -s "$f" ] && continue
  mn -c >/dev/null 2>&1
  timeout 150 python3 mn_validate.py run --scenario $sc --policy $p --seed $s --revalidator 500 --trace "${f%.json}.trace" --out "$f" </dev/null 2>&1 | grep -v htb | tail -1 | cut -c1-160
  [ -s "$f" ] || echo "FAIL $f"
done; done; done; done; echo ALLDONE
