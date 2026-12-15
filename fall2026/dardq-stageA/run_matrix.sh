#!/bin/bash
# Stage A matrix: {baseline, static_alt, agent} x seeds 1-5 x queue {100, 1000}, 35 s each.
cd ~/dardq-run
sudo service openvswitch-switch start >/dev/null 2>&1
for q in 100 1000; do for seed in 1 2 3 4 5; do for m in baseline static_alt agent; do
  sudo mn -c >/dev/null 2>&1
  sudo PYTHONPATH=$PWD timeout 120 python3 -m dardq.experiment --mode $m --duration 35 --queue-pkts $q --seed $seed \
    --out results/stageA/q${q}/${m}_s${seed}.csv 2>&1 | grep -v sch_htb | tail -1
done; done; done
echo MATRIX_DONE
