"""Heuristic per-switch agent: shift to alternate path when bottleneck TX rate is high."""

from __future__ import annotations

import time
from dataclasses import dataclass
from typing import Callable, Tuple

from dardq.ovs_utils import dump_port_stats
from dardq.routing import Mode, install_mode


@dataclass
class AgentConfig:
    """Utilization threshold on s1->s2 port (bytes/sec) to trigger alternate path."""

    switch: str = "s1"
    peer: str = "s2"
    threshold_bps: float = 1.2e6  # ~1.2 MB/s — tune per topo bandwidth
    cooldown_s: float = 1.0
    min_samples: int = 2


class BottleneckReflexAgent:
    """
    Polls TX bytes on the hot edge (s1 toward s2). Above threshold -> alternate path;
    below (with hysteresis) -> direct. This is a stand-in for RL + safety wrapper.
    """

    def __init__(self, net, cfg: AgentConfig | None = None):
        self.net = net
        self.cfg = cfg or AgentConfig()
        self._last_mode: Mode = "direct"
        self._last_switch_ts = 0.0
        self._port_no: int | None = None
        self._prev_tx: int | None = None
        self._prev_ts: float | None = None

    def _resolve_port(self) -> int:
        if self._port_no is not None:
            return self._port_no
        sw = self.net.get(self.cfg.switch)
        peer = self.net.get(self.cfg.peer)
        conns = sw.connectionsTo(peer)
        if not conns:
            raise RuntimeError(f"No link {self.cfg.switch}->{self.cfg.peer}")
        self._port_no = int(sw.ports[conns[0][0]])
        return self._port_no

    def observed_bps(self) -> float:
        port = self._resolve_port()
        _, tx = dump_port_stats(self.cfg.switch, port)
        now = time.time()
        if self._prev_tx is None:
            self._prev_tx, self._prev_ts = tx, now
            return 0.0
        dt = max(now - self._prev_ts, 1e-6)
        rate = (tx - self._prev_tx) * 8.0 / dt  # bits per second
        self._prev_tx, self._prev_ts = tx, now
        return rate

    def decide(self, bps: float) -> Mode:
        hysteresis = 0.85 * self.cfg.threshold_bps
        if self._last_mode == "direct" and bps > self.cfg.threshold_bps:
            return "alternate"
        if self._last_mode == "alternate" and bps < hysteresis:
            return "direct"
        return self._last_mode

    def step(self) -> Tuple[Mode, float]:
        bps = self.observed_bps()
        want = self.decide(bps)
        now = time.time()
        if want != self._last_mode and (now - self._last_switch_ts) >= self.cfg.cooldown_s:
            install_mode(self.net, want)
            self._last_mode = want
            self._last_switch_ts = now
        return self._last_mode, bps


def run_agent_loop(net, stop: Callable[[], bool], interval_s: float = 0.5, cfg: AgentConfig | None = None):
    agent = BottleneckReflexAgent(net, cfg)
    while not stop():
        mode, bps = agent.step()
        print(f"[agent] mode={mode} hot_edge_bps={bps/1e6:.2f} Mb/s")
        time.sleep(interval_s)
