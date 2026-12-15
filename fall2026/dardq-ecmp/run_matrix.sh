#!/bin/bash
# 5 modes x 2 scenarios x 10 seeds. Order of modes rotates per seed so drift does not favour one.
cd ~/dardq-ecmp && mkdir -p results
M=(direct old_agent ecmp split_agent oracle)
for seed in $(seq 1 10); do for sc in equal shift; do for k in 0 1 2 3 4; do
  m=${M[$(((k+seed)%5))]}; sudo mn -c >/dev/null 2>&1
  sudo timeout 120 python3 ecmp_test.py run --mode $m --scenario $sc --seed $seed --out results/${sc}_${m}_s${seed}.json 2>&1 | tail -1
done; done; done
echo MATRIX_DONE
