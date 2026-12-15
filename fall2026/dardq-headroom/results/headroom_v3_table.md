## Simulator, tuned rules, seeds 401-430 (first four rows decide)

| workload | best rule | p99 ms | selector p99 | selector gap [95% CI] | oracle_now p99 | oracle_now gap [95% CI] |
|---|---|---|---|---|---|---|
| shift2 | greedy | 10.6 | 11.1 | 17% [5, 31] | 11.2 | 16% [2, 30] |
| unequal2 | local | 17.6 | 19.1 | 13% [-3, 30] | 18.9 | 13% [-4, 30] |
| fail3 | hula | 49.5 | 20.9 | 51% [43, 59] **yes** | 21.2 | 51% [43, 58] **yes** |
| burst_per2 | local | 60.8 | 56.4 | -5% [-22, 12] | 37.5 | 23% [9, 36] |
| equal2 | greedy | 9.4 | 9.6 | -1% [-2, 1] | 9.4 | -0% [-2, 1] |
| burst_rand2 | hula | 87.5 | 75.8 | 30% [20, 42] **yes** | 69.9 | 34% [24, 45] **yes** |
| leafspine_asym | greedy_cap | 31.3 | 18.9 | 43% [33, 53] **yes** | 18.8 | 44% [33, 53] **yes** |

## Mininet, untuned rules, seeds 31-60 (2 repeats averaged)

| workload | best rule | p99 ms | oracle_now p99 | oracle_now gap [95% CI] |
|---|---|---|---|---|
| shift2 | greedy | 11.9 | 11.3 | 29% [12, 46] **yes** |
| unequal2 | local | 19.4 | 17.9 | 15% [3, 29] |
| fail3 | local | 42.2 | 19.1 | 46% [35, 55] **yes** |
| burst_per2 | local | 65.4 | 38.7 | 39% [24, 54] **yes** |
