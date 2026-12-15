# Validation v4: simulator vs repeated Mininet runs

Rules fixed in `PLAN_V2.md` before the data. Made by `compare_v2.py`.

| tier | workload | seeds | Spearman sim-Mininet [95% CI] | sim rep vs Mininet rep | Mininet r1 vs r2 | separated pairs right | best rule Mininet / sim (cost) | verdict |
|---|---|---|---|---|---|---|---|---|
| default | burst_rand2 | 30 | 0.96 [0.89, 1.00] | 0.93 | 0.86 | 16/17 | hula / hula (0%) | **PASS** |

## default, burst_rand2

| policy | Mininet p99 ms / loss | sim p99 ms / loss |
|---|---|---|
| oracle_now | 79.2 / 0.16% | 78.5 / 0.15% |
| hula | 294.8 / 0.88% | 88.0 / 0.88% |
| opt_fast | 544.4 / 1.53% | 1000.0 / 1.33% |
| greedy | 1000.0 / 1.72% | 1000.0 / 1.78% |
| local | 1000.0 / 1.74% | 1000.0 / 1.70% |
| opt_slow | 1000.0 / 3.67% | 1000.0 / 3.56% |
| ecmp | 1000.0 / 5.98% | 1000.0 / 5.98% |

Wrong direction: greedy vs local (Mininet -33%, sim +4%)
