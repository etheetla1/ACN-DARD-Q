# DARD-Q end-to-end run on Linux (2026-12-10)

Platform: Ubuntu 24.04 VM (Lima, Apple M4 Pro host, 4 vCPU, 6 GB), kernel Open vSwitch module, OVS 3.3.9, Mininet 2.3.0.
Topology: diamond h1–s1–s2–h2 with alternate s1–s3–s2; s1–s2 bottleneck 10 Mb/s, other links 100 Mb/s. No effective added link delay: `dardq/topo.py` passes `delay="1"` without a unit, which tc reads as about 1 µs, not the intended 1 ms.
Load: UDP iperf3 at 22 Mb/s h1→h2; probe: ping every 0.2 s for 35 s (175 sent). Agent: threshold reflex (7 Mb/s on s1→s2, hysteresis 85%, 0.8 s cooldown, 0.4 s poll). Not the DDQN.
5 runs per mode.

| Mode | Median RTT (ms), 5 runs | p99 RTT (ms) | Pings received / 175 | Time on alternate | Path flips per run |
|---|---|---|---|---|---|
| Baseline (fixed direct path) | 850–853 | 852–853 | 38–113 | 0% | 0 |
| Agent | 0.09–0.17 | 435–457 | 125–129 | 76–77% | 34 |

Findings: the agent removes the standing queue most of the time (median 0.09–0.17 ms vs ~851 ms), but it oscillates: once traffic leaves s1–s2, measured load drops below threshold and it moves back, 34 flips per 35 s run. The p99 (~445 ms) comes from these flips back onto the congested path. Baseline p99 understates its tail, since lost pings (35–78%) are not recorded.

Fixes needed to run at all (prototype had never run end to end): no controller but waitConnected=True (hang); interface `.ofport` does not exist (use `node.ports`); default links ignore bw/delay (TCLink); OpenFlow1.3-only switches queried with OF1.0 (`-O OpenFlow13`); ARP dropped by dst-MAC-only flows (autoStaticArp).
