"""
Run DARD-Q Mininet experiment (baseline static direct path vs reflex agent).

Requires: Linux, root/sudo, Mininet, Open vSwitch, iperf3.
"""

from __future__ import annotations

import argparse
import csv
import re
import subprocess
import sys
import threading
import time
from pathlib import Path


def _parse_ping_rtt(line: str) -> float | None:
    m = re.search(r"time=([0-9.]+)\s*ms", line)
    if m:
        return float(m.group(1))
    m = re.search(r"=([0-9.]+)/[0-9.]+/[0-9.]+/[0-9.]+\s*ms", line)
    if m:
        return float(m.group(1))
    return None


def main() -> int:
    parser = argparse.ArgumentParser(description="DARD-Q Mininet experiment")
    parser.add_argument("--mode", choices=("baseline", "agent"), required=True)
    parser.add_argument("--duration", type=int, default=45, help="Experiment duration (seconds)")
    parser.add_argument("--out", type=Path, default=None, help="Output CSV path")
    parser.add_argument("--bottleneck-mbps", type=float, default=10.0)
    parser.add_argument("--agent-threshold-mbps", type=float, default=7.0, help="TX on s1-s2 edge to flip path")
    args = parser.parse_args()

    try:
        from functools import partial

        from mininet.log import info, setLogLevel
        from mininet.net import Mininet
        from mininet.link import TCLink
        from mininet.node import OVSSwitch
    except ImportError:
        print("Mininet is not installed or this is not a supported environment.", file=sys.stderr)
        print("Use Linux (or the provided Docker image) and install Mininet + Open vSwitch.", file=sys.stderr)
        return 1

    from dardq.agent import AgentConfig, BottleneckReflexAgent
    from dardq.routing import install_mode
    from dardq.topo import DardDiamondTopo

    setLogLevel("warning")

    topo = DardDiamondTopo(bw_bottleneck_mbps=args.bottleneck_mbps)
    net = Mininet(
        topo=topo,
        controller=None,
        switch=partial(OVSSwitch, protocols="OpenFlow13"),
        link=TCLink,  # without TCLink the bw/delay link params are silently ignored (no bottleneck)
        waitConnected=False,  # no controller exists; waiting for one hangs forever
        autoSetMacs=True,
        autoStaticArp=True,  # flows match only dl_dst, so ARP broadcasts would be dropped
    )

    out_path = args.out or Path("experiments/results") / f"ping_{args.mode}.csv"
    out_path.parent.mkdir(parents=True, exist_ok=True)

    stop_agent = threading.Event()
    mode_state = {"mode": "direct"}

    def agent_loop():
        if args.mode == "baseline":
            while not stop_agent.is_set():
                time.sleep(0.4)
            return
        thr_bps = args.agent_threshold_mbps * 1e6
        cfg = AgentConfig(threshold_bps=thr_bps, cooldown_s=0.8)
        agent = BottleneckReflexAgent(net, cfg)
        while not stop_agent.is_set():
            m, bps = agent.step()
            mode_state["mode"] = m
            print(f"[agent] mode={m} hot_edge_bps={bps/1e6:.2f} Mb/s threshold={args.agent_threshold_mbps} Mb/s")
            time.sleep(0.4)

    net.start()
    install_mode(net, "direct")
    net.pingAll()
    mode_state["mode"] = "direct"

    h1, h2 = net.get("h1"), net.get("h2")
    h2_ip = h2.IP()

    ath = threading.Thread(target=agent_loop, daemon=True)
    ath.start()

    h2.popen("iperf3 -s", shell=True)
    time.sleep(0.8)
    offered = max(int(args.bottleneck_mbps * 2.2), int(args.bottleneck_mbps + 5))
    iperf = h1.popen(
        f"iperf3 -c {h2_ip} -u -b {offered}M -t {args.duration + 8} --length 1024",
        shell=True,
    )

    t0 = time.time()
    rows: list[tuple[float, float, str]] = []

    ping = h1.popen(
        f"ping -i 0.2 {h2_ip}",
        shell=True,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
    )
    assert ping.stdout is not None

    try:
        while time.time() - t0 < args.duration:
            line = ping.stdout.readline()
            if not line:
                break
            rtt = _parse_ping_rtt(line)
            if rtt is None:
                continue
            rows.append((time.time() - t0, rtt, mode_state["mode"]))
    finally:
        stop_agent.set()
        ping.terminate()
        try:
            iperf.terminate()
        except OSError:
            pass
        h2.cmd("killall iperf3 2>/dev/null || true")
        net.stop()

    with out_path.open("w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["t_s", "rtt_ms", "path_mode", "experiment_mode"])
        for t_s, rtt_ms, pm in rows:
            w.writerow([f"{t_s:.3f}", f"{rtt_ms:.3f}", pm, args.mode])

    info(f"Wrote {len(rows)} samples to {out_path}\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
