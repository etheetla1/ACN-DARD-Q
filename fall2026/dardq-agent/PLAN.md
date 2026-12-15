# Learned agent: plan fixed before training (written Dec 13, 2026, before any agent code ran)

## Question
Can an agent that sees only what OVS can measure beat the best hand-written rule **that has the same measurement limits**?

## Hypotheses
- **H1 (rule selector).** A contextual bandit that picks, every decision epoch, which rule's proposal to apply beats the best *fixed* rule by >= 10% p99 in >= 2 workloads.
- **H0 (expected if H1 fails).** The best fixed rule is within 10%, because headroom against tier-matched rules is <= 15–24% (upper bounds, RESULTS.md) and an agent captures only part of it.

## Measurement tiers (measured on OVS 3.3.9, dardq-validate/)
| tier | per-flow counters | link (port) counters | install | rules allowed |
|---|---|---|---|---|
| default | refresh 0.5 s | fresh (10 ms) | 5 ms | ecmp, greedy, greedy_cap, local, hula, opt_slow, opt_slow_sf |
| tuned (`max-revalidator=100`) | refresh 0.1 s | fresh | 5 ms | + greedy_fast, opt_fast, opt_fast_sf |

The agent at tier X is compared **only** with rules at tier X.

## Agent stages (stop at the first that suffices; a later stage runs only if the earlier one gains and leaves headroom)
1. **Rule selector (contextual bandit).** Action = one tier rule, or "keep". Epsilon-greedy over a tabular context.
2. **Masked tabular Q-routing.** Per-flow path choice, masked to live paths and to paths the safety filter accepts.
3. **Small DDQN.** Only if 1 or 2 gains and headroom remains.

## Inputs (features), all measurable on a real controller at the tier's staleness
- max and spread of link utilisation (fresh port counters, last 50 ms and 0.5 s)
- whether a link is known down, and time since the last up/down event
- change in measured per-flow rates since the previous counter refresh
- link-load periodicity: autocorrelation of total load at lags of 0.25–1.0 s over the last 2 s
- the action taken last epoch

**Not allowed as inputs:** true rates, future rates, scenario name, seed, wall-clock time within the run.

Reward (used only for training, never as an input): minus the simulator's per-epoch queueing delay on the worst used path, with a large penalty per dropped packet.

## Data splits
- **Seeds:** train 101–130; validation 201–210 (tuning, early stopping, the "best fixed rule" choice); **test 301–330, opened once.**
- **Held-out family:** `unequal2` is never trained on.
- **Changed parameters at test:** load ×1.15, burst period 0.6 s instead of 1.0 s, B-path capacity 7.5 instead of 10 or 5 Mb/s.
- **Agent training seeds:** 5 independent learner seeds. Every one is reported, failures included.

## Baselines and controls
- **Primary baseline:** the best *single* rule per tier, chosen on validation seeds across all workloads, fixed in advance.
- **Secondary:** the best rule per workload chosen on validation seeds. The best rule per workload on test seeds is reported too, labelled as an oracle.
- **Equal tuning budget:** each rule's main knob (window, threshold) gets the same number of validation evaluations as the agent's hyper-parameter search (12 configurations).
- **Controls:** a random selector over the same actions, and a feature ablation dropping each feature group in turn.

## Metrics and statistics
- **Primary:** p99 one-way delay with lost packets counted as infinite, as a paired per-seed gap vs the baseline. Mean with 95% bootstrap CI over the 30 test seeds.
- **Always reported alongside:**
  - loss %, so dropping packets cannot look like low delay;
  - worst-flow loss;
  - p99 of delivered packets;
  - flow moves per run;
  - whole-run and settled numbers (excluding 2 s after a shift or failure);
  - the median and range over learner seeds.

## Kill rule (unchanged from the design plan)
The agent continues to Mininet only if it is >= 10% better at p99 than the primary baseline in >= 2 workloads, with the CI excluding zero, in simulation on the test seeds.

**Across learner seeds:** the agent passes only if the kill rule holds for at least 3 of the 5 learner seeds.

**Config choice:** among the 4 configs (epoch 0.25/0.5 s × epsilon 0.1/0.2), pick the one with the lowest median, over learner seeds, of mean log-p99 on validation seeds. Inf (loss > 1%) counts as 1000 ms.

**Ablation shortcut (stated in advance):** the first ablation zeroes one feature at decision time using the full agent's table. Agents are retrained per ablation only if the agent passes the kill rule.

## Mininet recheck (only if it passes)
- Freeze the agent.
- Run 10+ paired seeds against the best tier rules on the workloads where it won.
- A simulator win that does not hold in Mininet does not count.
- Add a TCP workload if time allows.

## Simulator prerequisite
Training starts only after the Mininet validation shows the simulator ranks the rules the same way as Mininet (Spearman >= 0.8 per workload, on the 9 default-tier policies). If not, fix the simulator first.

## Amendment, Dec 13, 2026, 23:10 (before any training)
- **Prerequisite met:** the simulator passed on shift2, unequal2, fail3, burst_per2 (`VALIDATION_V3.md`) and burst_rand2 (`VALIDATION_V4.md`); the three go conditions in `PLAN_V4.md` hold.
- **Tier:** default only. The tuned tier has not been validated.
- **Counted workloads:** the kill rule counts only those five. equal2 and leafspine_asym are trained on and reported, not counted.
- **Primary baseline:** `greedy_cap`, knob x0.5, the best single rule on validation seeds (`runs/baselines_default.json`). Secondary: the best rule per workload on the same
  seeds. For unequal2, which is held out of tuning, the secondary is the primary.
- **Kill rule as coded in `score.py`:** standard condition; paired gap (rule - agent) / rule, inf vs finite = 100%, both inf = 0; mean >= 10% with the CI lower end > 0, in >= 2 counted
  workloads, for >= 3 of 5 learner seeds. Shifted condition, secondary baseline and random selector are reported.
- **Two agent bugs fixed, with self-tests:** the `periodic` feature was always 0 at the real snapshot cycle; the agent was not charged for the search time of the rule it picked.
