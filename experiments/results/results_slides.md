# DARD-Q Results Narration (Slides Mode)

Use these bullets directly in speaker notes.

## 30-Second Results Script

- We evaluated three scenarios: Flash Crowd, Resilience, and SENSEI-style mixed traffic.
- In all three, DARD-Q lowers p99 RTT compared with both OSPF and centralized Ryu.
- Fairness remains high, near Jain index 0.99, so gains are not achieved by starving other flows.
- Inference overhead is present but small relative to tail-latency improvement.
- These are fast-path synthetic traces; final claims will be revalidated on Linux-native Mininet/OVS.

## Scenario-by-Scenario Talking Points

- In `flash_crowd`, DARD-Q reduces p99 RTT by `17.07 ms` vs OSPF and `8.66 ms` vs Ryu.
- In `resilience`, DARD-Q reduces p99 RTT by `16.82 ms` vs OSPF and `9.14 ms` vs Ryu.
- In `sensei_semantic`, DARD-Q reduces p99 RTT by `12.51 ms` vs OSPF and `6.47 ms` vs Ryu.

## Figure Cue Lines

- `figures/p99_timeseries_flash.png`: 'This shows DARD-Q flattening the p99 spike during burst pressure.'
- `figures/novelty_table.png`: 'This table summarizes consistency across scenarios, fairness, and inference tax.'

## Presenter Caution Line

- 'These results are reproducible fast-path metrics; final publication numbers will come from Linux-native Mininet/OVS reruns.'
