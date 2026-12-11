"""Exact shortest-path query solver, optimized for CPU time.

Reads the sole /input/<id>.in file: first line ``N M Q``, then M lines
``u v w`` (a directed edge u -> v of weight w), then Q lines ``s t``.
Writes Q lines to /output/<id>.out: the exact minimum distance from s
to t as a decimal integer, or -1 when t is unreachable from s.
Bounds: N <= 25,000, M <= 60,000, Q <= 50,000, 0 <= w <= 10**12.
Self-loops, parallel edges, zero-weight cycles and repeated queries
are all allowed; s == t answers 0.  Distances may pass 2**53, so
everything stays in exact Python integers (never floats).

Method:
- Queries are grouped by source, with repeated (s, t) pairs merged,
  so each different source is searched once and the search stops as
  soon as every target asked from that source is settled.
- Dijkstra (valid because w >= 0) in a packed integer key space.
  Node ids fit in 15 bits (N <= 25,000 < 32,768), so an edge is stored
  as the single int ``(w << 15) | v`` and a heap entry / distance as
  ``(d << 15) | v``.  Relaxing an edge is then one addition,
  ``(d << 15) + ((w << 15) | v) == ((d + w) << 15) | v``, and heap
  comparisons are plain int comparisons -- measurably faster than
  (distance, node) tuples with (node, weight) adjacency.
- When every weight is at most 64, Dial's bucket Dijkstra replaces
  the heap: buckets are a circular array of max_w + 1 lists indexed
  by distance, which wins big on the many-ties small-weight graphs.
- With many different sources the distance array is reused across
  searches, guarded by a per-search stamp array, instead of
  allocating a fresh list of N entries per source (the many-sources
  tests have hundreds of sources over small components).
- Parsing is bytes.split() + map(int, ...) with stride slices;
  adjacency is built in one zip pass.  Self-loops are kept: with
  w >= 0 they can never improve a distance, so skipping the check
  is both correct and faster.
- M == 0 is answered directly from the queries.

Standard library only, no network, stdin/stdout unused.
"""

import os
from heapq import heappop, heappush

# Distance key for "unreached": far above any real key
# (max distance ~10**16, so max real key ~10**16 << 15).
INF_KEY = 1 << 80
MASK = 32767  # low 15 bits hold the node id


def _fill(answers, targets, dist, stamp=None, mark=0):
    """Write one source's answers (as strings) into the answer list."""
    if stamp is None:
        for t, idxs in targets.items():
            key = dist[t]
            a = str(key >> 15) if key != INF_KEY else "-1"
            for i in idxs:
                answers[i] = a
    else:
        for t, idxs in targets.items():
            a = str(dist[t] >> 15) if stamp[t] == mark else "-1"
            for i in idxs:
                answers[i] = a


def _heap_fresh(adj, n, groups, answers):
    """Dijkstra per source with a fresh distance list (few sources)."""
    push = heappush
    pop = heappop
    for s, targets in groups.items():
        dist = [INF_KEY] * n
        dist[s] = s
        heap = [s]
        remaining = len(targets)
        tset = set(targets)
        while heap:
            key = pop(heap)
            u = key & MASK
            if key != dist[u]:
                continue  # stale heap entry
            if u in tset:
                remaining -= 1
                if not remaining:
                    break  # every target of this source is settled
            base = key & ~MASK
            for e in adj[u]:
                nk = base + e
                v = e & MASK
                if nk < dist[v]:
                    dist[v] = nk
                    push(heap, nk)
        _fill(answers, targets, dist)


def _heap_stamped(adj, n, groups, answers):
    """Dijkstra per source reusing one distance array (many sources).

    stamp[v] records which search last wrote dist[v]; entries from
    earlier searches are ignored instead of clearing the array.
    """
    push = heappush
    pop = heappop
    dist = [0] * n
    stamp = [0] * n
    mark = 0
    for s, targets in groups.items():
        mark += 1
        dist[s] = s
        stamp[s] = mark
        heap = [s]
        remaining = len(targets)
        tset = set(targets)
        while heap:
            key = pop(heap)
            u = key & MASK
            if key != dist[u]:
                continue
            if u in tset:
                remaining -= 1
                if not remaining:
                    break
            base = key & ~MASK
            for e in adj[u]:
                nk = base + e
                v = e & MASK
                if stamp[v] != mark or nk < dist[v]:
                    stamp[v] = mark
                    dist[v] = nk
                    push(heap, nk)
        _fill(answers, targets, dist, stamp, mark)


def _dial_stamped(adj, n, groups, answers, max_w):
    """Dial's bucket Dijkstra for small integer weights (max_w <= 64).

    Buckets form a circular array of max_w + 1 lists; the current
    distance only moves forward, and every pending entry lies within
    max_w of it, so bucket (distance mod (max_w + 1)) is unambiguous.
    Distances here are plain integers, not packed keys.
    """
    width = max_w + 1
    dist = [0] * n
    stamp = [0] * n
    mark = 0
    for s, targets in groups.items():
        mark += 1
        dist[s] = 0
        stamp[s] = mark
        buckets = [[] for _ in range(width)]
        buckets[0].append(s)
        pending = 1
        cur = 0
        remaining = len(targets)
        tset = set(targets)
        while pending and remaining:
            bucket = buckets[cur % width]
            if not bucket:
                cur += 1
                continue
            u = bucket.pop()
            pending -= 1
            if dist[u] != cur:
                continue  # stale: improved after being queued
            if u in tset:
                remaining -= 1
                if not remaining:
                    break
            for e in adj[u]:
                v = e & MASK
                nd = cur + (e >> 15)
                if stamp[v] != mark or nd < dist[v]:
                    stamp[v] = mark
                    dist[v] = nd
                    buckets[nd % width].append(v)
                    pending += 1
        for t, idxs in targets.items():
            a = str(dist[t]) if stamp[t] == mark else "-1"
            for i in idxs:
                answers[i] = a


def solve_bytes(data):
    nums = list(map(int, data.split()))
    n, m, q = nums[0], nums[1], nums[2]
    answers = [None] * q

    # Group queries by source; merge repeated (s, t) pairs.
    qbase = 3 + 3 * m
    sources = nums[qbase:qbase + 2 * q:2]
    dests = nums[qbase + 1:qbase + 2 * q:2]
    groups = {}
    for i in range(q):
        s = sources[i]
        t = dests[i]
        targets = groups.get(s)
        if targets is None:
            groups[s] = targets = {}
        idxs = targets.get(t)
        if idxs is None:
            targets[t] = [i]
        else:
            idxs.append(i)

    if m == 0:
        # No edges: only s == t is reachable, at distance 0.
        for s, targets in groups.items():
            for t, idxs in targets.items():
                a = "0" if t == s else "-1"
                for i in idxs:
                    answers[i] = a
        return "\n".join(answers) + "\n"

    # Adjacency with packed edges (w << 15) | v.
    adj = [[] for _ in range(n)]
    us = nums[3:qbase:3]
    vs = nums[4:qbase:3]
    ws = nums[5:qbase:3]
    for u, v, w in zip(us, vs, ws):
        adj[u].append((w << 15) | v)

    max_w = max(ws)
    if max_w <= 64:
        _dial_stamped(adj, n, groups, answers, max_w)
    elif len(groups) > 24:
        _heap_stamped(adj, n, groups, answers)
    else:
        _heap_fresh(adj, n, groups, answers)
    return "\n".join(answers) + "\n"


def main():
    name = os.listdir("/input")[0]
    with open("/input/" + name, "rb") as f:
        data = f.read()
    out_id = name[:-3] if name.endswith(".in") else name
    with open("/output/" + out_id + ".out", "w") as f:
        f.write(solve_bytes(data))


if __name__ == "__main__":
    main()
