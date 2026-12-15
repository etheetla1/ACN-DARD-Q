"""
Run DARD-Q Mininet experiment: baseline (static direct), static_alt (static alternate, an
"operator moved it once" oracle), or agent (reflex heuristic).

Stage A fixes vs the original:
- link delay has a unit and the queue size is explicit (--queue-pkts);
- lost pings are recorded (ping -O -D, by icmp_seq) and reported as loss %;
- --seed randomizes the UDP flash-crowd onset in U[5, 15] s;
- every flow change is logged to <out>.updates.jsonl;
- a per-run summary is written to <out>.summary.json.
Requires: Linux, root, Mininet, Open vSwitch (kernel datapath), iperf3.
"""

from __future__ import annotations

import argparse
import csv
import json
import math
import random
import re
import subprocess
import sys
import threading
import time
from pathlib import Path

REPLY = re.compile(r"^\[(\d+\.\d+)\].*icmp_seq=(\d+).*time=([0-9.]+)\s*ms")
NOANS = re.compile(r"no answer yet for icmp_seq=(\d+)")


def pct(xs, q):
    xs = sorted(xs)
    if not xs:
        return float("nan")
    k = (len(xs) - 1) * q
    lo, hi = math.floor(k), math.ceil(k)
    if lo == hi or math.isinf(xs[hi]):
        return xs[hi] if math.isinf(xs[hi]) else xs[lo]  # losses count as +inf
    return xs[lo] + (xs[hi] - xs[lo]) * (k - lo)


def main() -> int:
    ap = argparse.ArgumentParser(description="DARD-Q Mininet experiment (Stage A)")
    ap.add_argument("--mode", choices=("baseline", "static_alt", "agent"), required=True)
    ap.add_argument("--duration", type=int, default=35)
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--bottleneck-mbps", type=float, default=10.0)
    ap.add_argument("--agent-threshold-mbps", type=float, default=7.0)
    ap.add_argument("--queue-pkts", type=int, default=1000)
    ap.add_argument("--seed", type=int, default=1)
    args = ap.parse_args()

    from functools import partial
    from mininet.log import setLogLevel
    from mininet.net import Mininet
    from mininet.link import TCLink
    from mininet.node import OVSSwitch

    from dardq import routing
    from dardq.agent import AgentConfig, BottleneckReflexAgent
    from dardq.topo import DardDiamondTopo

    setLogLevel("warning")
    rng = random.Random(args.seed)
    onset = rng.uniform(5, 15)  # flash-crowd start time (s after t0)

    args.out.parent.mkdir(parents=True, exist_ok=True)
    upd_path = args.out.with_suffix(".updates.jsonl")
    upd_path.unlink(missing_ok=True)
    routing.reset_state()
    routing.UPDATE_LOG = str(upd_path)

    topo = DardDiamondTopo(bw_bottleneck_mbps=args.bottleneck_mbps, queue_pkts=args.queue_pkts)
    net = Mininet(topo=topo, controller=None,
                  switch=partial(OVSSwitch, protocols="OpenFlow13,OpenFlow14"),
                  link=TCLink, waitConnected=False, autoSetMacs=True, autoStaticArp=True)
    net.start()
    routing.install_mode(net, "alternate" if args.mode == "static_alt" else "direct", reason="init")
    h1, h2 = net.get("h1"), net.get("h2")
    h2_ip = h2.IP()
    qdisc = net.get("s1").cmd("tc qdisc show dev s1-eth2")

    stop = threading.Event()
    mode_state = {"mode": "alternate" if args.mode == "static_alt" else "direct"}

    def agent_loop():
        agent = BottleneckReflexAgent(net, AgentConfig(threshold_bps=args.agent_threshold_mbps * 1e6))
        while not stop.is_set():
            m, _ = agent.step()
            mode_state["mode"] = m
            time.sleep(0.1)

    h2.popen("iperf3 -s", shell=True)
    time.sleep(0.8)
    offered = max(int(args.bottleneck_mbps * 2.2), int(args.bottleneck_mbps + 5))
    t0 = time.time()
    ping = h1.popen(f"ping -D -O -i 0.2 {h2_ip}", shell=True, stdout=subprocess.PIPE,
                    stderr=subprocess.STDOUT, text=True)
    if args.mode == "agent":
        threading.Thread(target=agent_loop, daemon=True).start()

    def flash():
        time.sleep(onset)
        if not stop.is_set():
            h1.popen(f"iperf3 -c {h2_ip} -u -b {offered}M -t {args.duration} --length 1024", shell=True)
    threading.Thread(target=flash, daemon=True).start()

    replies, noans = {}, set()
    try:
        while time.time() - t0 < args.duration:
            line = ping.stdout.readline()
            if not line:
                break
            m = REPLY.search(line)
            if m:
                replies[int(m.group(2))] = (float(m.group(1)) - t0, float(m.group(3)), mode_state["mode"])
                continue
            m = NOANS.search(line)
            if m:
                noans.add(int(m.group(1)))
    finally:
        stop.set()
        ping.terminate()
        h1.cmd("killall iperf3 2>/dev/null || true")
        h2.cmd("killall iperf3 2>/dev/null || true")
        net.stop()

    seqs = set(replies) | noans
    last = max(seqs) - 5 if seqs else 0  # ignore the last ~1 s: replies may still be in flight
    considered = range(1, last + 1)
    lost = [s for s in considered if s not in replies]
    rtts = [replies[s][1] for s in considered if s in replies]
    post = [replies[s][1] for s in considered if s in replies and replies[s][0] >= onset]
    post_all = [replies[s][1] if s in replies else math.inf
                for s in considered if s not in replies or replies[s][0] >= onset]

    with args.out.open("w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["icmp_seq", "t_s", "rtt_ms", "path_mode", "experiment_mode"])
        for s in considered:
            t, r, pm = replies.get(s, ("", "nan", ""))
            w.writerow([s, f"{t:.3f}" if t != "" else "", r, pm, args.mode])

    updates = [json.loads(l) for l in upd_path.read_text().splitlines()] if upd_path.exists() else []
    agent_moves = [u for u in updates if u["reason"] == "agent"]
    first_move = min((u["t"] - t0 for u in agent_moves), default=None)
    summary = {
        "mode": args.mode, "seed": args.seed, "queue_pkts": args.queue_pkts, "onset_s": round(onset, 2),
        "offered_mbps": offered, "pings": len(considered), "lost": len(lost),
        "loss_pct": round(100 * len(lost) / max(len(considered), 1), 2),
        "p50_ms": pct(rtts, 0.5), "p99_ms": pct(rtts, 0.99),
        "after_onset_p50_ms": pct(post, 0.5), "after_onset_p99_ms": pct(post, 0.99),
        "after_onset_p99_incl_loss_ms": pct(post_all, 0.99),
        "min_rtt_ms": min(rtts) if rtts else None,
        "agent_path_changes": len({round(u["t"], 1) for u in agent_moves}),
        "reaction_s": round(first_move - onset, 2) if first_move is not None else None,
        "qdisc_s1_eth2": qdisc.strip(),
    }
    args.out.with_suffix(".summary.json").write_text(json.dumps(summary, indent=1))
    print(json.dumps({k: v for k, v in summary.items() if k != "qdisc_s1_eth2"}))
    return 0


if __name__ == "__main__":
    sys.exit(main())
