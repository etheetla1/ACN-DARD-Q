# DARD-Q headroom test: is there room for a learned agent? (Dec 13, 2026)

**Question.** Is there a workload where *some* policy beats the best hand-written rule by >= 10% at p99, with the 95% CI lower end >= 10%? Kill rule (fixed in advance): a learned agent is worth building only if that holds in >= 2 workloads.

**Answer (simulator only, 30 paired seeds per cell, 2,940 runs).**
- Today's rules leave big gaps. The ECMP-test greedy rebalancer is beaten by 31–100% in 6 of 7 workloads.
- Most of those gaps close with **better rules**, not learning: a delay-aware optimizer on measured rates, re-run every 50 ms (`opt_fast`).
- Against `opt_fast`, the upper bounds clear the bar in exactly **2 workloads**: periodic bursts (`burst_per2`) and link failure (`fail3`). That just meets the kill rule, as an upper bound only.
- An agent that only *chooses among the rules* (`rule_oracle`) gets 15% in both, with CI lower ends of 10% and 8%. Learning has to capture almost all of that to pass. **The room for learning is real but thin.**
- **Caveat:** `opt_fast` assumes 50 ms traffic counters. OVS refreshes counters only every ~0.5 s. Under today's OVS timing (`opt_slow`), the gaps are much larger. Whether learning matters therefore depends on what the switch can measure, which must be measured next.

Not shown here: anything in Mininet. Every number below comes from the model in `headroom_sim.py`.

## Headroom over the best rule per workload (p99 one-way delay; lost packets count as infinite delay)

Paired per-seed gap = (rule − bound) / rule. Mean [95% bootstrap CI], 30 seeds.

| workload | best rule | its p99 (median ms) | rule_oracle (choose among rules) | oracle_now (true current rates) | oracle (true next 0.25 s) | >= 10% with CI? |
|---|---|---|---|---|---|---|
| equal2: 8 equal flows, 2 × 10 Mb/s | opt_fast | 14.4 | 1% [−1, 3] | 1% [−1, 3] | 1% [−1, 3] | no |
| shift2: flow sizes re-dealt at 15 s | opt_fast | 13.9 | 11% [8, 13] | 11% [9, 13] | 10% [9, 12] | no (borderline) |
| burst_rand2: random on/off | opt_fast | 86.3 | 8% [1, 14] | 11% [5, 17] | 8% [1, 15] | no |
| **burst_per2: periodic on/off** | opt_fast | 51.3 | 15% [10, 20] | **24% [17, 31]** | 18% [12, 24] | **yes** |
| unequal2: 10 vs 5 Mb/s paths | opt_fast | 21.0 | 8% [5, 12] | 8% [4, 12] | 7% [2, 10] | no |
| **fail3: 3 paths, one down 10–20 s** | opt_fast | 27.4 | 15% [8, 23] | **19% [13, 25]** | 17% [11, 23] | **yes** |
| leafspine_asym: degraded spine downlink (CONGA case) | opt_fast | 22.9 | 12% [9, 15] | 13% [9, 16] | 12% [9, 15] | no (borderline) |

Full per-policy medians (p99 / loss / p99 of delivered packets): `results/headroom_table.md`. Raw runs: `results/final30.jsonl`.

## How the gap shrank as rules improved (median p99 ms)

| workload | greedy (today) | + capacity-aware | + local / HULA-like | opt_slow (OVS timing) | opt_fast (50 ms) | oracle_now |
|---|---|---|---|---|---|---|
| shift2 | 21.0 | 21.0 | 16.2 / 19.2 | 17.2 | 13.9 | 12.4 |
| unequal2 | inf (9.6% loss) | 36.5 | 32.5 / 26.4 | 33.2 | 21.0 | 18.8 |
| fail3 | 154.6 | 154.6 | 47.1 / 78.6 | 84.2 | 27.4 | 22.6 |
| leafspine_asym | inf (7.6% loss) | 28.6 | inf / 30.4 | 33.5 | 22.9 | 19.7 |
| burst_per2 | 70.9 | 70.9 | 121.6 / 84.8 | inf (1.8% loss) | 51.3 | 37.2 |

**What this says.** The leap from today's greedy rule comes from three fixes, all of them rules:
1. A delay-aware objective, i.e. stop treating a 5 Mb/s link like a 10 Mb/s one.
2. Global visibility of the path; `local` fails completely on the asymmetric leaf-spine.
3. Reaction speed.

What is left after that is mostly about **knowing the true rates sooner** (oracle_now). Looking further ahead (`oracle`, 0.25 s) did *not* beat knowing the present well.

## Which remaining headroom is realistic for a learned agent

- **burst_per2 (periodic):** The pattern repeats, so an agent can learn to anticipate it. This is the most learnable gap.
- **fail3:** The gap is the transient right after the failure and recovery. An agent could learn a better failover placement. A smarter failover *rule* might close it too, so that rule must be tested first.
- **burst_rand2:** The traffic is memoryless, so the 11% bound is mostly unreachable.
- **shift2, leafspine_asym:** These sit at about 11–13%, below the CI bar. Learning cannot clear 10% here.

## What has not been checked yet

- **No Mininet validation.** The sim reproduces the single-path Mininet baseline: 33.2% vs 33% loss, p50 86 ms vs 90 ms. But its equal-split p99 is 14.4 ms vs Mininet's 10.7 ms, because its arrivals are burstier. Whether the *ranking* of rules holds in Mininet is unknown.
- **The bounds are heuristic, not exact optima.** They use an M/M/1 delay proxy, so true headroom could be somewhat larger.
- **TCP is not modelled.** Neither is packet reordering when a flow moves. HULA-like makes ~190 moves per run, which would hurt TCP.
- **The best rule per workload is picked after the fact** on the same seeds. That is itself an oracle, and it favours the rules, so the headroom figures are conservative.

See `../../STATUS.md` for every problem found, where it occurred, its cause and its fix.

## Reproduce
```
python3 headroom_sim.py selftest
python3 headroom_sim.py matrix --seeds 30 --jobs 12 --out results/x.jsonl   # ~12 min on the M4 Pro
python3 analyze.py results/x.jsonl
```
