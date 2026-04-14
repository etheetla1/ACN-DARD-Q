---
marp: true
theme: default
size: 16:9
math: false
paginate: true
footer: "DARD-Q — CSC 8220 Advanced Computer Networks"
style: |
  section {
    font-size: 28px;
    padding: 52px 64px 88px 64px;
  }
  h1 { font-size: 56px; }
  h2 { font-size: 42px; }
  h3 { font-size: 34px; }
  table {
    font-size: 22px;
  }
  th, td {
    padding: 8px 10px;
  }
  footer {
    font-size: 17px;
    opacity: 0.75;
  }
---

<!-- _class: lead -->
# DARD-Q
## Decentralized Agentic Routing for Dynamic QoS

**Elisha Theetla** · CSC 8220 · March 2026

---

## Motivation: the centralization bottleneck

- **Latency**: micro-bursts happen faster than a round-trip to a remote SDN controller can react.
- **Robustness**: the controller is a **single point of failure** and a trust/availability choke point.
- **Scale**: IoT and latency-sensitive workloads increase **control-plane** load faster than “one brain” can scale.

**Analogy**: like the nervous system, the network needs **local reflexes**—fast, local responses—while global policy can remain slower and more strategic.

---

## Problem definition

**Research question**: Can a **decentralized, agent-based** routing layer maintain **QoS** (low jitter, predictable tails) better than a **centralized SDN controller** under **high jitter** and **unpredictable congestion**?

**Scope**: Per-router agents observe **local** congestion signals, coordinate with **limited neighbor state**, and adjust forwarding—under **explicit safety rules** (e.g. hop/TTL caps) so learning never violates hard constraints.

---

## Approach: reflex agents at the router

- **State (local + light neighbor hints)**: queue / port utilization, RTT samples, neighbor density signal
- **Action (routing control)**: adjust forwarding preference (next-hop / weight preset)
- **Reward (QoE proxy)**: higher throughput + lower delay/jitter; optional multi-class fairness term
- **Coordination**: bounded “neighbor whispering” (compressed metrics, low rate)
- **Safety wrapper**: rule-based constraints (max hops / disallowed ports) that override unsafe actions

---

## Architecture (prototype)

```text
  h1 ---- s1 ---- s2 ---- h2
         |        (alternate)
         +--- s3 ---+
```

- **Bottleneck**: `s1–s2` stressed with bursty **iperf** traffic.
- **Alternate path**: `s1–s3–s2` relieves the bottleneck when local overload is detected.
- **Decentralized story**: a local agent watches a local port signal and flips local forwarding rules (no “brain in the cloud” required for the reflex).

---

## Novelty vs prior work (honest framing)

- **Versus centralized SDN (POX/Ryu)**: decisions are **local and fast** (reflex loop), reducing controller round-trip dependence.
- **Versus OSPF/BGP**: reacts to **measured congestion/QoS signals**, not only static shortest-path costs.
- **Versus DRL congestion control (Mutant/Spine)**: focuses on **routing/path selection** (topology choice), not only congestion control at the edge.
- **Versus dSDN**: adds an explicit **policy loop** (RL-shaped) plus a **safety wrapper**.
- **Versus Prudentia**: integrates a **fairness term** into the objective (multi-class QoS).
- **Versus CND-AODV**: uses **density** as part of the agent state to reduce oscillation/loops in dense settings.

---

## Evaluation plan (from ERP + prototype)

- **Environment**: **Mininet** + **Open vSwitch** (Linux or Docker); diamond topology with a controllable bottleneck.
- **Baselines**: static shortest-path forwarding vs **heuristic DARD-Q** (overload → shift to alternate path).
- **Workload**: **iperf3** UDP/TCP flash traffic; optional two classes (ports / DSCP) for priority story.
- **Metrics**: throughput, **p99-like** tail from ping samples, **convergence** time after link stress (scripted in `experiments/`).

---

## Results (preliminary)

![width:980px p99 latency: baseline vs DARD-Q prototype](../figures/p99_baseline_vs_dardq.png)

- **Interpretation**: under the same offered load, shifting traffic off the hot **s1–s2** link when utilization crosses a threshold reduces **queueing** and improves **tail latency**.
- **Caveat**: numbers are **environment-specific**; full baselines (OSPF, Ryu) remain **future work** for the course project.

---

## Key insights (so far)

1. **Local observability first**: even a simple utilization threshold on the **local** bottleneck port reproduces the “reflex” benefit in Mininet.
2. **Safety is cheap insurance**: hard constraints (forbidden ports, max path stretch) prevent pathological forwarding while the policy is still immature.
3. **Evaluation discipline matters**: identical topology, traffic seed, and duration make **baseline vs agent** comparisons defensible.

---

## Changes since the proposal & future work

**Changes (prototype phase)**  
- Narrowed to **Mininet+OVS** flow reconfiguration and a **heuristic** policy before full **RL** training.  
- **Neighbor whispering** stubbed (single-switch decision proves the pipeline).

**Next steps**  
- Tabular / lightweight **RL** on discretized actions; **Ryu/POX** baseline; **OSPF (FRR)** in the same topo; richer **fairness** term and failure recovery experiments.

---
