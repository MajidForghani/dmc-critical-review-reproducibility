"""Network model, binary minimal cuts, and integral max flow."""
from collections import deque
from dataclasses import dataclass
from itertools import product


@dataclass(frozen=True)
class Network:
    n: int
    arcs: tuple[tuple[int, int], ...]
    w: tuple[int, ...]
    s: int
    t: int
    directed: bool = True

    def __post_init__(self):
        if not (0 <= self.s < self.n and 0 <= self.t < self.n and self.s != self.t):
            raise ValueError("Invalid terminals")
        if len(self.arcs) != len(self.w) or any(type(c) is not int or c < 1 for c in self.w):
            raise ValueError("Each link must have a positive integer maximum capacity")
        if any(u == v or not (0 <= u < self.n and 0 <= v < self.n) for u, v in self.arcs):
            raise ValueError("Invalid link endpoints")


def reach(adj, start):
    reached = {start}
    queue = [start]
    for u in queue:
        for v in adj[u]:
            if v not in reached:
                reached.add(v)
                queue.append(v)
    return reached


def minimal_cuts(net):
    """Generate candidate s-side partitions and retain inclusion-minimal cutsets.

    After removing the crossing cut, restoration of each individual member
    must reconnect the terminals. Test that with two reachability searches.
    """
    internal = [i for i in range(net.n) if i not in (net.s, net.t)]
    cuts = set()
    for side in range(1 << len(internal)):
        inside = [False] * net.n
        inside[net.s] = True
        for bit, node in enumerate(internal):
            inside[node] = bool(side & (1 << bit))
        forward = [[] for _ in inside]
        reverse = [[] for _ in inside]
        crossing = []
        for e, (u, v) in enumerate(net.arcs):
            if inside[u] and not inside[v]:
                crossing.append((e, u, v))
            elif not net.directed and inside[v] and not inside[u]:
                crossing.append((e, v, u))
            else:
                forward[u].append(v)
                reverse[v].append(u)
                if not net.directed:
                    forward[v].append(u)
                    reverse[u].append(v)
        left, right = reach(forward, net.s), reach(reverse, net.t)
        if all(u in left and v in right for _, u, v in crossing):
            cuts.add(tuple(e for e, _, _ in crossing))
    return tuple(sorted(cuts))


def max_flow(net, vector, limit=None, return_residual=False):
    """Edmonds–Karp. For an undirected link, use a shared net-flow capacity."""
    residual = [[0] * net.n for _ in range(net.n)]
    neighbors = [set() for _ in range(net.n)]
    for (u, v), cap in zip(net.arcs, vector):
        neighbors[u].add(v)
        neighbors[v].add(u)
        residual[u][v] += cap
        if not net.directed:
            residual[v][u] += cap
    neighbors = [tuple(sorted(row)) for row in neighbors]
    flow = 0
    while limit is None or flow < limit:
        parent = [-1] * net.n
        parent[net.s] = net.s
        queue = deque([net.s])
        while queue and parent[net.t] < 0:
            u = queue.popleft()
            for v in neighbors[u]:
                if parent[v] < 0 and residual[u][v] > 0:
                    parent[v] = u
                    queue.append(v)
        if parent[net.t] < 0:
            break
        v, increment = net.t, None
        while v != net.s:
            u = parent[v]
            available = residual[u][v]
            increment = available if increment is None else min(increment, available)
            v = u
        if limit is not None:
            increment = min(increment, limit - flow)
        v = net.t
        while v != net.s:
            u = parent[v]
            residual[u][v] -= increment
            residual[v][u] += increment
            v = u
        flow += increment
    return (flow, residual, neighbors) if return_residual else flow


def exhaustive_boundary(net, demand):
    """Independent oracle: evaluate every capacity state by maximum flow."""
    states = product(*(range(w + 1) for w in net.w))
    failing = {x for x in states if max_flow(net, x, limit=demand) < demand}
    return {
        x for x in failing
        if all(x[:e] + (value + 1,) + x[e + 1:] not in failing
               for e, value in enumerate(x) if value < net.w[e])
    }
