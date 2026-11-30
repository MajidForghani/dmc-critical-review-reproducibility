"""Independent exhaustive checks and reproduction of published cases."""
from itertools import combinations, product
from math import prod

from .algorithms import ALGORITHMS, solve
from .corpus import BRIDGE, SIX_ARCS, load_network, published, seeded
from .model import Network, exhaustive_boundary, max_flow, minimal_cuts, reach


def cuts_by_removal(net):
    """Independent binary cut oracle, used only on very small networks."""
    found = []
    for size in range(len(net.arcs) + 1):
        for edges in combinations(range(len(net.arcs)), size):
            removed = frozenset(edges)
            if any(cut <= removed for cut in found):
                continue
            adj = [[] for _ in range(net.n)]
            for e, (u, v) in enumerate(net.arcs):
                if e not in removed:
                    adj[u].append(v)
                    if not net.directed:
                        adj[v].append(u)
            if net.t not in reach(adj, net.s):
                found.append(removed)
    return {tuple(sorted(cut)) for cut in found}


def partition_flow(net, x):
    """Independent capacity check across every s-side partition."""
    inner = [v for v in range(net.n) if v not in (net.s, net.t)]
    values = []
    for states in product((False, True), repeat=len(inner)):
        side = {net.s} | {v for v, active in zip(inner, states) if active}
        values.append(sum(c for (u, v), c in zip(net.arcs, x) if
                          ((u in side) != (v in side) if not net.directed
                           else u in side and v not in side)))
    return min(values)


def compare(net, demand, expected, label):
    cuts = minimal_cuts(net)
    for method in ALGORITHMS:
        actual, _ = solve(net, demand, method, cuts)
        if actual != expected:
            missing, extra = sorted(expected - actual)[:4], sorted(actual - expected)[:4]
            raise AssertionError(f"{label}, demand={demand}, {method}, missing={missing}, extra={extra}")


def validate():
    bridge_vectors = {
        (2, 2, 1, 0, 2), (1, 2, 1, 1, 2), (3, 2, 1, 1, 0), (3, 1, 1, 1, 1),
        (3, 0, 1, 1, 2), (3, 2, 0, 0, 2), (3, 1, 1, 0, 2), (3, 1, 0, 1, 2),
    }
    published_checks = 0
    for case in published():
        net, demand = load_network(case["network"]), case["demand"]
        if prod(w + 1 for w in net.w) <= 20_000:
            expected = exhaustive_boundary(net, demand)
        else:
            # Large published figure: independent per-vector max-flow
            # certificates and the published count pin down the full set.
            expected, _ = solve(net, demand, "jly")
            for x in expected:
                assert max_flow(net, x) == demand - 1
                assert all(max_flow(net, x[:e] + (c + 1,) + x[e+1:]) >= demand
                           for e, c in enumerate(x) if c < net.w[e])
        assert len(expected) == case["expected_count"], case["case_id"]
        if case["case_id"] == "jly93-fig1-d3":
            assert expected == bridge_vectors
        compare(net, demand, expected, case["case_id"])
        published_checks += 1

    nx_example = Network(4, SIX_ARCS, (4, 3, 4, 1, 4, 4), 0, 3)
    nx_vectors = exhaustive_boundary(nx_example, 10)
    assert len(nx_vectors) == 18  # Niu and Xu (2020), Tables I–II, k=9
    compare(nx_example, 10, nx_vectors, "nx2020-fig1")
    published_checks += 1

    special = [
        Network(3, ((0, 1), (1, 2)), (2, 3), 0, 2),
        Network(2, ((0, 1),) * 4, (2, 3, 1, 2), 0, 1),
        Network(4, BRIDGE, (2,) * 5, 0, 3, False),
        Network(4, SIX_ARCS, (1,) * 6, 0, 3),
        Network(4, SIX_ARCS, (2, 2, 2, 1, 2, 2), 0, 3),
        Network(4, ((0, 1), (2, 3)), (2, 2), 0, 3),
        # Genuine vector from C4 which the older saturation-only test
        # incorrectly removes by attributing it to C3 (Niu et al. 2017).
        Network(4, SIX_ARCS, (4, 3, 2, 1, 4, 3), 0, 3),
    ]
    assert (4, 3, 2, 1, 2, 3) in exhaustive_boundary(special[-1], 8)
    random_graphs = []
    for rep in range(160):
        rng = seeded("oracle", rep)
        n = rng.randrange(3, 6)
        directed = rep % 2 == 0
        arcs = tuple(sorted(set((i, i+1) for i in range(n-1)) | set(rng.sample(
            [(i, j) for i in range(n) for j in range(n) if i != j and (directed or i < j)],
            rng.randrange(0, 4)))))
        cap = tuple(rng.randint(1, 3) for _ in arcs)
        random_graphs.append(Network(n, arcs, cap, 0, n-1, directed))
    oracle_cases = 0
    for index, net in enumerate(special + random_graphs):
        assert set(minimal_cuts(net)) == cuts_by_removal(net), index
        rng = seeded("flow-oracle", index)
        for _ in range(8):
            x = tuple(rng.randint(0, cap) for cap in net.w)
            assert max_flow(net, x) == partition_flow(net, x), (index, x)
        maximum = max_flow(net, net.w)
        for demand in range(1, maximum + 2):
            compare(net, demand, exhaustive_boundary(net, demand), f"small-graph-{index}")
            oracle_cases += 1
    print(f"Validated all six methods on {published_checks} published cases and "
          f"{oracle_cases} exhaustive small-network demand cases.")
    return published_checks, oracle_cases
