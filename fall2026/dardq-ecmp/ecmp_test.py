"""Neither path is enough alone: 15 Mb/s in 8 UDP flows over two 10 Mb/s paths (s1-s2, s1-s3-s2).

Modes: direct (all on s1-s2), old_agent (DARD-Q Stage A rule: all traffic moves together),
ecmp (OVS select group, 5-tuple hash), split_agent (measures per-flow rates, greedy rebalancing;
a hand-written rule, NOT a learned agent), oracle (best split from the true rates, re-solved at the shift).
Scenarios: equal (8 equal flows), shift (uneven flows; sizes are re-dealt halfway).
Same seed => same ports, rates and packet times in every mode. Root + Mininet + kernel OVS.
Usage: ecmp_test.py run --mode M --scenario S --seed N --out F.json | selftest
"""
import argparse, heapq, itertools, json, pickle, random, re, socket, statistics, subprocess, sys, threading, time

CAP, TOTAL, N, SIZE = 10.0, 15.0, 8, 1024          # Mb/s, Mb/s, flows, UDP payload bytes
WIRE = SIZE + 42                                   # + UDP/IP/Ethernet headers, as tc counts it
SKEW = [5.0, 3.5, 2.0, 1.5, 1.0, 0.8, 0.7, 0.5]    # sums to 15
SETTLE = 4.0                                       # s excluded after start and after the shift for "steady"


def workload(scenario, seed):
    rng = random.Random(f"{scenario}-{seed}")
    ports = rng.sample(range(20000, 60000), N)
    if scenario == "equal":
        a = b = [TOTAL / N] * N
    else:
        a, b = rng.sample(SKEW, N), rng.sample(SKEW, N)
    return ports, a, b


def maxload(rates, split):
    alt = sum(r for r, s in zip(rates, split) if s)
    return max(alt, sum(rates) - alt)


def best_split(rates):
    return min(itertools.product((0, 1), repeat=len(rates)), key=lambda s: (maxload(rates, s), s))


def greedy_split(rates, cur):
    """Largest flow first onto the emptier path; ties keep the flow where it is."""
    load, out = [0.0, 0.0], list(cur)
    for i in sorted(range(len(rates)), key=lambda i: -rates[i]):
        p = cur[i] if abs(load[0] - load[1]) < 1e-9 else int(load[1] < load[0])
        out[i] = p
        load[p] += rates[i]
    return out


# ---- traffic (runs inside h1 / h2; both share one kernel clock, so one-way delay is exact) ----
def send(dst, scenario, seed, dur, start, out):
    ports, a, b = workload(scenario, seed)
    rng = random.Random(f"gaps-{scenario}-{seed}")
    socks = []
    for p in ports:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM); s.bind(("", p)); s.connect((dst, 5001)); socks.append(s)
    gap = lambda i, t: rng.expovariate((a if t < dur / 2 else b)[i] * 1e6 / 8 / WIRE)
    q = [(gap(i, 0), i) for i in range(N)]; heapq.heapify(q)
    log, seq, lag, pad = [], [0] * N, 0.0, b"x" * SIZE
    while q[0][0] < dur:
        t, i = heapq.heappop(q)
        d = start + t - time.monotonic()
        if d > 0: time.sleep(d)
        now = time.monotonic(); lag = max(lag, now - start - t)
        socks[i].send((b"%d %d %.6f " % (i, seq[i], now - start) + pad)[:SIZE])
        log.append((i, seq[i], now - start)); seq[i] += 1
        heapq.heappush(q, (t + gap(i, t), i))
    pickle.dump((log, lag), open(out, "wb"))


def recv(start, dur, out):
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    s.setsockopt(socket.SOL_SOCKET, socket.SO_RCVBUF, 4 << 20); s.bind(("", 5001)); s.settimeout(0.5)
    got = {}
    while time.monotonic() < start + dur + 1.5:
        try: m = s.recv(2048)
        except socket.timeout: continue
        now = time.monotonic() - start
        i, n, t = m.split(b" ", 3)[:3]
        got[int(i), int(n)] = now - float(t)
    pickle.dump(got, open(out, "wb"))


# ---- network ----
def sh(c): return subprocess.check_output(c, shell=True, text=True, stderr=subprocess.STDOUT)


def run(args):
    from functools import partial
    from mininet.link import TCLink
    from mininet.log import setLogLevel
    from mininet.net import Mininet
    from mininet.node import OVSSwitch
    from mininet.topo import Topo
    setLogLevel("error")

    class Diamond(Topo):
        def build(self):
            h1, h2 = self.addHost("h1"), self.addHost("h2")
            s1, s2, s3 = (self.addSwitch(s) for s in ("s1", "s2", "s3"))
            k = dict(delay="1ms", max_queue_size=100)
            self.addLink(h1, s1, bw=100, **k); self.addLink(s1, s2, bw=CAP, **k)
            self.addLink(s1, s3, bw=CAP, **k); self.addLink(s3, s2, bw=CAP, **k); self.addLink(s2, h2, bw=100, **k)

    ports, ra, rb = workload(args.scenario, args.seed)
    net = Mininet(topo=Diamond(), controller=None, link=TCLink, waitConnected=False, autoSetMacs=True,
                  autoStaticArp=True, switch=partial(OVSSwitch, protocols="OpenFlow13,OpenFlow15"))
    net.start()
    stop = threading.Event()
    try:
        h1, h2, s1, s2, s3 = (net.get(x) for x in ("h1", "h2", "s1", "s2", "s3"))
        P = lambda a, b: a.ports[a.connectionsTo(b)[0][0]]
        h1p, out = P(s1, h1), [P(s1, s2), P(s1, s3)]
        of = "ovs-ofctl -O OpenFlow15"
        sh(f"{of} add-flow s3 in_port={P(s3, s1)},actions=output:{P(s3, s2)}")
        for p in (P(s2, s1), P(s2, s3)): sh(f"{of} add-flow s2 in_port={p},actions=output:{P(s2, h2)}")
        match = lambda i: f"in_port={h1p},udp,udp_src={ports[i]}"
        split, changes = [0] * N, []

        def apply(new, why):
            for i in range(N):                     # mod-flows keeps counters and changes each rule atomically
                if new[i] != split[i]: sh(f"{of} mod-flows s1 '{match(i)},actions=output:{out[new[i]]}'")
            changes.append(dict(t=round(time.monotonic() - start, 2), moved=sum(x != y for x, y in zip(new, split)), why=why))
            split[:] = new

        start = time.monotonic() + 3.0
        if args.mode == "ecmp":
            b = ",".join(f"bucket=weight:1,actions=output:{o}" for o in out)
            sh(f"{of} add-group s1 'group_id=1,type=select,selection_method=hash,"
               f"fields(ip_src,ip_dst,ip_proto,udp_src,udp_dst),{b}'")
            sh(f"{of} add-flow s1 'in_port={h1p},ip,actions=group:1'")
        else:
            if args.mode == "oracle": split[:] = best_split(ra)
            for i in range(N): sh(f"{of} add-flow s1 '{match(i)},actions=output:{out[split[i]]}'")

        def port_tx():
            r = sh("ovs-ofctl -O OpenFlow13 dump-ports s1")
            return {int(p): (int(rx), int(tx)) for p, rx, tx in
                    re.findall(r"port\s+\"?[\w-]*?(\d+)\"?: rx pkts=\d+, bytes=(\d+).*?tx pkts=\d+, bytes=(\d+)", r, re.S)}

        def flow_bytes():
            r = sh("ovs-ofctl -O OpenFlow13 dump-flows s1"); d = {}
            for l in r.splitlines():
                m = re.search(r"n_bytes=(\d+).*(?:udp_src|tp_src)=(\d+)", l)
                if m: d[int(m[2])] = int(m[1])
            return [d[p] for p in ports]

        def old_agent():                            # Stage A rule: demand > 7 Mb/s => everything to the other path
            prev, last, mode = None, 0.0, 0
            while not stop.wait(0.1):
                now, rx = time.monotonic(), port_tx()[h1p][0]
                if prev:
                    mbps = (rx - prev[1]) * 8e-6 / (now - prev[0])
                    want = 1 if mbps > 7 else 0 if mbps < 5.95 else mode
                    if want != mode and now - last >= 1.0: apply([want] * N, f"{mbps:.1f}"); mode, last = want, now
                prev = (now, rx)

        def split_agent():                          # OVS refreshes flow counters every ~0.5 s, so use a 1.5 s window
            hist, last = [], 0.0
            while not stop.wait(0.25):
                now = time.monotonic(); hist.append((now, flow_bytes()))
                while len(hist) > 2 and now - hist[1][0] >= 1.5: hist.pop(0)
                if now - hist[0][0] < 0.5 or now - last < 1.5: continue
                r = [(y - x) * 8e-6 / (now - hist[0][0]) for x, y in zip(hist[0][1], hist[-1][1])]
                new = greedy_split(r, split)
                if maxload(r, split) > 0.9 * CAP and maxload(r, new) < maxload(r, split) - 0.5:
                    apply(new, f"{maxload(r, split):.1f}->{maxload(r, new):.1f}"); last = time.monotonic()

        def oracle():
            if args.scenario == "shift" and not stop.wait(start + args.dur / 2 - time.monotonic()):
                apply(list(best_split(rb)), "oracle")

        f = f"/tmp/ecmp_{args.mode}"
        me = f"python3 {sys.argv[0]}"
        r = h2.popen(f"{me} recv --start {start} --dur {args.dur} --out {f}.rx")
        s = h1.popen(f"{me} send --dst {h2.IP()} --scenario {args.scenario} --seed {args.seed} --start {start} --dur {args.dur} --out {f}.tx")
        fn = dict(old_agent=old_agent, split_agent=split_agent, oracle=oracle).get(args.mode)
        c0 = port_tx()
        if fn: threading.Thread(target=fn, daemon=True).start()
        if s.wait(60) or r.wait(60): raise RuntimeError("traffic process failed: " + str(s.stderr.read() + r.stderr.read()))
        c1 = port_tx()
    finally:
        stop.set(); time.sleep(0.3); net.stop()

    log, lag = pickle.load(open(f"{f}.tx", "rb")); got = pickle.load(open(f"{f}.rx", "rb"))
    h = args.dur / 2
    steady = lambda t: (t >= SETTLE and (args.scenario == "equal" or t < h or t >= h + SETTLE))

    def stats(keep):
        pk = [(i, n) for i, n, t in log if keep(t)]
        d = sorted(got[k] * 1e3 for k in pk if k in got)
        per = [100 * (1 - sum(k in got for k in g) / len(g)) for g in ([k for k in pk if k[0] == i] for i in range(N)) if g]
        return dict(sent=len(pk), loss_pct=round(100 * (1 - len(d) / len(pk)), 3), worst_flow_loss_pct=round(max(per), 2),
                    p50_ms=round(statistics.median(d), 2), p99_ms=round(d[int(.99 * (len(d) - 1))], 2))
    tx = [(c1[o][1] - c0[o][1]) for o in out]
    res = dict(mode=args.mode, scenario=args.scenario, seed=args.seed, all=stats(lambda t: True), steady=stats(steady),
               path_share=[round(x / sum(tx), 3) for x in tx], offered_mbps=round(len(log) * WIRE * 8e-6 / args.dur, 2),
               sender_lag_ms=round(lag * 1e3, 2), changes=changes, ports=ports, rates=[ra, rb])
    json.dump(res, open(args.out, "w")); print(json.dumps({k: v for k, v in res.items() if k not in ("ports", "rates")}))


def selftest():
    assert abs(sum(SKEW) - TOTAL) < 1e-9 and maxload(SKEW, best_split(SKEW)) == 7.5
    assert maxload([1.875] * 8, greedy_split([1.875] * 8, [0] * 8)) == 7.5
    assert maxload(SKEW, greedy_split(SKEW, [0] * 8)) <= 8.0
    assert workload("shift", 3) == workload("shift", 3) != workload("shift", 4)
    print("selftest ok")


if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("cmd")
    for k, t in dict(mode=str, scenario=str, seed=int, out=str, dst=str, start=float).items(): ap.add_argument("--" + k, type=t)
    ap.add_argument("--dur", type=float, default=24.0); A = ap.parse_args()
    dict(run=lambda: run(A), send=lambda: send(A.dst, A.scenario, A.seed, A.dur, A.start, A.out),
         recv=lambda: recv(A.start, A.dur, A.out), selftest=selftest)[A.cmd]()
