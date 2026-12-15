# DARD-Q Stage A results (Dec 13, 2026)

Setup: Lima VM (Ubuntu 24.04, kernel Open vSwitch, Mininet 2.3.0) on an M4 Pro. Diamond topology h1–s1–s2–h2, with an alternate path s1–s3–s2. The direct link is 10 Mb/s; all others are 100 Mb/s; every link has 1 ms delay. A 22 Mb/s UDP flood starts at a random time in [5, 15] s, chosen by seed. Ping runs every 0.2 s for 35 s. There are 5 seeds per cell. Code: `project/dardq-stageA/` (a patched copy; the user's repo is unchanged).

| Queue (packets) | Mode | Loss (mean) | p50 RTT after onset | p99 RTT after onset | Path changes | Reaction after onset |
|---|---|---|---|---|---|---|
| 100 | baseline (static direct) | 35.9% | 90.0–90.2 ms | 90.3–90.9 ms | 0 | – |
| 100 | static_alt (oracle) | 0% | 8.1 ms | 8.2–9.0 ms | 0 | – |
| 100 | agent | 0.1% (1 ping in 1 run) | 8.1 ms | 8.8–9.0 ms | 1 | 0.11–0.18 s |
| 1000 | baseline | 33.5% | 855–856 ms | 857–858 ms | 0 | – |
| 1000 | static_alt | 0% | 8.1 ms | 8.1–8.3 ms | 0 | – |
| 1000 | agent | 0.1% (1 ping in 1 run) | 8.1 ms | 8.2–8.9 ms | 1 | 0.09–0.18 s |

Ranges are across the 5 seeds. In one run (q1000, seed 5) the summary reports 2 "path changes". That is a counting artifact: the update log shows a single decision at 12.16 s, applied to s1, s2 and s3 within 10 ms.

## What this shows
- The prototype runs end to end on real kernel OVS. The baseline matches theory: queueing delay = queue × 1066 B × 8 / 10 Mb/s (85 ms for 100 packets, 853 ms for 1000 packets), plus a ~6–8 ms base RTT.
- The fixed agent reacts within about 0.1–0.2 s of the flood, changes path once, does not flap, and matches the static-alternate oracle to within about 1 ms at p99.

## What it does not show
- That DARD-Q beats a sensible operator. The oracle (pin the alternate path) does just as well, because the alternate path has 10x the capacity.
- Anything about the learned (DDQN) agent or the LLM auditor. The agent here is a threshold heuristic.
- A realistic workload. These tests have still not been run: split traffic where neither path alone suffices (vs ECMP), TCP, multiple flows, and larger topologies.
- Per-router update-rate statistics. This topology has one central decision point.
