"""Open vSwitch helpers (ovs-ofctl / ovs-dpctl) for flow installation."""

from __future__ import annotations

import re
import subprocess
from typing import Dict, List, Tuple


def _sh(cmd: str) -> str:
    out = subprocess.check_output(cmd, shell=True, stderr=subprocess.STDOUT, text=True)
    return out


def port_map_from_show(switch: str) -> Dict[str, int]:
    """
    Parse `ovs-ofctl show <switch>` -> {'s1-eth1': 1, ...}
    """
    raw = _sh(f"ovs-ofctl show {switch}")
    mapping: Dict[str, int] = {}
    for line in raw.splitlines():
        m = re.match(r"\s*(\d+)\(([\w-]+)\):\s*$", line)
        if m:
            mapping[m.group(2)] = int(m.group(1))
    return mapping


def dump_port_stats(switch: str, port_no: int) -> Tuple[int, int]:
    """
    Return (rx_bytes, tx_bytes) for port_no from ovs-ofctl dump-ports.
    """
    raw = _sh(f"ovs-ofctl -O OpenFlow13 dump-ports {switch} {port_no}")  # switches speak only OpenFlow 1.3
    rx_m = re.search(r"rx pkts=\d+,\s*bytes=(\d+)", raw)
    tx_m = re.search(r"tx pkts=\d+,\s*bytes=(\d+)", raw)
    rx = int(rx_m.group(1)) if rx_m else 0
    tx = int(tx_m.group(1)) if tx_m else 0
    return rx, tx


def del_all_flows(switch: str) -> None:
    _sh(f"ovs-ofctl -O OpenFlow13 del-flows {switch}")


def add_flow(switch: str, match: str, actions: str, priority: int = 100) -> None:
    cmd = f'ovs-ofctl -O OpenFlow13 add-flow {switch} "priority={priority},{match},actions={actions}"'
    _sh(cmd)


def install_l2_learning_paths(
    switches: List[str],
    host_macs: Dict[str, str],
    host_ports: Dict[str, Dict[str, int]],
) -> None:
    """
    Install simple MAC-based forwarding on each OVS switch.
    host_ports[switch][hostname] = openflow port number toward that host/switch.
    """
    h1_mac = host_macs["h1"]
    h2_mac = host_macs["h2"]

    # s1: from h1 to h2 -> output toward s2 or s3 path chosen elsewhere
    # We set defaults in routing module; here only pass-through from h1
    p = host_ports["s1"]
    add_flow("s1", f"in_port={p['h1']},dl_dst={h2_mac}", f"output:{p['s2']}")
    add_flow("s1", f"in_port={p['s2']},dl_dst={h1_mac}", f"output:{p['h1']}")
    add_flow("s1", f"in_port={p['s3']},dl_dst={h1_mac}", f"output:{p['h1']}")

    p = host_ports["s2"]
    add_flow("s2", f"in_port={p['h2']},dl_dst={h1_mac}", f"output:{p['s1']}")
    add_flow("s2", f"in_port={p['s1']},dl_dst={h2_mac}", f"output:{p['h2']}")
    add_flow("s2", f"in_port={p['s3']},dl_dst={h2_mac}", f"output:{p['h2']}")

    p = host_ports["s3"]
    add_flow("s3", f"in_port={p['s1']},dl_dst={h2_mac}", f"output:{p['s2']}")
    add_flow("s3", f"in_port={p['s2']},dl_dst={h1_mac}", f"output:{p['s1']}")
