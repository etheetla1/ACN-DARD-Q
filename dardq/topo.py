"""Diamond topology: h1 — s1 —(+s3)— s2 — h2 with optional bottleneck on s1-s2."""

from mininet.topo import Topo


class DardDiamondTopo(Topo):
    r"""
    h1 ---- s1 ---- s2 ---- h2
           |    s3
           +----+  (s1-s3-s2 alternate)
    Primary path: s1 - s2. Alternate: s1 - s3 - s2.
    """

    def build(self, bw_bottleneck_mbps=10, bw_other_mbps=100, delay_ms="1"):
        h1 = self.addHost("h1")
        h2 = self.addHost("h2")
        s1 = self.addSwitch("s1")
        s2 = self.addSwitch("s2")
        s3 = self.addSwitch("s3")

        self.addLink(h1, s1, bw=bw_other_mbps, delay=delay_ms)
        # Bottleneck on the direct edge (tunable)
        self.addLink(s1, s2, bw=bw_bottleneck_mbps, delay=delay_ms)
        self.addLink(s1, s3, bw=bw_other_mbps, delay=delay_ms)
        self.addLink(s3, s2, bw=bw_other_mbps, delay=delay_ms)
        self.addLink(s2, h2, bw=bw_other_mbps, delay=delay_ms)
