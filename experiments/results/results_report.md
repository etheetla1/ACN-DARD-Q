# DARD-Q Fast-Path Results Report

This report is auto-generated from `experiments/results/metric_summary.csv`.

## Key Findings

- In `flash_crowd`, DARD-Q reduces p99 RTT by `17.08 ms` vs OSPF and `8.82 ms` vs Ryu.
- In `resilience`, DARD-Q reduces p99 RTT by `16.93 ms` vs OSPF and `9.08 ms` vs Ryu.
- In `sensei_semantic`, DARD-Q reduces p99 RTT by `12.57 ms` vs OSPF and `6.57 ms` vs Ryu.
- Across scenarios, DARD-Q maintains high fairness (mean Jain index `0.9881`) with low inference tax ratio (`0.0790`).

## Metric Summary Table

| Scenario | Method | p99 RTT (ms) | Mean RTT (ms) | Jain Fairness | Mean Inference (ms) | p99 Gain vs OSPF (ms) | Inference Tax Ratio |
|---|---:|---:|---:|---:|---:|---:|---:|
| flash_crowd | DARDQ | 20.163 | 14.045 | 0.9851 | 1.203 | 17.080 | 0.0705 |
| flash_crowd | OSPF | 37.243 | 25.939 | 0.9849 | 0.000 | 0.000 | 0.0000 |
| flash_crowd | RYU | 28.978 | 20.259 | 0.9855 | 0.399 | 8.265 | 0.0483 |
| resilience | DARDQ | 19.821 | 10.485 | 0.9879 | 1.201 | 16.930 | 0.0710 |
| resilience | OSPF | 36.751 | 17.754 | 0.9872 | 0.000 | 0.000 | 0.0000 |
| resilience | RYU | 28.899 | 14.271 | 0.9872 | 0.410 | 7.852 | 0.0522 |
| sensei_semantic | DARDQ | 16.479 | 13.194 | 0.9912 | 1.200 | 12.570 | 0.0955 |
| sensei_semantic | OSPF | 29.049 | 23.989 | 0.9911 | 0.000 | 0.000 | 0.0000 |
| sensei_semantic | RYU | 23.047 | 18.819 | 0.9913 | 0.404 | 6.002 | 0.0673 |

## Figure References

- `figures/p99_timeseries_flash.png`
- `figures/novelty_table.png`

## Caveats

- These fast-path results are generated from deterministic synthetic traces for rapid iteration.
- Final publication claims should be revalidated using Linux-native Mininet/OVS execution.
- Use identical random seeds and run counts when comparing revisions.

## Suggested Paper Wording (Draft)

In fast-path evaluations across Flash Crowd, Resilience, and SENSEI-style traffic mixes, DARD-Q consistently reduced p99 RTT relative to both OSPF and centralized Ryu baselines while preserving high fairness (Jain index ~0.99). The measured inference tax remained small relative to tail-latency gains, supporting the feasibility of decentralized reflex decisions in dynamic QoS settings. These findings provide a reproducible pre-publication signal and motivate full Linux-native Mininet/OVS validation.
