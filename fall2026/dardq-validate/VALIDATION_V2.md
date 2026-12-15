# Validation v2: simulator vs repeated Mininet runs

Rules fixed in `PLAN_V2.md` before the data. Made by `compare_v2.py`.

| tier | workload | seeds | Spearman sim-Mininet [95% CI] | sim rep vs Mininet rep | Mininet r1 vs r2 | separated pairs right | best rule Mininet / sim (cost) | verdict |
|---|---|---|---|---|---|---|---|---|
| default | burst_per2 | 10 | 0.96 [0.89, 1.00] | 0.96 | 1.00 | 16/16 | greedy / local (13%) | **FAIL** |
| default | fail3 | 10 | 0.90 [0.76, 1.00] | 0.93 | 0.98 | 21/21 | hula / hula (0%) | **PASS** |
| default | shift2 | 10 | 0.93 [0.71, 1.00] | 0.95 | 0.93 | 14/14 | local / local (0%) | **PASS** |
| default | unequal2 | 10 | 0.95 [0.76, 0.98] | 0.93 | 1.00 | 21/23 | local / local (0%) | **INCONCLUSIVE** |

## default, burst_per2

| policy | Mininet p99 ms / loss | sim p99 ms / loss |
|---|---|---|
| oracle_now | 34.2 / 0.05% | 37.3 / 0.05% |
| greedy | 45.5 / 0.13% | 54.5 / 0.26% |
| local | 51.5 / 0.12% | 41.6 / 0.23% |
| hula | 81.5 / 0.64% | 80.3 / 0.32% |
| opt_slow | 160.7 / 1.18% | 299.0 / 1.19% |
| opt_fast | 1000.0 / 2.70% | 1000.0 / 2.09% |
| ecmp | 1000.0 / 9.96% | 1000.0 / 9.95% |

## default, fail3

| policy | Mininet p99 ms / loss | sim p99 ms / loss |
|---|---|---|
| oracle_now | 20.1 / 0.07% | 22.7 / 0.05% |
| hula | 38.0 / 0.08% | 39.8 / 0.07% |
| local | 44.8 / 0.15% | 58.7 / 0.13% |
| opt_fast | 65.1 / 0.11% | 83.6 / 0.22% |
| opt_slow | 76.8 / 0.30% | 82.0 / 0.30% |
| opt_slow_sf | 83.2 / 0.31% | 80.4 / 0.34% |
| greedy | 88.2 / 0.58% | 91.2 / 0.60% |
| ecmp | 1000.0 / 13.27% | 1000.0 / 13.26% |

## default, shift2

| policy | Mininet p99 ms / loss | sim p99 ms / loss |
|---|---|---|
| local | 10.4 / 0.01% | 14.4 / 0.00% |
| oracle_now | 11.1 / 0.00% | 13.9 / 0.00% |
| greedy | 12.9 / 0.04% | 21.3 / 0.02% |
| hula | 13.8 / 0.00% | 16.6 / 0.00% |
| opt_slow | 29.0 / 0.04% | 35.4 / 0.06% |
| opt_fast | 30.6 / 0.00% | 35.6 / 0.00% |
| ecmp | 1000.0 / 10.24% | 1000.0 / 10.25% |

## default, unequal2

| policy | Mininet p99 ms / loss | sim p99 ms / loss |
|---|---|---|
| local | 18.2 / 0.01% | 24.9 / 0.03% |
| oracle_now | 18.7 / 0.00% | 21.3 / 0.00% |
| greedy_cap | 24.9 / 0.04% | 32.4 / 0.03% |
| opt_fast | 34.1 / 0.00% | 38.4 / 0.03% |
| hula | 43.5 / 0.01% | 32.9 / 0.00% |
| opt_slow | 96.0 / 0.12% | 98.5 / 0.18% |
| greedy | 1000.0 / 9.93% | 1000.0 / 9.71% |
| ecmp | 1000.0 / 11.95% | 1000.0 / 11.95% |

Wrong direction: hula vs local (Mininet +108%, sim -6%); hula vs opt_fast (Mininet +39%, sim -30%)
