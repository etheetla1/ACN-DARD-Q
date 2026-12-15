# Validation v3: simulator vs repeated Mininet runs

Rules fixed in `PLAN_V2.md` before the data. Made by `compare_v2.py`.

| tier | workload | seeds | Spearman sim-Mininet [95% CI] | sim rep vs Mininet rep | Mininet r1 vs r2 | separated pairs right | best rule Mininet / sim (cost) | verdict |
|---|---|---|---|---|---|---|---|---|
| default | burst_per2 | 30 | 0.96 [0.89, 1.00] | 0.96 | 0.93 | 18/18 | local / local (0%) | **PASS** |
| default | fail3 | 30 | 0.90 [0.76, 1.00] | 0.98 | 0.98 | 21/21 | local / local (0%) | **PASS** |
| default | shift2 | 30 | 0.96 [0.71, 1.00] | 0.96 | 0.96 | 19/19 | greedy / greedy (0%) | **PASS** |
| default | unequal2 | 30 | 1.00 [0.88, 1.00] | 0.98 | 0.98 | 25/25 | local / local (0%) | **PASS** |

## default, burst_per2

| policy | Mininet p99 ms / loss | sim p99 ms / loss |
|---|---|---|
| oracle_now | 38.7 / 0.00% | 38.6 / 0.00% |
| local | 61.5 / 0.32% | 62.2 / 0.38% |
| greedy | 67.7 / 0.24% | 62.6 / 0.35% |
| hula | 85.5 / 0.53% | 86.5 / 0.55% |
| opt_slow | 85.6 / 0.59% | 85.8 / 0.62% |
| opt_fast | 1000.0 / 1.95% | 1000.0 / 1.96% |
| ecmp | 1000.0 / 4.69% | 1000.0 / 4.69% |

## default, fail3

| policy | Mininet p99 ms / loss | sim p99 ms / loss |
|---|---|---|
| oracle_now | 19.0 / 0.06% | 18.8 / 0.07% |
| local | 38.7 / 0.10% | 47.5 / 0.13% |
| hula | 44.2 / 0.11% | 49.4 / 0.12% |
| opt_slow_sf | 71.4 / 0.29% | 79.6 / 0.37% |
| opt_fast | 71.7 / 0.14% | 75.9 / 0.16% |
| opt_slow | 76.2 / 0.36% | 71.3 / 0.34% |
| greedy | 85.9 / 0.43% | 86.4 / 0.44% |
| ecmp | 1000.0 / 9.63% | 1000.0 / 9.63% |

## default, shift2

| policy | Mininet p99 ms / loss | sim p99 ms / loss |
|---|---|---|
| oracle_now | 11.3 / 0.00% | 11.3 / 0.00% |
| greedy | 11.9 / 0.08% | 11.2 / 0.06% |
| local | 12.1 / 0.01% | 11.9 / 0.01% |
| hula | 14.9 / 0.00% | 15.7 / 0.00% |
| opt_fast | 31.3 / 0.00% | 29.3 / 0.00% |
| opt_slow | 35.1 / 0.05% | 34.2 / 0.10% |
| ecmp | 1000.0 / 6.59% | 1000.0 / 6.59% |

## default, unequal2

| policy | Mininet p99 ms / loss | sim p99 ms / loss |
|---|---|---|
| oracle_now | 17.9 / 0.00% | 17.9 / 0.00% |
| local | 19.3 / 0.01% | 19.4 / 0.01% |
| greedy_cap | 23.3 / 0.05% | 23.8 / 0.06% |
| opt_fast | 33.3 / 0.01% | 32.4 / 0.00% |
| hula | 34.1 / 0.01% | 35.3 / 0.00% |
| opt_slow | 75.9 / 0.12% | 84.5 / 0.22% |
| greedy | 1000.0 / 9.69% | 1000.0 / 10.24% |
| ecmp | 1000.0 / 12.75% | 1000.0 / 12.75% |
