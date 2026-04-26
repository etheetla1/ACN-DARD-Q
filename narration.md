# DARD-Q Narration Notes

This file combines:

1. A presentation-ready script for project progress.
2. A simple breakdown of technical terms used in the project.

---

## Presentation Script: DARD-Q Project Progress

Hello everyone,  
Our project is **DARD-Q: Decentralized Agentic Routing for Dynamic QoS**.

The core research question from our proposal was:  
**Can decentralized router-level agents maintain QoS better than centralized SDN during unpredictable congestion?**

From day one, our motivation was the **centralization bottleneck**.  
Traditional SDN architectures can introduce control-plane delay, especially during micro-burst congestion.  
So our idea was to add a "**reflex layer**" at routers where local decisions happen first, without always waiting for a central controller.

### What we proposed initially

In the proposal, we committed to:

1. Build a Mininet + OVS environment.
2. Compare against baseline systems like OSPF and centralized SDN.
3. Implement a decentralized agent policy using local state and limited neighbor coordination.
4. Evaluate throughput, delay, p99 behavior, and convergence under flash-crowd and failure scenarios.
5. Add safety controls like hop-count constraints to prevent harmful behavior.

### Midsemester checkpoint: what we had achieved

By the midsemester report, we had already:

- Built the simulation environment in Mininet/OVS.
- Established early baselines and experimental structure.
- Implemented a first DDQN-oriented agent pipeline conceptually.
- Identified core engineering challenges:
  - inference overhead ("inference tax"),
  - reward stability/fairness,
  - and occasional routing loop behavior in dynamic cases.
- Narrowed scope to **Layer 3 routing** to go deeper and keep rigor high.

That was an important pivot: prioritize a strong, defensible routing system over trying to do everything at once.

### Where we are now (current implementation)

At this point, we have a working end-to-end prototype pipeline:

- A diamond topology with a deliberate bottleneck (`h1-s1-s2-h2`, alternate via `s3`).
- OpenFlow rule installation for direct vs alternate paths.
- OVS utilities for live port statistics.
- A functioning reflex-style local agent:
  - monitors hot-link utilization,
  - switches to alternate path above threshold,
  - uses cooldown/hysteresis to reduce oscillation.
- Automated experiment runner:
  - baseline mode vs agent mode,
  - ping logging to CSV,
  - p99 comparison chart generation.
- Dockerized reproducible workflow and presentation-ready slides.

So practically, we now have a demonstrable system that can run, measure, and visualize behavior under controlled load.

### Honest progress vs original plan

If we map progress by major workstreams:

- Infrastructure + reproducible environment: **~95% complete**
- Routing/reflex control implementation: **~80% complete**
- Evaluation tooling + preliminary metrics: **~75% complete**
- Full RL training and policy optimization: **~35% complete**
- External baselines (OSPF/FRR + centralized Ryu/POX): **~30% complete**
- Neighbor whispering protocol (full version): **~25% complete**
- Stress-test matrix (flash crowd, resilience, multimedia priority): **~40% complete**

**Overall project progress: roughly 60-70% complete** toward the original proposal scope.  
A clear way to present this is: **about 65% complete** right now.

### What this means academically

The biggest win so far is that we moved from concept to an **operational prototype with measurable outputs**.  
We can now defend the architecture and method with actual runs, not just design claims.

The biggest remaining gap is the transition from a heuristic reflex agent to a fully tuned RL-based decentralized policy and completing all baseline comparisons.

### Closing line

In summary, DARD-Q has progressed from a research hypothesis to a reproducible prototype that already demonstrates the local-reflex routing concept and preliminary QoS gains.  
Our remaining phase is to complete full RL optimization, broaden baselines, and finish stress testing so the final report can make rigorous comparative claims.

---

## Simple Breakdown of Technical Terms

- **DARD-Q**: The project name; a routing system where each router makes local smart decisions to protect QoS.
- **QoS (Quality of Service)**: Network performance quality from the user perspective (speed, stability, reliability).
- **Decentralized routing**: Routing decisions are distributed across routers, not controlled by one central brain.
- **Agentic / agent-based**: Each router behaves like an agent that observes, decides, and reacts.
- **SDN (Software-Defined Networking)**: Networking model where a software controller centrally programs forwarding behavior.
- **Centralized controller (Ryu/POX)**: The central SDN "brain" that pushes routing/flow rules to switches.
- **Control-plane latency**: Delay caused while waiting for the controller to detect issues and push updates.
- **SPOF (Single Point of Failure)**: A component whose failure can disrupt the whole system.
- **Reflex routing**: Fast local reaction to congestion, similar to a biological reflex.
- **Mininet**: A network emulator for creating realistic virtual networks on one machine.
- **OVS (Open vSwitch)**: A software switch used in Mininet to forward packets.
- **OpenFlow**: Protocol for programming switch forwarding rules.
- **Topology**: The structure/layout of the network (how nodes are connected).
- **Diamond topology**: Your layout with two route choices between source and destination.
- **Bottleneck link**: The slowest or overloaded link limiting end-to-end performance.
- **Alternate path**: Secondary route used when the main path is congested.
- **Throughput (Mbps)**: Amount of data delivered per second.
- **Latency / Delay**: Time taken by data to travel from sender to receiver.
- **Jitter**: Variation in delay over time; high jitter means unstable quality.
- **p99 latency (99th percentile latency)**: A tail metric showing near-worst-case delay.
- **Convergence / settling time**: Time needed for the network to become stable after a change/failure.
- **Flash crowd**: Sudden traffic spike.
- **Resilience test**: Test of how well the system recovers from failures.
- **iperf3**: Tool used to generate controllable network traffic for experiments.
- **Ping RTT (Round-Trip Time)**: Time for a ping packet to go to destination and return.
- **CSV**: Comma-separated values file used for measurement logging.
- **Heuristic agent**: Rule-based decision logic (not fully learned RL).
- **Threshold**: Trigger point for changing behavior.
- **Hysteresis/Cooldown**: Stabilization mechanisms that prevent rapid back-and-forth switching.
- **RL (Reinforcement Learning)**: Learning by trial, action, reward, and feedback over time.
- **DQN / DDQN**: Neural-network-based RL algorithms for action selection; DDQN improves stability.
- **Inference tax**: Runtime cost/delay of running model predictions during live decisions.
- **Reward function**: Formula defining what the agent is encouraged to optimize.
- **Fairness coefficient**: Reward component that discourages starving other flows/users.
- **Routing loop**: Faulty condition where packets circulate instead of reaching destination.
- **Hop count / TTL**: Maximum number of forwarding steps to prevent infinite loops.
- **Neighbor whispering**: Low-overhead exchange of local state between nearby routers.
- **Layer 3 routing**: IP-layer routing decisions (choosing next hop between routers).
- **Docker / docker-compose**: Container tools for reproducible environments and runs.
- **Marp**: Markdown-based slide generation tool used for your presentation deck.

---

## Quick Speaking Tip

If a term sounds too technical while presenting, use this pattern:

**"In simple terms, [term] means [plain-language meaning], and in our project it matters because [impact]."**
