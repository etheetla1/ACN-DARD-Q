"""Heuristic reflex agent: shift to the alternate path when offered demand is high.

Stage A fix: the trigger is s1's RX on the h1 port (offered demand), which does not change
when the agent moves traffic. The old trigger (TX on s1->s2) went idle after each move,
so the agent flipped back and forth about once per second.
This is a threshold heuristic standing in for the learned agent, not a DDQN.
"""

from __future__ import annotations

import time
from dataclasses import dataclass
from typing import Tuple

from dardq.ovs_utils import dump_port_stats
from dardq.routing import Mode, install_mode


@dataclass
class AgentConfig:
    switch: str = "s1"
    peer: str = "h1"          # measure demand entering s1 from h1
    threshold_bps: float = 7e6
    cooldown_s: float = 1.0


class BottleneckReflexAgent:
    def __init__(self, net, cfg: AgentConfig | None = None):
        self.net = net
        self.cfg = cfg or AgentConfig()
        self._last_mode: Mode = "direct"
        self._last_switch_ts = 0.0
        self._port_no: int | None = None
        self._prev = None  # (rx_bytes, ts)

    def _resolve_port(self) -> int:
        if self._port_no is None:
            sw, peer = self.net.get(self.cfg.switch), self.net.get(self.cfg.peer)
            self._port_no = int(sw.ports[sw.connectionsTo(peer)[0][0]])
        return self._port_no

    def observed_bps(self) -> float:
        rx, _ = dump_port_stats(self.cfg.switch, self._resolve_port())
        now = time.time()
        if self._prev is None:
            self._prev = (rx, now)
            return 0.0
        rate = (rx - self._prev[0]) * 8.0 / max(now - self._prev[1], 1e-6)
        self._prev = (rx, now)
        return rate

    def decide(self, bps: float) -> Mode:
        if self._last_mode == "direct" and bps > self.cfg.threshold_bps:
            return "alternate"
        if self._last_mode == "alternate" and bps < 0.85 * self.cfg.threshold_bps:
            return "direct"
        return self._last_mode

    def step(self) -> Tuple[Mode, float]:
        bps = self.observed_bps()
        want = self.decide(bps)
        now = time.time()
        if want != self._last_mode and (now - self._last_switch_ts) >= self.cfg.cooldown_s:
            install_mode(self.net, want, reason="agent", rate_bps=bps)
            self._last_mode = want
            self._last_switch_ts = now
        return self._last_mode, bps
