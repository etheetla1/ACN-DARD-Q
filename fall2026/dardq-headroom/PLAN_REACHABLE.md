# Is the headroom reachable with measurable information? Fixed before the runs (Dec 13, 2026, after agent stage 1 lost on validation)

**Why.** `tier_selector` scores the rules' proposals with the true next 0.25 s. No controller has that. If the gain vanishes with realistic information,
no redesign of the stage-1 agent can win, and training should stop. No learning is used here. Test seeds 301-330 stay closed.

**Information ladder.** Same selector, same proposals, every 50 ms; only the rates used for scoring change:
1. `future`: true mean of the next 0.25 s (the published bound)
2. `now`: true current rates
3. `past100`: true mean of the last 0.1 s
4. `past500`: true mean of the last 0.5 s
5. `stale`: true mean from 0.75 s to 0.25 s ago (0.5 s counters at their average age, no counting noise)
6. `measured`: the controller's own counters, refresh-aligned (`opt_aligned.aligned`). Deployable as it is: a planner, not an agent.
`measured` gets 12 settings (every 0.05/0.25/0.5 s; window 0.5/1.0 s; switch only if score < 1.0 or 0.85 x current), tuned on training seeds 101-130 over the
training families, one setting for all. Rungs 1-5 also get the 0.85 margin as a variant, since switching has a cost; both are reported.

**Slow-selector bound.** `hindsight`: for each seed, the rule with the lowest p99 on controller timing rep 0, evaluated on rep 1. Bounds a selector that holds one rule all run.

**Evaluation.** Fresh seeds 501-530, all seven workloads. Baseline: best tuned rule per workload (incl. `opt_aligned`) on the same seeds. Gap and CI as before;
a workload counts at CI lower end >= 10%; the five validated workloads count.

**Reading, fixed now.**
- `measured` counts in >= 2: the win does not need learning. `measured` becomes the baseline an agent must beat.
- `measured` does not, but `stale` or `past500` counts in >= 2: reachable in principle; redesigning the agent is justified.
- `past100` is the best that counts in >= 2: needs fresh per-flow rates, which the default tier lacks. Only fresh port counters could supply part of it.
- Only `now`/`future` count, or fewer than 2 workloads at every rung below them: an agent at the default tier is not worth training on these workloads.

## Result, default tier (seeds 501-530, `results/reachable_table.md`)
Workloads that count (of five validated): future 2-3, now 2-3, past100 2-3, past500 1 (fail3), stale 0, measured 0. Hindsight (one rule per run): 1 (shift2).
By the reading above: the win needs per-flow rates from the last ~0.1 s, which the default tier lacks. Agent training stops at the default tier.

## Tuned tier (`max-revalidator=100`, 0.1 s counters): rules fixed before its runs
Same test with the tier's own ten rules (knobs tuned on seeds 201-210, refresh 0.1 s), a selector over those rules, and fresh seeds 531-560. Five validated workloads.
**The simulator has not passed a gate at this tier, so this only decides whether a Mininet gate is worth running.**
- Rungs, all with the 0.85 margin: `future`; `stale_t`, the true mean from 0.15 s to 0.05 s ago; `measured`, window 0.1/0.2/0.5/1.0 s x margin 1.0/0.85, tuned on seeds 101-115.
- `measured` counts in >= 2: a planner without learning wins; validate it in Mininet, it becomes the baseline.
- Only `stale_t` counts in >= 2: room for an agent; run the Mininet gate for this tier, then redesign the agent.
- Neither: no agent is worth training on these workloads at either tier. That is the final answer, no further tier is tried.

## Result, tuned tier (seeds 531-560, `results/reachable_tuned_table.md`)
Workloads that count: future 1 (fail3 19% [11, 27]), stale_t 0 (fail3 11% [1, 21] is closest), measured 0. **Outcome: neither.** No rule-selecting agent is worth training
on these workloads at either tier. Limits: simulator only at this tier; the selector is a heuristic (M/M/1 score), not a strict bound; UDP, small topologies; an agent that
infers rates from port counters or predicts bursts is not ruled out in principle, but even the true-future selector clears the bar in only one workload here.
