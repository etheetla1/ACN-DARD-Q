# Simulator vs Mininet (same scenario, policy, seed and counter tier)

Cells: median p99 ms (loss = inf) / mean loss % over seeds. Rank key = (p99, loss).


## Summary

| scenario | tier | Spearman | pairwise agreement | best (Mininet) | best (sim) |
|---|---|---|---|---|---|
| burst_per2 | tuned (0.1 s counters) | 0.90 | 81% | oracle_now | oracle_now |
| fail3 | tuned (0.1 s counters) | 0.93 | 72% | oracle_now | hula |
| shift2 | tuned (0.1 s counters) | 0.80 | 73% | greedy_fast | oracle_now |
| unequal2 | tuned (0.1 s counters) | 0.46 | 57% | greedy_fast | hula |
| burst_per2 | default (0.5 s counters) | 0.79 | 81% | oracle_now | oracle_now |
| fail3 | default (0.5 s counters) | 0.88 | 80% | oracle_now | oracle_now |
| shift2 | default (0.5 s counters) | 0.67 | 72% | greedy | local |
| unequal2 | default (0.5 s counters) | 0.76 | 78% | local | oracle_now |


## burst_per2, tuned (0.1 s counters)

| policy | Mininet p99 / loss | sim p99 / loss | Mininet worst-flow loss | ctl overruns |
|---|---|---|---|---|
| greedy_fast | 87.9 / 0.93% | inf / 1.02% | 2.36% | 12 |
| hula | 72.1 / 0.36% | 46.8 / 0.04% | 0.82% | 64 |
| local | 80.8 / 0.66% | 79.5 / 0.36% | 1.51% | 15 |
| opt_fast | 68.8 / 0.31% | 70.7 / 0.11% | 0.72% | 38 |
| opt_fast_sf | 79.9 / 0.35% | 70.7 / 0.11% | 0.80% | 40 |
| oracle_now | 38.7 / 0.00% | 36.7 / 0.00% | 0.00% | 28 |

Spearman (medians) = **0.90**; per-seed pairwise agreement = 57/70 (81%); best in Mininet = oracle_now, best in sim = oracle_now

## fail3, tuned (0.1 s counters)

| policy | Mininet p99 / loss | sim p99 / loss | Mininet worst-flow loss | ctl overruns |
|---|---|---|---|---|
| greedy_fast | 55.2 / 0.17% | 35.2 / 0.13% | 0.47% | 81 |
| hula | 23.3 / 0.08% | 20.3 / 0.13% | 0.27% | 69 |
| local | 32.6 / 0.08% | 29.7 / 0.06% | 0.30% | 68 |
| opt_fast | 41.9 / 0.13% | 30.2 / 0.05% | 0.40% | 411 |
| opt_fast_sf | 41.0 / 0.10% | 30.2 / 0.05% | 0.38% | 406 |
| oracle_now | 19.2 / 0.07% | 21.7 / 0.06% | 0.34% | 449 |

Spearman (medians) = **0.93**; per-seed pairwise agreement = 49/68 (72%); best in Mininet = oracle_now, best in sim = hula

## shift2, tuned (0.1 s counters)

| policy | Mininet p99 / loss | sim p99 / loss | Mininet worst-flow loss | ctl overruns |
|---|---|---|---|---|
| greedy_fast | 9.7 / 0.00% | 14.4 / 0.00% | 0.00% | 2 |
| hula | 13.6 / 0.00% | 14.4 / 0.00% | 0.00% | 30 |
| local | 12.0 / 0.00% | 14.4 / 0.00% | 0.00% | 2 |
| opt_fast | 28.8 / 0.00% | 15.8 / 0.00% | 0.00% | 68 |
| opt_fast_sf | 22.0 / 0.01% | 15.8 / 0.00% | 0.03% | 68 |
| oracle_now | 11.1 / 0.00% | 13.7 / 0.00% | 0.00% | 4 |

Spearman (medians) = **0.80**; per-seed pairwise agreement = 48/66 (73%); best in Mininet = greedy_fast, best in sim = oracle_now

## unequal2, tuned (0.1 s counters)

| policy | Mininet p99 / loss | sim p99 / loss | Mininet worst-flow loss | ctl overruns |
|---|---|---|---|---|
| greedy_fast | 16.3 / 0.00% | 22.5 / 0.00% | 0.00% | 4 |
| hula | 17.1 / 0.00% | 20.2 / 0.00% | 0.00% | 26 |
| local | 16.9 / 0.00% | 21.7 / 0.00% | 0.00% | 4 |
| opt_fast | 26.0 / 0.00% | 22.7 / 0.00% | 0.00% | 70 |
| opt_fast_sf | 26.3 / 0.00% | 22.7 / 0.00% | 0.00% | 68 |
| oracle_now | 18.1 / 0.00% | 20.5 / 0.00% | 0.00% | 3 |

Spearman (medians) = **0.46**; per-seed pairwise agreement = 39/68 (57%); best in Mininet = greedy_fast, best in sim = hula

## burst_per2, default (0.5 s counters)

| policy | Mininet p99 / loss | sim p99 / loss | Mininet worst-flow loss | ctl overruns |
|---|---|---|---|---|
| ecmp | 80.5 / 0.43% | 83.4 / 0.43% | 1.19% | 1 |
| greedy | 62.5 / 0.06% | 79.8 / 0.18% | 0.19% | 3 |
| greedy_cap | 62.6 / 0.02% | 79.8 / 0.18% | 0.06% | 1 |
| hula | 76.8 / 0.55% | 72.6 / 0.02% | 1.06% | 58 |
| local | 87.4 / 0.51% | inf / 1.94% | 1.28% | 8 |
| opt_fast | 87.2 / 1.26% | inf / 2.17% | 2.60% | 24 |
| opt_slow | inf / 2.57% | 84.4 / 1.07% | 4.82% | 5 |
| opt_slow_sf | inf / 2.86% | 84.4 / 1.07% | 5.55% | 10 |
| oracle_now | 42.8 / 0.00% | 36.7 / 0.00% | 0.00% | 45 |

Spearman (medians) = **0.79**; per-seed pairwise agreement = 137/170 (81%); best in Mininet = oracle_now, best in sim = oracle_now

## fail3, default (0.5 s counters)

| policy | Mininet p99 / loss | sim p99 / loss | Mininet worst-flow loss | ctl overruns |
|---|---|---|---|---|
| ecmp | inf / 8.81% | inf / 8.80% | 18.60% | 11 |
| greedy | 31.7 / 0.37% | 38.1 / 0.51% | 0.99% | 13 |
| greedy_cap | 80.3 / 0.49% | 38.1 / 0.51% | 1.42% | 16 |
| hula | 57.6 / 0.13% | 34.6 / 0.14% | 0.38% | 138 |
| local | 68.3 / 0.18% | 61.9 / 0.17% | 0.45% | 15 |
| opt_fast | 81.4 / 0.38% | inf / 2.55% | 1.05% | 375 |
| opt_slow | inf / 1.20% | 89.4 / 0.41% | 2.71% | 50 |
| opt_slow_sf | inf / 1.31% | 89.4 / 0.39% | 2.52% | 52 |
| oracle_now | 19.2 / 0.07% | 21.7 / 0.06% | 0.31% | 404 |

Spearman (medians) = **0.88**; per-seed pairwise agreement = 137/171 (80%); best in Mininet = oracle_now, best in sim = oracle_now

## shift2, default (0.5 s counters)

| policy | Mininet p99 / loss | sim p99 / loss | Mininet worst-flow loss | ctl overruns |
|---|---|---|---|---|
| ecmp | inf / 2.70% | inf / 2.70% | 6.73% | 1 |
| greedy | 10.9 / 0.04% | 15.4 / 0.01% | 0.13% | 3 |
| greedy_cap | 80.2 / 0.08% | 15.4 / 0.01% | 0.25% | 2 |
| hula | 13.2 / 0.00% | 15.4 / 0.00% | 0.00% | 40 |
| local | 17.0 / 0.00% | 13.5 / 0.00% | 0.00% | 2 |
| opt_fast | 40.0 / 0.02% | 48.3 / 0.02% | 0.04% | 25 |
| opt_slow | 83.2 / 0.19% | 18.6 / 0.03% | 0.43% | 8 |
| opt_slow_sf | 77.2 / 0.32% | 18.6 / 0.03% | 0.73% | 8 |
| oracle_now | 11.0 / 0.00% | 13.7 / 0.00% | 0.00% | 4 |

Spearman (medians) = **0.67**; per-seed pairwise agreement = 119/165 (72%); best in Mininet = greedy, best in sim = local

## unequal2, default (0.5 s counters)

| policy | Mininet p99 / loss | sim p99 / loss | Mininet worst-flow loss | ctl overruns |
|---|---|---|---|---|
| ecmp | inf / 14.19% | inf / 14.19% | 34.90% | 1 |
| greedy | inf / 7.97% | inf / 9.44% | 20.50% | 2 |
| greedy_cap | 23.8 / 0.10% | 25.3 / 0.06% | 0.27% | 3 |
| hula | 33.2 / 0.00% | 22.9 / 0.00% | 0.00% | 39 |
| local | 15.2 / 0.00% | 27.0 / 0.00% | 0.00% | 4 |
| opt_fast | 72.0 / 0.05% | 22.6 / 0.00% | 0.19% | 42 |
| opt_slow | inf / 7.18% | 52.9 / 0.00% | 12.33% | 7 |
| opt_slow_sf | inf / 7.00% | 52.9 / 0.00% | 12.23% | 9 |
| oracle_now | 18.1 / 0.00% | 20.5 / 0.00% | 0.00% | 4 |

Spearman (medians) = **0.76**; per-seed pairwise agreement = 137/175 (78%); best in Mininet = local, best in sim = oracle_now