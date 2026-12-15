#!/usr/bin/env python3
"""Run the headroom simulator's policies on real Mininet + kernel OVS, with the simulator's exact traffic.

- Traffic: for each flow and each 1 ms slot, h1 sends exactly the packet count the simulator drew
  (Scenario(name, seed).flows[i]["arr"]), so sim and Mininet runs are paired packet-for-packet in count.
- Control: the SAME policy classes as headroom_sim.py, fed by real OVS counters:
  per-flow n_packets from `dump-flows s1` (stale per OVS max-revalidator) and per-port tx counters
  (pkts + drop) from `dump-ports`, sampled every 50 ms. Decisions installed with one bundled mod-flows.
- Links: s1-s2 = A, s1-s3 = B1, s3-s2 = B2, s1-s4 = C1, s4-s2 = C2 (capacities from the scenario).
- Failure (fail3): the s1-s3 link goes down/up at the scenario times; controllers learn it DETECT s later.
Usage (root, in the VM): python3 mn_validate.py run --scenario S --policy P --seed N --revalidator 500 --out F.json
"""
import argparse, json, statistics, math, os, re, socket, struct, subprocess, sys, tempfile, threading, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import headroom_sim as H

PAYLOAD = 1024
PORT0, DPORT = 20000, 5001
TICK, SNAP = 0.01, 0.05

def sh(c): return subprocess.check_output(c, shell=True, text=True, stderr=subprocess.STDOUT)

# ---------------------------------------------------------------- traffic (inside h1 / h2)
def send(scenario, seed, start, out):
    sc = H.Scenario(scenario, seed)
    socks = []
    for i in range(len(sc.flows)):
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM); s.bind(("0.0.0.0", PORT0 + i)); socks.append(s)
    dst = (os.environ["DST"], DPORT)
    pad = b"x" * (PAYLOAD - 16)
    seq = [0] * len(sc.flows); sent_warm = [0] * len(sc.flows); lag = 0.0
    while time.time() < start: pass
    for k in range(sc.nslots):
        due = start + k * H.DT
        while time.time() < due: pass
        lag = max(lag, time.time() - due)
        for i, f in enumerate(sc.flows):
            for _ in range(f["arr"][k]):
                now = time.time()
                socks[i].sendto(struct.pack("!IId", i, seq[i], now) + pad, dst); seq[i] += 1
                if k * H.DT >= H.WARM: sent_warm[i] += 1
    json.dump(dict(sent_warm=sent_warm, sent=seq, max_lag_s=lag), open(out, "w"))

def recv(n, start, dur, out):
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM); s.bind(("0.0.0.0", DPORT)); s.settimeout(0.5)
    s.setsockopt(socket.SOL_SOCKET, socket.SO_RCVBUF, 8 << 20)
    hist, got = {}, [0] * n
    while time.time() < start + dur + 2.0:
        try: d = s.recv(2048)
        except socket.timeout: continue
        t = time.time(); i, q, ts = struct.unpack("!IId", d[:16])
        if ts - start < H.WARM: continue
        got[i] += 1; b = int((t - ts) * 1e4); hist[b] = hist.get(b, 0) + 1
    json.dump(dict(hist=hist, got=got), open(out, "w"))

# ---------------------------------------------------------------- one run
def run(a):
    from functools import partial
    from mininet.link import TCLink
    from mininet.log import setLogLevel
    from mininet.net import Mininet
    from mininet.node import OVSSwitch
    from mininet.topo import Topo
    setLogLevel("error")
    sc = H.Scenario(a.scenario, a.seed)
    has_c = "C1" in sc.links
    if any(len(f["paths"]) > 3 or f["group"] != 0 for f in sc.flows): raise SystemExit("only 2/3-path scenarios")

    class Paths(Topo):
        def build(self):
            h1, h2 = self.addHost("h1"), self.addHost("h2")
            sw = {x: self.addSwitch(x) for x in (["s1", "s2", "s3"] + (["s4"] if has_c else []))}
            k = dict(delay="1ms", max_queue_size=H.QUEUE)
            self.addLink(h1, sw["s1"], bw=100, **k); self.addLink(sw["s2"], h2, bw=100, **k)
            self.addLink(sw["s1"], sw["s2"], bw=sc.links["A"], **k)
            self.addLink(sw["s1"], sw["s3"], bw=sc.links["B1"], **k); self.addLink(sw["s3"], sw["s2"], bw=sc.links["B2"], **k)
            if has_c:
                self.addLink(sw["s1"], sw["s4"], bw=sc.links["C1"], **k); self.addLink(sw["s4"], sw["s2"], bw=sc.links["C2"], **k)

    sh(f"ovs-vsctl set Open_vSwitch . other_config:max-revalidator={a.revalidator}")
    net = Mininet(topo=Paths(), controller=None, link=TCLink, waitConnected=False, autoSetMacs=True,
                  autoStaticArp=True, switch=partial(OVSSwitch, protocols="OpenFlow13,OpenFlow15"))
    net.start()
    trace = dict(snaps=[], decisions=[], applied=[])
    stop = threading.Event(); info = dict(moves=0, decisions=0, ctl_overrun=0, errors=[], snap_gaps=[])
    try:
        g = net.get
        P = lambda x, y: g(x).ports[g(x).connectionsTo(g(y))[0][0]]
        of = "ovs-ofctl -O OpenFlow15"
        mid = ["s3"] + (["s4"] if has_c else [])
        for m in mid: sh(f"{of} add-flow {m} in_port={P(m, 's1')},actions=output:{P(m, 's2')}")
        for x in ["s1"] + mid: sh(f"{of} add-flow s2 in_port={P('s2', x)},actions=output:{P('s2', 'h2')}")
        out = [P("s1", "s2"), P("s1", "s3")] + ([P("s1", "s4")] if has_c else [])
        ctr = dict(A=("s1", P("s1", "s2")), B1=("s1", P("s1", "s3")), B2=("s3", P("s3", "s2")))
        if has_c: ctr.update(C1=("s1", P("s1", "s4")), C2=("s4", P("s4", "s2")))
        h1p = P("s1", "h1")
        match = lambda i: f"in_port={h1p},udp,udp_src={PORT0 + i}"
        pol = H.POLICIES[a.policy](sc, a.seed)
        links = list(sc.links)
        alive0 = {l: True for l in links}
        assign = pol.start(alive0)
        for i in range(len(sc.flows)): sh(f"{of} add-flow s1 '{match(i)},actions=output:{out[assign[i]]}'")
        sh(f"{of} add-flow s1 priority=1,in_port={h1p},actions=drop")   # anything else from h1

        def apply(new):
            ch = [i for i in range(len(new)) if new[i] != assign[i]]
            if not ch: return
            with tempfile.NamedTemporaryFile("w", suffix=".flows", delete=False) as f:
                for i in ch: f.write(f"{match(i)},actions=output:{out[new[i]]}\n")
            sh(f"{of} --bundle mod-flows s1 - < {f.name}"); os.unlink(f.name)   # mod-flows reads a file only from stdin
            info["moves"] += len(ch); assign[:] = new
            if a.trace: trace["applied"].append((time.time() - start, list(new)))

        def counters():
            fl = sh(f"{of} dump-flows s1 udp")
            fc = [0] * len(sc.flows)
            for m in re.finditer(r"n_packets=(\d+).*?(?:udp_src|tp_src)=(\d+)", fl): fc[int(m[2]) - PORT0] = int(m[1])
            lc = {}
            for sw in sorted({s for s, _ in ctr.values()}):
                txt = sh(f"ovs-ofctl -O OpenFlow13 dump-ports {sw}")
                st = {int(m[1]): int(m[2]) + int(m[3]) for m in
                      re.finditer(r"port\s+(\d+):.*?tx pkts=(\d+), bytes=\d+, drop=(\d+)", txt, re.S)}
                for l, (s2, p) in ctr.items():
                    if s2 == sw: lc[l] = st.get(int(p), 0)
            return fc, lc

        start = time.time() + 3.0
        def known_alive(t):
            tk = max(0.0, t - H.DETECT); return {l: not sc.down(l, tk) for l in links}

        def controller():
            hist, last_dec, last_snap = [], -1, -1.0
            while not stop.is_set():
                t = time.time() - start
                if t < 0: time.sleep(0.005); continue
                if t >= H.DUR: break
                try:
                    if t - last_snap >= SNAP:
                        fc, lc = counters()
                        if hist: info["snap_gaps"].append(t - hist[-1][0])
                        hist.append((t, fc, lc)); last_snap = t
                        if a.trace: trace["snaps"].append((t, fc, lc))
                        hist[:] = [x for x in hist if t - x[0] <= 2.0]
                    known = known_alive(t)
                    k = min(sc.nslots - 1, int(t / H.DT))
                    obs = dict(t=t, hist=hist, alive=known, assign=list(assign),
                               future=lambda w, k=k: [sum(f["rate"][k:k + max(1, int(w / H.DT))]) /
                                                      max(1, len(f["rate"][k:k + max(1, int(w / H.DT))])) for f in sc.flows])
                    broken = [i for i in range(len(sc.flows)) if not all(known[l] for l in sc.flows[i]["paths"][assign[i]])]
                    if broken:
                        new = list(assign)
                        if getattr(pol, "smart_fo", False):
                            r, _ = pol.rates(obs, 0.5); new = H.best_assign(sc, r or [1.0] * len(sc.flows), assign, known)
                        for i in broken:
                            if not all(known[l] for l in sc.flows[i]["paths"][new[i]]):
                                o = H.usable(sc, i, known)
                                if o: new[i] = pol.failover(i, obs, o)
                        apply(new)
                    d = int(t / pol.every)
                    if t >= 0.5 and d != last_dec:
                        last_dec = d; info["decisions"] += 1
                        new = pol.decide(obs)
                        if a.trace: trace["decisions"].append((t, list(assign), list(new) if new else None))
                        if new:
                            new = [n if all(known[l] for l in sc.flows[i]["paths"][n]) else assign[i] for i, n in enumerate(new)]
                            apply(list(new))
                except Exception as e:
                    info["errors"].append(repr(e)[:200])
                spent = time.time() - start - t
                if spent > TICK: info["ctl_overrun"] += 1
                time.sleep(max(0.0, TICK - spent))

        def failures():
            for t0, t1, l in sc.failures:
                assert l == "B1", "harness maps only B1 failures"
                for when, st in ((t0, "down"), (t1, "up")):
                    while not stop.is_set() and time.time() < start + when: time.sleep(0.002)
                    if stop.is_set(): return
                    net.configLinkStatus("s1", "s3", st)

        tag = f"/tmp/mv_{os.getpid()}"
        r = g("h2").popen(f"python3 {os.path.abspath(__file__)} recv --n {len(sc.flows)} --start {start} --dur {H.DUR} --out {tag}.rx")
        s = g("h1").popen(f"python3 {os.path.abspath(__file__)} send --scenario {a.scenario} --seed {a.seed} --start {start} --out {tag}.tx",
                          env=dict(os.environ, DST=g("h2").IP()))
        th = [threading.Thread(target=controller, daemon=True), threading.Thread(target=failures, daemon=True)]
        for x in th: x.start()
        if s.wait(H.DUR + 60) or r.wait(H.DUR + 60):
            raise RuntimeError("traffic failed: " + s.stderr.read().decode()[-500:] + r.stderr.read().decode()[-500:])
    finally:
        stop.set(); time.sleep(0.2); net.stop()
        sh("ovs-vsctl remove Open_vSwitch . other_config max-revalidator")
    tx, rx = json.load(open(f"{tag}.tx")), json.load(open(f"{tag}.rx"))
    hist = {int(k): v for k, v in rx["hist"].items()}
    sent, got = sum(tx["sent_warm"]), sum(rx["got"])
    lost = max(0, sent - got)
    res = dict(scenario=a.scenario, policy=a.policy, seed=a.seed, revalidator=a.revalidator, sent=sent,
               loss_pct=100 * lost / sent, worst_flow_loss_pct=max(100 * max(0, s_ - g_) / s_ for s_, g_ in zip(tx["sent_warm"], rx["got"]) if s_),
               p50_ms=H.pct(hist, lost, 0.5), p99_ms=H.pct(hist, lost, 0.99), p99_delivered_ms=H.pct(hist, 0, 0.99),
               moves=info["moves"], decisions=info["decisions"], ctl_overrun=info["ctl_overrun"],
               snap_gap_ms=[round(1000 * statistics.quantiles(info["snap_gaps"], n=20)[i], 1) for i in (9, 18)] if len(info["snap_gaps"]) > 20 else None,
               ctl_errors=info["errors"][:5], sender_max_lag_s=tx["max_lag_s"])
    if a.trace: json.dump(dict(trace, hist=hist), open(a.trace, "w"))     # hist: one-way delay in 0.1 ms bins
    json.dump(res, open(a.out, "w")); print(json.dumps(res))

if __name__ == "__main__":
    ap = argparse.ArgumentParser(); sp = ap.add_subparsers(dest="cmd", required=True)
    r = sp.add_parser("run")
    for x in ("--scenario", "--policy", "--out"): r.add_argument(x)
    r.add_argument("--seed", type=int); r.add_argument("--revalidator", type=int, default=500)
    r.add_argument("--trace", help="also write every counter snapshot and decision to this file")
    s = sp.add_parser("send"); s.add_argument("--scenario"); s.add_argument("--seed", type=int)
    s.add_argument("--start", type=float); s.add_argument("--out")
    v = sp.add_parser("recv"); v.add_argument("--n", type=int); v.add_argument("--start", type=float)
    v.add_argument("--dur", type=float); v.add_argument("--out")
    a = ap.parse_args()
    if a.cmd == "run": run(a)
    elif a.cmd == "send": send(a.scenario, a.seed, a.start, a.out)
    else: recv(a.n, a.start, a.dur, a.out)
