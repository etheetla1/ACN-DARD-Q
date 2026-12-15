"""Install OpenFlow rules for direct vs alternate diamond paths (symmetric).

Stage A fix: rules are swapped atomically per switch (OpenFlow 1.4 bundle replace-flows)
instead of delete-all-then-add, which dropped packets during every path change.
Every change is appended to an update log (one JSON line per switch whose rules changed).
"""

from __future__ import annotations

import json
import os
import subprocess
import tempfile
import time
from typing import Dict, Literal

Mode = Literal["direct", "alternate"]
UPDATE_LOG = None  # path set by experiment.py
_current: Dict[str, str] = {}  # switch -> rules text currently installed


def _ports(net) -> Dict[str, Dict[str, int]]:
    """Map switch name -> {peerName: ofport}."""
    out: Dict[str, Dict[str, int]] = {}
    for swname in ("s1", "s2", "s3"):
        sw = net.get(swname)
        out[swname] = {}
        for peer in (net.get("h1"), net.get("h2"), net.get("s1"), net.get("s2"), net.get("s3")):
            if peer == sw:
                continue
            conns = sw.connectionsTo(peer)
            if conns:
                out[swname][peer.name] = int(sw.ports[conns[0][0]])
    return out


def _rules(net, mode: Mode) -> Dict[str, list]:
    h1, h2 = net.get("h1").MAC(), net.get("h2").MAC()
    p = _ports(net)
    r = {"s1": [], "s2": [], "s3": []}
    f = lambda sw, m, a: r[sw].append(f"priority=100,{m},actions={a}")
    if mode == "direct":
        f("s1", f"in_port={p['s1']['h1']},dl_dst={h2}", f"output:{p['s1']['s2']}")
        f("s2", f"in_port={p['s2']['s1']},dl_dst={h2}", f"output:{p['s2']['h2']}")
        f("s2", f"in_port={p['s2']['h2']},dl_dst={h1}", f"output:{p['s2']['s1']}")
        f("s1", f"in_port={p['s1']['s2']},dl_dst={h1}", f"output:{p['s1']['h1']}")
    else:
        f("s1", f"in_port={p['s1']['h1']},dl_dst={h2}", f"output:{p['s1']['s3']}")
        f("s3", f"in_port={p['s3']['s1']},dl_dst={h2}", f"output:{p['s3']['s2']}")
        f("s2", f"in_port={p['s2']['s3']},dl_dst={h2}", f"output:{p['s2']['h2']}")
        f("s2", f"in_port={p['s2']['h2']},dl_dst={h1}", f"output:{p['s2']['s3']}")
        f("s3", f"in_port={p['s3']['s2']},dl_dst={h1}", f"output:{p['s3']['s1']}")
        f("s1", f"in_port={p['s1']['s3']},dl_dst={h1}", f"output:{p['s1']['h1']}")
    return r


def install_mode(net, mode: Mode, reason: str = "", rate_bps: float | None = None) -> None:
    for sw, rules in _rules(net, mode).items():
        text = "\n".join(rules) + "\n"
        if _current.get(sw) == text:
            continue
        with tempfile.NamedTemporaryFile("w", suffix=".flows", delete=False) as fh:
            fh.write(text)
        try:
            subprocess.check_output(
                f"ovs-ofctl -O OpenFlow14 --bundle replace-flows {sw} {fh.name}",
                shell=True, stderr=subprocess.STDOUT, text=True)
        finally:
            os.unlink(fh.name)
        if UPDATE_LOG:
            with open(UPDATE_LOG, "a") as log:
                log.write(json.dumps({"t": time.time(), "switch": sw, "mode": mode, "n_rules": len(rules),
                                      "reason": reason, "rate_bps": rate_bps}) + "\n")
        _current[sw] = text


def reset_state() -> None:
    _current.clear()
