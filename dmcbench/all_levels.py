"""Exact all-level recurrences and repeated fixed-demand baselines."""

from itertools import groupby

from .algorithms import Search, solve

METHODS = ("zhou2026", "niu2026", "fm2016", "xu2026")


def change(x, e, delta):
    return x[:e] + (x[e] + delta,) + x[e + 1:]


def unique_sorted(vectors):
    return (x for x, _ in groupby(sorted(vectors)))


def verify(x, support, competitors, k):
    # Owner cut already has value k. A competitor violates maximality
    # if cheaper, or if tight and missing any unsaturated coordinate.
    for cut in competitors:
        value = sum(x[e] for e in cut)
        if value < k or (value == k and not support <= cut):
            return False
    return True


def zero_vector(w, cut):
    return tuple(0 if e in cut else value for e, value in enumerate(w))


def addition(net, capacity, search):
    """Zhou et al., Sec. IV: grow vectors within capacity groups."""
    w = net.w
    ordered = sorted(search.cuts, key=search.orig.__getitem__)
    previous = {cut: {zero_vector(w, search.members[cut])} for cut in ordered}
    yield 0, set().union(*previous.values())
    earlier_differences = {}
    competitors = {}
    for i, cut in enumerate(ordered):
        members = search.members[cut]
        earlier_differences[cut] = [
            members - search.members[other] for other in ordered[:i]
            if search.orig[other] == search.orig[cut]
        ]
        competitors[cut] = [
            search.members[other] for other in ordered[:i]
            if search.orig[other] < search.orig[cut] and members & search.members[other]
        ]

    min_capacity = min(w)
    for k in range(1, capacity):
        current = {}
        for cut, parents in previous.items():
            generated = []
            differences = [
                difference for difference in earlier_differences[cut]
                if sum(w[e] for e in difference) <= k
            ]
            for x in parents:
                for e in cut:
                    if x[e] < w[e]:
                        y = change(x, e, 1)
                        if all(any(y[j] < w[j] for j in diff) for diff in differences):
                            generated.append(y)
            accepted = {
                x for x in unique_sorted(generated)
                if k < min_capacity or verify(
                    x, {e for e in cut if x[e] < w[e]}, competitors[cut], k
                )
            }
            if accepted:
                current[cut] = accepted
        previous = current
        yield k, set().union(*current.values())


def subtraction(net, capacity, search):
    """Niu et al., Sec. IV: descend via cuts containing the unsaturated support."""
    w = net.w
    cuts = tuple(search.members[cut] for cut in search.cuts)
    original = {search.members[cut]: search.orig[cut] for cut in search.cuts}
    previous = {w}
    for k in range(capacity - 1, 0, -1):
        accepted = []
        for parent in previous:
            tight_arcs = set().union(*(cut for cut in cuts if sum(parent[e] for e in cut) == k + 1))
            frontier = {parent}
            while frontier:
                next_frontier = set()
                for y in frontier:
                    support = {e for e, value in enumerate(y) if value < w[e]}
                    owners = [cut for cut in cuts if support <= cut]
                    arcs = range(len(w)) if y == w else sorted(set().union(*owners))
                    for e in arcs:
                        if y[e] == 0:
                            continue
                        x = change(y, e, -1)
                        if y == parent and e in tight_arcs:
                            accepted.append(x)
                            continue
                        values = {cut: sum(x[j] for j in cut) for cut in cuts}
                        flow = min(values.values())
                        if flow > k:
                            next_frontier.add(x)
                        else:
                            support_x = support | {e}
                            owner = next((cut for cut in owners if e in cut and values[cut] == k), None)
                            if owner is not None and verify(
                                x, support_x, (cut for cut in cuts if original[cut] < original[owner]), k
                            ):
                                accepted.append(x)
                frontier = next_frontier
        previous = set(unique_sorted(accepted))
        yield k, previous
    # The printed loop ends at flow one. Zero the arcs of each binary
    # minimal cut for the missing zero-flow boundary.
    yield 0, {zero_vector(w, cut) for cut in cuts}


def all_levels(net, cuts, method):
    if method not in METHODS:
        raise ValueError(f"Unknown method: {method}")
    search = Search(net, 0, cuts)
    capacity = min(search.orig.values(), default=0)
    if method == "zhou2026" and capacity:
        yield from addition(net, capacity, search)
    elif method == "niu2026" and capacity:
        yield from subtraction(net, capacity, search)
    elif method in ("fm2016", "xu2026"):
        for demand in range(1, capacity + 1):
            vectors, _ = solve(net, demand, method, cuts)
            yield demand - 1, vectors
