"""Install OpenFlow rules for direct vs alternate diamond paths (symmetric)."""

from __future__ import annotations

from typing import Dict, Literal

from dardq.ovs_utils import add_flow, del_all_flows

Mode = Literal["direct", "alternate"]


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
                local_intf = conns[0][0]
                out[swname][peer.name] = int(sw.ports[local_intf])  # Mininet keeps OpenFlow port numbers in node.ports
    return out


def install_mode(net, mode: Mode) -> None:
    h1, h2 = net.get("h1"), net.get("h2")
    h1_mac, h2_mac = h1.MAC(), h2.MAC()
    p = _ports(net)

    for sw in ("s1", "s2", "s3"):
        del_all_flows(sw)

    if mode == "direct":
        # h1 -> h2
        add_flow("s1", f"in_port={p['s1']['h1']},dl_dst={h2_mac}", f"output:{p['s1']['s2']}")
        add_flow("s2", f"in_port={p['s2']['s1']},dl_dst={h2_mac}", f"output:{p['s2']['h2']}")
        # h2 -> h1
        add_flow("s2", f"in_port={p['s2']['h2']},dl_dst={h1_mac}", f"output:{p['s2']['s1']}")
        add_flow("s1", f"in_port={p['s1']['s2']},dl_dst={h1_mac}", f"output:{p['s1']['h1']}")
    else:
        # alternate via s3 both directions
        add_flow("s1", f"in_port={p['s1']['h1']},dl_dst={h2_mac}", f"output:{p['s1']['s3']}")
        add_flow("s3", f"in_port={p['s3']['s1']},dl_dst={h2_mac}", f"output:{p['s3']['s2']}")
        add_flow("s2", f"in_port={p['s2']['s3']},dl_dst={h2_mac}", f"output:{p['s2']['h2']}")

        add_flow("s2", f"in_port={p['s2']['h2']},dl_dst={h1_mac}", f"output:{p['s2']['s3']}")
        add_flow("s3", f"in_port={p['s3']['s2']},dl_dst={h1_mac}", f"output:{p['s3']['s1']}")
        add_flow("s1", f"in_port={p['s1']['s3']},dl_dst={h1_mac}", f"output:{p['s1']['h1']}")
