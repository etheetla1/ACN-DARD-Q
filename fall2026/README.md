# DARD-Q fall 2026 experiments

This folder holds the experiments run after the spring 2026 course prototype (the rest of this repo). They replace the prototype's fast-path numbers, which were synthetic (see the note in the top-level README).

| Folder | What it tests | Main result |
|---|---|---|
| `filter-sim/` | Whether the per-hop next-hop safety filter bounds total path length | It does not. Excess adds up across hops. On 800 random graphs, an adversarial agent pushed over 99% of packets past the bound in the worst settings. A corrected filter with one length budget per packet kept all 128,000 test packets within it. |
| `dardq-stageA/` | Fixed Mininet + Open vSwitch runs of the original demand-triggered single-path rule | The rule removed a single-path overload that cost the fixed baseline 34 to 36% of probes, losing at most one probe per run. |
| `dardq-ecmp/` | Traffic split into 8 flows, hand-written rebalancer vs OVS ECMP hashing | ECMP collided onto one path in 10 of 20 runs. The rebalancer avoided it. |
| `dardq-validate/` | OVS counter measurements, and a packet simulator checked against Mininet on the same traffic | OVS refreshes per-flow counters every 0.5 s by default. After fixing the simulator and controller bugs that Mininet exposed, the simulator picked the same best rule as Mininet in all five workloads (30 seeds each). See `VALIDATION_V4.md`. |
| `dardq-headroom/` | How much room is left above the best fixed rule | Even a perfect selector limited to counters a real controller can read beats the best fixed rule by less than 10% in every workload. |
| `dardq-agent/` | Pre-registered plan (`PLAN.md`) and code for a learned rule selector | The trained selector did worse than the best fixed rule, so agent training stopped. |

Raw per-run traces for validation rounds v2 to v4 (about 295 MB) are not included. The summaries, scripts and `sim_vs_mn.json` are.

Mininet runs used Ubuntu 24.04 with Open vSwitch 3.3.9 (kernel datapath) in a Lima VM.
