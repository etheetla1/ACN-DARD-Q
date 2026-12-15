"""Diamond topology: h1 — s1 —(+s3)— s2 — h2 with optional bottleneck on s1-s2."""

from mininet.topo import Topo


class DardDiamondTopo(Topo):
    r"""
    h1 ---- s1 ---- s2 ---- h2
           |    s3
           +----+  (s1-s3-s2 alternate)
    Primary path: s1 - s2. Alternate: s1 - s3 - s2.
    """

    # Stage A fixes: delay needs a unit ("1" was read as 1 µs); queue size is explicit.
    def build(self, bw_bottleneck_mbps=10, bw_other_mbps=100, delay_ms="1ms", queue_pkts=1000, bw_alt_mbps=None):
        bw_alt = bw_alt_mbps if bw_alt_mbps is not None else bw_other_mbps
        h1 = self.addHost("h1")
        h2 = self.addHost("h2")
        s1 = self.addSwitch("s1")
        s2 = self.addSwitch("s2")
        s3 = self.addSwitch("s3")
        q = dict(delay=delay_ms, max_queue_size=queue_pkts)
        self.addLink(h1, s1, bw=bw_other_mbps, **q)
        self.addLink(s1, s2, bw=bw_bottleneck_mbps, **q)  # bottleneck (direct path)
        self.addLink(s1, s3, bw=bw_alt, **q)
        self.addLink(s3, s2, bw=bw_alt, **q)
        self.addLink(s2, h2, bw=bw_other_mbps, **q)
