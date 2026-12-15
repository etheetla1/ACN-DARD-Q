#!/usr/bin/env python3
"""Measure what a DARD-Q controller can actually see and do on OVS (kernel datapath, Mininet diamond).

1. Counter staleness: send 1000 pkt/s on one flow; poll `ovs-ofctl dump-flows` and `dump-ports` every 10 ms;
   the gaps between counter changes are the refresh period. Run per OVS other_config:max-revalidator value.
2. Flow-mod latency: move the flow between path A (s1-s2) and path B (s1-s3-s2) with `ovs-ofctl mod-flows`;
   s3 marks packets (TOS 0x10), so the receiver knows the path. Latency = send time of the first packet on
   the new path - time the command was issued (both hosts share the VM kernel clock).
Usage (root, in the VM): python3 ovs_measure.py run --out m.json [--revalidator 500,100,50]
       python3 ovs_measure.py selftest
"""
import argparse, json, socket, statistics, struct, subprocess, sys, threading, time

def sh(c): return subprocess.check_output(c, shell=True, text=True, stderr=subprocess.STDOUT)

def gaps(samples):
    """samples: [(t, counter)] -> list of time gaps between successive counter changes (s)."""
    ch = [t for (t, c), (_, c0) in zip(samples[1:], samples) if c != c0]
    return [b - a for a, b in zip(ch, ch[1:])]

def summ(xs):
    xs = sorted(xs)
    if not xs: return None
    q = lambda p: xs[min(len(xs) - 1, int(p * len(xs)))]
    return dict(n=len(xs), median=statistics.median(xs), p10=q(0.1), p90=q(0.9), max=xs[-1])

def sender(dst, dur, out):
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM); seq, t0 = 0, time.time(); log = []
    while time.time() - t0 < dur:
        now = time.time(); s.sendto(struct.pack("!Id", seq, now) + b"x" * 200, (dst, 5001)); seq += 1
        nxt = t0 + seq * 0.001
        while time.time() < nxt: pass                     # busy-wait: 1 ms spacing without sleep jitter
    json.dump(dict(sent=seq), open(out, "w"))

def receiver(dur, out):
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    s.setsockopt(socket.IPPROTO_IP, socket.IP_RECVTOS, 1); s.bind(("0.0.0.0", 5001)); s.settimeout(1.0)
    rows, t0 = [], time.time()
    while time.time() - t0 < dur + 2:
        try: data, anc, _, _ = s.recvmsg(2048, 64)
        except socket.timeout: continue
        tos = next((c[2][0] for c in anc if c[0] == socket.IPPROTO_IP and c[1] == socket.IP_TOS), 0)
        seq, ts = struct.unpack("!Id", data[:12]); rows.append((seq, ts, time.time(), tos))
    json.dump(rows, open(out, "w"))

def run(args):
    from mininet.link import TCLink
    from mininet.log import setLogLevel
    from mininet.net import Mininet
    from mininet.node import OVSSwitch
    from mininet.topo import Topo
    from functools import partial
    setLogLevel("error")

    class Diamond(Topo):
        def build(self):
            h1, h2 = self.addHost("h1"), self.addHost("h2")
            s1, s2, s3 = (self.addSwitch(s) for s in ("s1", "s2", "s3"))
            k = dict(delay="1ms", max_queue_size=100)
            self.addLink(h1, s1, bw=100, **k); self.addLink(s1, s2, bw=10, **k)
            self.addLink(s1, s3, bw=10, **k); self.addLink(s3, s2, bw=10, **k); self.addLink(s2, h2, bw=100, **k)

    results = dict(revalidator={}, flowmod=None)
    net = Mininet(topo=Diamond(), controller=None, link=TCLink, waitConnected=False, autoSetMacs=True,
                  autoStaticArp=True, switch=partial(OVSSwitch, protocols="OpenFlow13,OpenFlow15"))
    net.start()
    try:
        h1, h2, s1, s2, s3 = (net.get(x) for x in ("h1", "h2", "s1", "s2", "s3"))
        P = lambda a, b: a.ports[a.connectionsTo(b)[0][0]]
        of = "ovs-ofctl -O OpenFlow15"
        h1p, A, B = P(s1, h1), P(s1, s2), P(s1, s3)
        sh(f"{of} add-flow s3 in_port={P(s3, s1)},ip,actions=mod_nw_tos:16,output:{P(s3, s2)}")
        for p in (P(s2, s1), P(s2, s3)): sh(f"{of} add-flow s2 in_port={p},actions=output:{P(s2, h2)}")
        sh(f"{of} add-flow s1 in_port={P(s1, s2)},actions=output:{h1p}")      # nothing returns; harmless
        sh(f"{of} add-flow s1 'in_port={h1p},udp,udp_dst=5001,actions=output:{A}'")
        me = f"python3 {sys.argv[0]}"

        # 1. counter staleness per max-revalidator setting
        for rv in [int(x) for x in args.revalidator.split(",")]:
            sh(f"ovs-vsctl set Open_vSwitch . other_config:max-revalidator={rv}"); time.sleep(1.5)
            dur = 8.0
            snd = h1.popen(f"{me} send --dst {h2.IP()} --dur {dur} --out /tmp/om_s.json")
            fl, pt, cost = [], [], []
            t_end = time.time() + dur - 0.5; time.sleep(0.5)
            while time.time() < t_end:
                a = time.time(); f = sh(f"{of} dump-flows s1 udp,udp_dst=5001"); b = time.time()
                p = sh(f"ovs-ofctl -O OpenFlow13 dump-ports s1 {h1p}"); c = time.time()
                cost += [b - a]
                fl.append((a, int(f.split("n_packets=")[1].split(",")[0])))
                pt.append((b, int(p.split("rx pkts=")[1].split(",")[0])))
                time.sleep(max(0, 0.01 - (time.time() - a)))
            snd.wait()
            results["revalidator"][rv] = dict(flow_counter_gap_s=summ(gaps(fl)), port_counter_gap_s=summ(gaps(pt)),
                                             dump_flows_cmd_s=summ(cost), polls=len(fl))
        sh("ovs-vsctl remove Open_vSwitch . other_config max-revalidator")

        # 2. flow-mod latency
        dur, moves = 25.0, []
        rcv = h2.popen(f"{me} recv --dur {dur} --out /tmp/om_r.json"); time.sleep(0.3)
        snd = h1.popen(f"{me} send --dst {h2.IP()} --dur {dur} --out /tmp/om_s.json")
        time.sleep(1.0); cur = A
        for i in range(40):
            nxt = B if cur == A else A
            a = time.time()
            sh(f"{of} mod-flows s1 'in_port={h1p},udp,udp_dst=5001,actions=output:{nxt}'")
            moves.append(dict(t_cmd=a, cmd_s=time.time() - a, to="B" if nxt == B else "A"))
            cur = nxt; time.sleep(0.5)
        snd.wait(); rcv.wait()
        rows = json.load(open("/tmp/om_r.json")); sent = json.load(open("/tmp/om_s.json"))["sent"]
        rows.sort(key=lambda r: r[0])
        lat, reorder = [], 0
        for m in moves:
            want = 16 if m["to"] == "B" else 0
            first = next((r for r in rows if r[1] >= m["t_cmd"] - 0.2 and r[3] == want and r[1] >= m["t_cmd"] - 0.0), None)
            if first: lat.append(first[1] - m["t_cmd"])
        arr = sorted(rows, key=lambda r: r[2])
        mx = -1
        for r in arr:
            if r[0] < mx: reorder += 1
            mx = max(mx, r[0])
        results["flowmod"] = dict(latency_s=summ(lat), cmd_wall_s=summ([m["cmd_s"] for m in moves]),
                                  moves=len(moves), sent=sent, received=len(rows), reordered=reorder)
    finally:
        net.stop()
    json.dump(results, open(args.out, "w"), indent=1); print(json.dumps(results, indent=1))

def selftest():
    assert gaps([(0, 0), (0.1, 0), (0.5, 5), (0.6, 5), (1.0, 9)]) == [0.5]
    assert summ([1, 2, 3])["median"] == 2 and summ([]) is None
    print("selftest ok")

if __name__ == "__main__":
    ap = argparse.ArgumentParser(); sp = ap.add_subparsers(dest="cmd", required=True)
    r = sp.add_parser("run"); r.add_argument("--out"); r.add_argument("--revalidator", default="500,100,50")
    s = sp.add_parser("send"); s.add_argument("--dst"); s.add_argument("--dur", type=float); s.add_argument("--out")
    v = sp.add_parser("recv"); v.add_argument("--dur", type=float); v.add_argument("--out")
    sp.add_parser("selftest")
    a = ap.parse_args()
    if a.cmd == "selftest": selftest()
    elif a.cmd == "run": run(a)
    elif a.cmd == "send": sender(a.dst, a.dur, a.out)
    else: receiver(a.dur, a.out)
