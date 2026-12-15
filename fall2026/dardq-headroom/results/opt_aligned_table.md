opt_aligned [0.25, 1.0, 0.85] 

| workload | best old rule | p99 | opt_aligned p99 | gap [CI] | selector p99 | gap [CI] | oracle_now p99 | gap [CI] |
| equal2 | greedy | 9.4 | 9.6 | -2% [-4, -0] | 9.6 | -1% [-2, 1] | 9.4 | -0% [-2, 1] |
| shift2 | greedy | 10.6 | 14.1 | -110% [-183, -43] | 11.1 | 17% [5, 31] | 11.2 | 16% [2, 30] |
| burst_rand2 | hula | 87.5 | inf | -80% [-93, -64] | 75.8 | 30% [20, 42] **yes** | 69.9 | 34% [24, 45] **yes** |
| burst_per2 | local | 60.8 | 85.9 | -71% [-110, -37] | 56.4 | -5% [-22, 12] | 37.5 | 23% [9, 36] |
| unequal2 | local | 17.6 | 24.4 | -128% [-236, -45] | 19.1 | 13% [-3, 30] | 18.9 | 13% [-4, 30] |
| fail3 | hula | 49.5 | 58.7 | -22% [-50, 2] | 20.9 | 51% [43, 59] **yes** | 21.2 | 51% [43, 58] **yes** |
| leafspine_asym | greedy_cap | 31.3 | 57.5 | -115% [-197, -44] | 18.9 | 43% [33, 53] **yes** | 18.8 | 44% [33, 53] **yes** |

| workload | opt_aligned as the baseline | p99 | selector p99 | gap [CI] | oracle_now p99 | gap [CI] |
| equal2 | opt_aligned | 9.6 | 9.6 | 1% [-0, 3] | 9.4 | 1% [-1, 4] |
| shift2 | opt_aligned | 14.1 | 11.1 | 34% [21, 46] **yes** | 11.2 | 33% [20, 46] **yes** |
| burst_rand2 | opt_aligned | inf | 75.8 | 96% [89, 100] **yes** | 69.9 | 97% [92, 100] **yes** |
| burst_per2 | opt_aligned | 85.9 | 56.4 | 30% [6, 51] | 37.5 | 55% [39, 69] **yes** |
| unequal2 | opt_aligned | 24.4 | 19.1 | 36% [23, 48] **yes** | 18.9 | 36% [24, 49] **yes** |
| fail3 | opt_aligned | 58.7 | 20.9 | 52% [44, 60] **yes** | 21.2 | 51% [43, 59] **yes** |
| leafspine_asym | opt_aligned | 57.5 | 18.9 | 53% [41, 65] **yes** | 18.8 | 54% [42, 65] **yes** |

| workload | best rule incl. opt_aligned | p99 | selector p99 | gap [CI] | oracle_now p99 | gap [CI] |
| equal2 | greedy | 9.4 | 9.6 | -1% [-2, 1] | 9.4 | -0% [-2, 1] |
| shift2 | greedy | 10.6 | 11.1 | 17% [5, 31] | 11.2 | 16% [2, 30] |
| burst_rand2 | hula | 87.5 | 75.8 | 30% [20, 42] **yes** | 69.9 | 34% [24, 45] **yes** |
| burst_per2 | local | 60.8 | 56.4 | -5% [-22, 12] | 37.5 | 23% [9, 36] |
| unequal2 | local | 17.6 | 19.1 | 13% [-3, 30] | 18.9 | 13% [-4, 30] |
| fail3 | hula | 49.5 | 20.9 | 51% [43, 59] **yes** | 21.2 | 51% [43, 58] **yes** |
| leafspine_asym | greedy_cap | 31.3 | 18.9 | 43% [33, 53] **yes** | 18.8 | 44% [33, 53] **yes** |
