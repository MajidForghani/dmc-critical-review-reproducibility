"""Prespecified synthetic, published, and SNDlib-derived instance families."""
import hashlib
import json
import random
from collections import deque
from dataclasses import asdict
from itertools import combinations
from pathlib import Path

from .model import Network, max_flow

ROOT_SEED = 20261125
SUITES = ("smoke", "pilot", "study")
BRIDGE = ((0, 1), (1, 3), (1, 2), (0, 2), (2, 3))
SIX_ARCS = ((0, 1), (0, 2), (0, 3), (1, 2), (1, 3), (2, 3))
FM_ARCS = ((0, 1), (0, 2), (1, 2), (1, 3), (1, 4), (2, 4),
           (3, 4), (3, 5), (4, 5))


def seeded(*parts):
    digest = hashlib.sha256(repr((ROOT_SEED, *parts)).encode()).hexdigest()
    return random.Random(int(digest, 16))


def record(name, family, net, demand, **details):
    return dict(case_id=name, family=family, demand=demand, network=asdict(net), **details)


def load_network(data):
    return Network(data["n"], tuple(map(tuple, data["arcs"])), tuple(data["w"]),
                   data["s"], data["t"], data.get("directed", True))


def add_demands(name, family, net, **details):
    capacity = max_flow(net, net.w)
    if not capacity:
        raise ValueError(f"No terminal flow in {name}")
    by_demand = {}
    for percent in (25, 50, 75):
        demand = (percent * capacity + 99) // 100
        by_demand.setdefault(demand, []).append(percent)
    return [record(f"{name}-d{d}", family, net, d, maximum_flow=capacity,
                   demand_percent_targets=percents, **details) for d, percents in by_demand.items()]


def published():
    bridge = Network(4, BRIDGE, (3, 2, 1, 1, 2), 0, 3, False)
    fm = Network(6, FM_ARCS, (8, 6, 2, 5, 5, 4, 1, 6, 8), 0, 5, False)
    xu = Network(4, SIX_ARCS, (5, 4, 3, 2, 5, 4), 0, 3)
    return [
        record("jly93-fig1-d3", "published", bridge, 3,
               reference="10.1109/24.257817, Example 1 Table 2", expected_count=8),
        record("fm16-fig2-d13", "published", fm, 13,
               reference="10.1016/j.apm.2015.10.004, Figure 2 Example 1", expected_count=19),
        *[record(f"xu26-fig1-d{k+1}", "published", xu, k+1,
                 reference="10.1016/j.ress.2025.111707, Figure 1 Table 6",
                 expected_count=count)
          for k, count in enumerate((13, 28, 49, 68, 78, 76, 63, 44, 26, 13, 5), start=1)],
    ]


def random_network(n, density, shape, profile, rep):
    """Pair the capacity profiles on the same topology (same seed without profile)."""
    rng = seeded("topology", n, density, shape, rep)
    order = list(range(n))
    rng.shuffle(order)
    backbone = set(zip(order, order[1:]))
    # Edges entering s or leaving t cannot increase the s-t flow.
    if shape == "dag":
        allowed = list(combinations(order, 2))
    else:
        allowed = [(u, v) for u in order[:-1] for v in order[1:] if u != v]
        backwards = [(order[j], order[i]) for i in range(1, n-2)
                     for j in range(i+1, n-1)]
        backbone.add(rng.choice(backwards))  # forces at least one cycle
    target = ((3 if density == "sparse" else 5) * n + 1) // 2
    extra = sorted(set(allowed) - backbone)
    arcs = tuple(sorted(backbone | set(rng.sample(extra, target - len(backbone)))))
    bounds = (1, 3) if profile == "low" else (4, 8)
    caps = seeded("capacity", n, density, shape, rep, profile)
    return Network(n, arcs, tuple(caps.randint(*bounds) for _ in arcs), order[0], order[-1])


def topology_pairs(n, edges):
    """Choose an adjacent pair with maximum min degree and a diameter pair."""
    adj = [[] for _ in range(n)]
    for u, v in edges:
        adj[u].append(v)
        adj[v].append(u)
    adjacent = min(edges, key=lambda pair: (-min(len(adj[i]) for i in pair), pair))
    far = None
    for s in range(n):
        dist = {s: 0}
        queue = deque([s])
        while queue:
            u = queue.popleft()
            for v in adj[u]:
                if v not in dist:
                    dist[v] = dist[u] + 1
                    queue.append(v)
        for t in range(s+1, n):
            key = (-dist[t], s, t)
            far = key if far is None or key < far else far
    return ("adjacent", adjacent), ("diameter", far[1:])


def sndlib():
    data = json.loads((Path(__file__).parent / "data/sndlib.json").read_text())
    cases = []
    for name, topology in data.items():
        labels = topology["nodes"]
        idx = {label: i for i, label in enumerate(labels)}
        edges = tuple(sorted(tuple(sorted((idx[u], idx[v]))) for u, v in topology["links"]))
        for profile, upper in (("low", 3), ("high", 8)):
            rng = seeded("sndlib", name, profile)
            bounds = (1 if profile == "low" else 4, upper)
            w = tuple(rng.randint(*bounds) for _ in edges)
            for pair_type, (s, t) in topology_pairs(len(labels), edges):
                net = Network(len(labels), edges, w, s, t, False)
                cases += add_demands(f"sndlib-{name}-{pair_type}-{profile}", "sndlib", net,
                                     topology=name, pair_rule=pair_type, source_label=labels[s],
                                     sink_label=labels[t], capacity_profile=profile)
    return cases


def controls():
    cases = []
    # One wide cut gives many bounded compositions with no cross-cut repetitions.
    net = Network(2, ((0, 1),) * 8, (3,) * 8, 0, 1)
    cases += add_demands("parallel8", "structured", net, structure="parallel")
    # Five serial stages, four parallel arcs per stage. The binary cut list
    # contains five disjoint cuts with tied original capacities.
    edges = tuple((u, u+1) for u in range(5) for _ in range(4))
    net = Network(6, edges, (4,) * len(edges), 0, 5)
    cases += add_demands("series-parallel", "structured", net, structure="tied disjoint cuts")
    # Directed lattice creates overlapping minimal cuts. Same maxima create ties.
    edges = tuple((u, v) for i in range(4) for j in range(4)
                  for u, v in [(4*i+j, 4*i+j+1), (4*i+j, 4*(i+1)+j)]
                  if (v-u == 1 and j < 3) or (v-u == 4 and i < 3))
    net = Network(16, edges, (4,) * len(edges), 0, 15)
    cases += add_demands("grid4x4", "structured", net, structure="overlapping cuts")
    return cases


def generate(suite):
    if suite not in SUITES:
        raise ValueError(f"Unknown suite {suite}")
    if suite == "smoke":
        return [published()[0], published()[1], published()[-2], sndlib()[0]]
    cases = published() + controls() + sndlib()
    for n in (8, 12, 16):
        for density in ("sparse", "dense"):
            for shape in ("dag", "cyclic"):
                for profile in ("low", "high"):
                    for rep in (range(2) if suite == "pilot" else range(2, 12)):
                        net = random_network(n, density, shape, profile, rep)
                        name = f"r-n{n}-{density}-{shape}-{profile}-r{rep:02}"
                        cases += add_demands(name, "random", net, node_count=n, density=density,
                                             shape=shape, capacity_profile=profile, replication=rep)
    return cases
