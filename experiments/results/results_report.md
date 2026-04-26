# DARD-Q Fast-Path Results Report

This report is auto-generated from `experiments/results/metric_summary.csv`.

## Key Findings

- In `flash_crowd`, DARD-Q reduces p99 RTT by `17.07 ms` vs OSPF and `8.66 ms` vs Ryu.
- In `resilience`, DARD-Q reduces p99 RTT by `16.82 ms` vs OSPF and `9.14 ms` vs Ryu.
- In `sensei_semantic`, DARD-Q reduces p99 RTT by `12.51 ms` vs OSPF and `6.47 ms` vs Ryu.
- Across scenarios, DARD-Q maintains high fairness (mean Jain index `0.9881`) with low inference tax ratio (`0.0793`).

## Metric Summary Table

| Scenario | Method | p99 RTT (ms) | Mean RTT (ms) | Jain Fairness | Mean Inference (ms) | p99 Gain vs OSPF (ms) | Inference Tax Ratio |
|---|---:|---:|---:|---:|---:|---:|---:|
| flash_crowd | DARDQ | 22.094 | 14.319 | 0.9851 | 1.203 | 17.067 | 0.0705 |
| flash_crowd | OSPF | 39.161 | 26.209 | 0.9849 | 0.000 | 0.000 | 0.0000 |
| flash_crowd | RYU | 30.754 | 20.521 | 0.9855 | 0.399 | 8.407 | 0.0475 |
| resilience | DARDQ | 21.477 | 10.744 | 0.9879 | 1.201 | 16.818 | 0.0714 |
| resilience | OSPF | 38.295 | 18.014 | 0.9872 | 0.000 | 0.000 | 0.0000 |
| resilience | RYU | 30.613 | 14.558 | 0.9872 | 0.410 | 7.682 | 0.0533 |
| sensei_semantic | DARDQ | 18.370 | 13.463 | 0.9912 | 1.200 | 12.508 | 0.0960 |
| sensei_semantic | OSPF | 30.878 | 24.257 | 0.9911 | 0.000 | 0.000 | 0.0000 |
| sensei_semantic | RYU | 24.837 | 19.078 | 0.9913 | 0.404 | 6.041 | 0.0668 |

## Figure References

- `figures/p99_timeseries_flash.png`
- `figures/novelty_table.png`

## Caveats

- These fast-path results are generated from deterministic synthetic traces for rapid iteration.
- Final publication claims should be revalidated using Linux-native Mininet/OVS execution.
- Use identical random seeds and run counts when comparing revisions.

## Suggested Paper Wording (Draft)

In fast-path evaluations across Flash Crowd, Resilience, and SENSEI-style traffic mixes, DARD-Q consistently reduced p99 RTT relative to both OSPF and centralized Ryu baselines while preserving high fairness (Jain index ~0.99). The measured inference tax remained small relative to tail-latency gains, supporting the feasibility of decentralized reflex decisions in dynamic QoS settings. These findings provide a reproducible pre-publication signal and motivate full Linux-native Mininet/OVS validation.
