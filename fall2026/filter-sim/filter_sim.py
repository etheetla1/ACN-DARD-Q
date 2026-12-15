#!/usr/bin/env python3
"""Simulation of the DARD-Q next-hop safety filter (filter logic only, NOT network performance).

Walks single packets hop by hop over random static graphs. At each hop an "agent" proposes a
next hop, a filter accepts it or substitutes the OSPF (shortest-path) next hop. No queues,
no timing, no traffic: this checks only what the filter guarantees about the path.

Filters:
  none     accept every proposal
  orig     the original DARD-Q filter: reject v if v in path history, or if
           w(u,v) + D(v,t) > D(u,t) + eps; on reject use OSPF next hop (not re-checked)
  budget   proposed fix: header carries a budget b, initialised to D(s,t) + eps;
           accept v iff w(u,v) + D(v,t) <= b; every hop does b -= w(u,v)
  budget+h budget plus the history check

Agents:
  random   uniform random neighbour
  adv      knows the filter; proposes the accepted neighbour farthest from t (ties random);
           if no neighbour is accepted, proposes a random neighbour (forcing the fallback)

Usage: python3 filter_sim.py [--seed 1] [--graphs 200] [--pairs 20] [--selftest]
Stdlib only.
"""
import argparse, heapq, random, sys

TTL = 255


def connected_er(n, avg_deg, rng, weighted):
    p = avg_deg / (n - 1)
    while True:
        adj = {u: {} for u in range(n)}
        for u in range(n):
            for v in range(u + 1, n):
                if rng.random() < p:
                    w = rng.randint(1, 10) if weighted else 1
                    adj[u][v] = adj[v][u] = w
        seen, stack = {0}, [0]
        while stack:
            for v in adj[stack.pop()]:
                if v not in seen:
                    seen.add(v); stack.append(v)
        if len(seen) == n:
            return adj


def dist_to(adj, t):
    d = {t: 0}; pq = [(0, t)]
    while pq:
        du, u = heapq.heappop(pq)
        if du > d[u]:
            continue
        for v, w in adj[u].items():
            if du + w < d.get(v, 1 << 60):
                d[v] = du + w; heapq.heappush(pq, (du + w, v))
    return d


def ospf_nh(adj, D, u):
    return min(v for v, w in adj[u].items() if w + D[v] == D[u])


def accepts(filt, adj, D, u, v, hist, budget, eps):
    w = adj[u][v]
    if filt == "none":
        return True
    if filt == "orig":
        return v not in hist and w + D[v] <= D[u] + eps
    ok = w + D[v] <= budget
    return ok and (filt == "budget" or v not in hist)


def walk(adj, D, s, t, filt, agent, eps, rng):
    u, hist, budget = s, [s], D[s] + eps
    cost = fallbacks = 0
    while u != t and len(hist) <= TTL:
        nbrs = sorted(adj[u])
        if agent == "random":
            v = rng.choice(nbrs)
        else:
            ok = [x for x in nbrs if accepts(filt, adj, D, u, x, hist, budget, eps)]
            if ok:
                far = max(D[x] for x in ok)
                v = rng.choice([x for x in ok if D[x] == far])
            else:
                v = rng.choice(nbrs)
        if not accepts(filt, adj, D, u, v, hist, budget, eps):
            v = ospf_nh(adj, D, u); fallbacks += 1
        cost += adj[u][v]; budget -= adj[u][v]
        u = v; hist.append(u)
    hops = len(hist) - 1
    return dict(delivered=(u == t), revisit=len(set(hist)) < len(hist), hops=hops, cost=cost,
                stretch=cost / D[s], viol=(u == t and cost > D[s] + eps), fb=fallbacks)


def run(seed, graphs, pairs, n, deg, weighted, eps_list):
    rows = []
    for filt in ("none", "orig", "budget", "budget+h"):
        for agent in ("random", "adv"):
            for eps in eps_list:
                rng = random.Random(seed)  # same graphs and pairs for every configuration
                R = []
                for _ in range(graphs):
                    adj = connected_er(n, deg, rng, weighted)
                    for _ in range(pairs):
                        s, t = rng.sample(range(n), 2)
                        R.append(walk(adj, dist_to(adj, t), s, t, filt, agent, eps, rng))
                dl = [r for r in R if r["delivered"]]
                hops_all = sum(r["hops"] for r in R) or 1
                rows.append(dict(
                    filt=filt, agent=agent, eps=eps, N=len(R),
                    deliv=len(dl) / len(R),
                    revisit=sum(r["revisit"] for r in R) / len(R),
                    viol=sum(r["viol"] for r in dl) / max(1, len(dl)),
                    mean_str=sum(r["stretch"] for r in dl) / max(1, len(dl)),
                    max_str=max((r["stretch"] for r in dl), default=float("nan")),
                    max_hops=max((r["hops"] for r in dl), default=0),
                    fb=sum(r["fb"] for r in R) / hops_all))
    return rows


def show(title, rows):
    print(f"\n## {title}")
    print("| filter | agent | eps | packets | delivered | revisit | >D+eps | mean stretch | max stretch | max hops | fallback/hop |")
    print("|---|---|---|---|---|---|---|---|---|---|---|")
    for r in rows:
        print(f"| {r['filt']} | {r['agent']} | {r['eps']} | {r['N']} | {r['deliv']:.3f} | {r['revisit']:.3f} | "
              f"{r['viol']:.3f} | {r['mean_str']:.3f} | {r['max_str']:.2f} | {r['max_hops']} | {r['fb']:.3f} |")


def selftest():
    # Hand-built counterexample to the original per-hop check (unit weights, eps = 1).
    # Ladder: s=0 .. t. Path 0-1-2-3-4=t is shortest (D(0)=4). Each i has a sideways twin i+10
    # at the same distance; twins are chained so an agent can walk sideways repeatedly.
    adj = {u: {} for u in list(range(5)) + list(range(10, 14))}
    def e(a, b): adj[a][b] = adj[b][a] = 1
    for i in range(4):
        e(i, i + 1)
    for i in range(4):
        e(i, 10 + i)          # twin at the same distance as i
    for i in range(3):
        e(10 + i, 11 + i)     # twin chain
    e(13, 4)
    D = dist_to(adj, 4)
    # Sideways hops (D(v) = D(u)) pass the original check when eps >= 1.
    seq = [0, 10, 11, 1, 2, 12, 13, 4]  # hops 0->10 sideways, 10->11 down, 11->1 sideways, ...
    cost = len(seq) - 1
    for a, b in zip(seq, seq[1:]):
        assert adj[a][b] + D[b] <= D[a] + 1, (a, b)   # every hop passes the original check
    assert cost == 7 and D[0] == 4 and cost > D[0] + 1  # but end-to-end cost 7 > D + eps = 5
    # Fallback can revisit a node under the original filter (eps = 2): 0 -> 10 (allowed),
    # at 10 the agent proposes 0 (in history, rejected), fallback OSPF(10) = 0 or 11.
    rng = random.Random(0)
    for _ in range(200):
        for filt in ("budget", "budget+h"):
            for eps in (0, 1, 2, 5):
                r = walk(adj, D, 0, 4, filt, "adv", eps, rng)
                assert r["delivered"] and r["cost"] <= D[0] + eps
                if eps == 0:
                    assert r["stretch"] == 1
                if eps < 2 and filt == "budget":
                    assert not r["revisit"]   # v3 Lemma 4 (v2 Lemma 3): eps < 2*w_min => simple path
    print("selftest ok")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, default=1)
    ap.add_argument("--graphs", type=int, default=200)
    ap.add_argument("--pairs", type=int, default=20)
    ap.add_argument("--selftest", action="store_true")
    a = ap.parse_args()
    selftest()
    if a.selftest:
        sys.exit()
    print(f"seed={a.seed} graphs={a.graphs} pairs/graph={a.pairs} TTL={TTL}")
    show("Unit weights, n=50, avg degree 4", run(a.seed, a.graphs, a.pairs, 50, 4, False, [0, 1, 2, 4]))
    show("Integer weights 1..10, n=50, avg degree 4", run(a.seed, a.graphs, a.pairs, 50, 4, True, [0, 5, 10, 20]))
