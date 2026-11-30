"""Fixed-demand enumerators. See METHODS.md for equations and translations."""
from dataclasses import asdict, dataclass
from itertools import combinations, groupby
from time import perf_counter

from .model import max_flow, minimal_cuts, reach


@dataclass
class Work:
    candidates: int = 0
    verified: int = 0
    duplicate_removals: int = 0
    cut_evaluations: int = 0
    maxflow_calls: int = 0
    residual_searches: int = 0
    duplicate_cut_checks: int = 0
    supports: int = 0
    structural_accepts: int = 0


class Search:
    def __init__(self, net, k, cuts):
        self.net, self.k, self.cuts = net, k, cuts
        self.w = net.w
        self.work = Work()
        self.support_index_seconds = 0.0
        self.orig = {cut: sum(self.w[e] for e in cut) for cut in cuts}
        self.members = {cut: frozenset(cut) for cut in cuts}

    def cut_value(self, x, cut):
        self.work.cut_evaluations += 1
        return sum(x[e] for e in cut)

    def flow(self, x, **options):
        self.work.maxflow_calls += 1
        return max_flow(self.net, x, **options)

    def allocations(self, cut, total, lower=None, upper=None, obligations=()):
        """Bounded sum enumeration, with optional live lower bounds and
        Xu's requirements that at least one member of each set be unsaturated.
        """
        upper = self.w if upper is None else upper
        lower = (0,) * len(self.w) if lower is None else lower
        if any(lower[e] > upper[e] for e in cut):
            return
        suffix_max = [0] * (len(cut) + 1)
        suffix = [frozenset()] * (len(cut) + 1)
        for i in range(len(cut) - 1, -1, -1):
            suffix_max[i] = suffix_max[i + 1] + upper[cut[i]]
            suffix[i] = suffix[i + 1] | {cut[i]}
        x = list(self.w)

        def descend(i, remaining, pending):
            if i == len(cut):
                if remaining == 0 and not pending and all(x[e] >= lower[e] for e in cut):
                    yield tuple(x)
                return
            e = cut[i]
            least = max(lower[e], remaining - suffix_max[i + 1])
            greatest = min(upper[e], remaining - sum(lower[j] for j in cut[i + 1:]))
            for value in range(least, greatest + 1):
                if value < lower[e]:
                    continue
                x[e] = value
                rest = tuple(group for group in pending if value == self.w[e] or e not in group)
                if all(group & suffix[i + 1] for group in rest):
                    yield from descend(i + 1, remaining - value, rest)

        yield from descend(0, total, obligations)

    def fm_pivot(self, cut, lower):
        """FM 2016 Algorithm 1: advance the rightmost feasible pivot,
        then fill the suffix from right to left in lexicographic order."""
        w = self.w
        values = [lower[e] for e in cut]

        def refill(start, total):
            baseline = sum(lower[e] for e in cut[start:])
            if total < baseline:
                return False
            remaining = total - baseline
            for i in range(len(cut) - 1, start - 1, -1):
                e = cut[i]
                values[i] = lower[e] + min(w[e] - lower[e], remaining)
                remaining -= values[i] - lower[e]
            return remaining == 0

        if not refill(0, self.k):
            return
        while True:
            x = list(w)
            for e, value in zip(cut, values):
                x[e] = value
            yield tuple(x)
            for pivot in range(len(cut) - 2, -1, -1):
                e = cut[pivot]
                value = max(values[pivot] + 1, lower[e])
                if value > w[e] or any(values[i] < lower[j] for i, j in enumerate(cut[:pivot])):
                    continue
                remaining = self.k - sum(values[:pivot]) - value
                if refill(pivot + 1, remaining):
                    values[pivot] = value
                    break
            else:
                return

    def singleton_bounds(self):
        lower, vectors = [], set()
        for e, w in enumerate(self.w):
            zero = self.w[:e] + (0,) + self.w[e + 1:]
            bound = self.k - self.flow(zero)
            lower.append(max(0, bound + 1))
            if 0 <= bound < w:
                x = self.w[:e] + (bound,) + self.w[e + 1:]
                vectors.add(x)
                self.work.candidates += 1
                self.work.structural_accepts += 1
        return lower, vectors

    def support(self, x, cut):
        return frozenset(e for e in cut if x[e] < self.w[e])

    def residual_verify(self, x, support):
        self.work.verified += 1
        value, residual, neighbors = self.flow(x, return_residual=True)
        if value != self.k:
            return False
        for e in support:
            u, v = self.net.arcs[e]
            self.work.residual_searches += 1
            adj = [[b for b in row if residual[a][b] > 0] for a, row in enumerate(neighbors)]
            adj[u].append(v)
            if not self.net.directed:
                adj[v].append(u)
            if self.net.t not in reach(adj, self.net.s):
                return False
        return True

    def jly(self):
        out = set()
        for cut in self.cuts:
            for x in self.allocations(cut, self.k):
                self.work.candidates += 1
                self.work.verified += 1
                support = self.support(x, cut)
                for other in self.cuts:
                    if other == cut:
                        continue
                    value = self.cut_value(x, other)
                    if value < self.k or (value == self.k and not support <= self.members[other]):
                        break
                else:
                    self.work.duplicate_removals += x in out
                    out.add(x)
        return out

    def fm2016(self):
        out = set()
        lower = [0] * len(self.w)
        width = len(str(max(self.w)))
        seen_codes = set()
        for cut in sorted(self.cuts, key=lambda c: (self.orig[c], len(c), c)):
            for x in self.fm_pivot(cut, lower):
                self.work.candidates += 1
                code = "".join(f"{v:0{width}d}" for v in x)
                if code in seen_codes:
                    self.work.duplicate_removals += 1
                    continue
                support = self.support(x, cut)
                if self.orig[cut] == self.capacity:
                    self.work.structural_accepts += 1
                    valid = True
                elif len(support) == 1:
                    self.work.verified += 1
                    valid = self.flow(x) == self.k
                else:
                    valid = self.residual_verify(x, support)
                if len(support) == 1:
                    e = next(iter(support))
                    lower[e] = max(lower[e], x[e] + 1)
                if valid:
                    out.add(x)
                    seen_codes.add(code)
        return out

    def ngl2017(self):
        lower, out = self.singleton_bounds()
        for i, cut in enumerate(self.cuts):
            for x in self.allocations(cut, self.k, lower):
                self.work.candidates += 1
                support = self.support(x, cut)
                if self.orig[cut] == self.capacity:
                    self.work.structural_accepts += 1
                elif not self.residual_verify(x, support):
                    continue
                for prior in self.cuts[:i]:
                    self.work.duplicate_cut_checks += 1
                    if self.orig[prior] == self.orig[cut] and support <= self.members[prior]:
                        self.work.duplicate_removals += 1
                        break
                else:
                    out.add(x)
        return out

    def nx2020(self):
        lower, out = self.singleton_bounds()
        ordered = sorted(self.cuts, key=self.orig.__getitem__)
        for cap, cuts in groupby(ordered, key=self.orig.__getitem__):
            group = []
            for cut in cuts:
                for x in self.allocations(cut, self.k, lower):
                    self.work.candidates += 1
                    if cap == self.capacity:
                        self.work.structural_accepts += 1
                    else:
                        self.work.verified += 1
                        for e in self.support(x, cut):
                            successor = x[:e] + (x[e] + 1,) + x[e + 1:]
                            if self.flow(successor, limit=self.k + 1) <= self.k:
                                break
                        else:
                            group.append(x)
                        continue
                    group.append(x)
            group.sort()
            for i, x in enumerate(group):
                if i > 0 and x == group[i - 1]:
                    self.work.duplicate_removals += 1
                else:
                    out.add(x)
        return out

    def kozyra_support_index(self):
        # Kozyra Sec. IV-A: assign supports to the first cut containing
        # them, then intersect the edge-to-cut incidence sets.
        start = perf_counter()
        incidence = [set() for _ in self.w]
        for cut in self.cuts:
            for e in cut:
                incidence[e].add(cut)
        index = {}
        for i, cut in enumerate(self.cuts):
            subsets = {support for size in range(2, len(cut) + 1)
                       for support in combinations(cut, size)}
            for prior in self.cuts[:i]:
                shared = sorted(self.members[cut] & self.members[prior])
                for size in range(2, len(shared) + 1):
                    subsets.difference_update(combinations(shared, size))
            for support in sorted(subsets, key=lambda u: (len(u), u)):
                owners = incidence[support[0]].intersection(*(incidence[e] for e in support[1:]))
                index[support] = tuple(sorted(owners))
        self.support_index_seconds = perf_counter() - start
        return index

    def kozyra2022(self):
        containing = self.kozyra_support_index()
        lower, out = self.singleton_bounds()
        upper = tuple(min(w - 1, self.k) for w in self.w)
        for support, owners in containing.items():
            self.work.supports += 1
            owner = min(owners, key=self.orig.__getitem__)
            total = self.k - self.orig[owner] + sum(self.w[e] for e in support)
            owner_set = set(owners)
            other_cuts = [c for c in self.cuts if c not in owner_set]
            for x in self.allocations(support, total, lower, upper):
                self.work.candidates += 1
                self.work.verified += 1
                if all(self.cut_value(x, c) > self.k for c in other_cuts):
                    out.add(x)
        return out

    def xu2026(self):
        lower, out = self.singleton_bounds()
        groups = {}
        for cut in self.cuts:
            groups.setdefault(self.orig[cut], []).append(cut)
        for cap, cuts in sorted(groups.items()):
            for i, cut in enumerate(cuts):
                cutset = self.members[cut]
                differences = set()
                for prior in cuts[:i]:
                    self.work.duplicate_cut_checks += 1
                    difference = cutset - self.members[prior]
                    if sum(self.w[e] for e in difference) <= self.k:
                        differences.add(difference)
                minimal = [d for d in sorted(differences, key=lambda d: (len(d), sorted(d)))
                           if not any(other < d for other in differences)]
                upper = list(self.w)
                obligations = []
                for difference in minimal:
                    if len(difference) == 1:
                        e = next(iter(difference))
                        upper[e] -= 1
                    else:
                        obligations.append(difference)
                for x in self.allocations(cut, self.k, lower, upper, tuple(obligations)):
                    self.work.candidates += 1
                    self.work.verified += 1
                    support = self.support(x, cut)
                    # Owner already has x(C)=k. Compare the two classes
                    # of competing cuts as in the paper's Theorem 1.
                    for other in self.cuts:
                        if other == cut:
                            continue
                        members = self.members[other]
                        if not (members & support) or self.orig[other] > self.k + cap:
                            continue
                        value = self.cut_value(x, other)
                        if value < self.k or (value == self.k and not support <= members):
                            break
                    else:
                        out.add(x)
        return out


ALGORITHMS = ("jly", "fm2016", "ngl2017", "nx2020", "kozyra2022", "xu2026")


def solve(net, demand, method, cuts=None):
    if method not in ALGORITHMS:
        raise ValueError(f"Unknown method: {method}")
    if type(demand) is not int or demand < 1:
        raise ValueError("Demand must be a positive integer")
    start = perf_counter()
    supplied_cuts = cuts is not None
    cuts = minimal_cuts(net) if cuts is None else cuts
    cut_seconds = perf_counter() - start if not supplied_cuts else 0.0
    start = perf_counter()
    search = Search(net, demand - 1, cuts)
    search.capacity = min(search.orig.values(), default=0)
    result = {net.w} if demand > search.capacity else getattr(search, method)()
    seconds = perf_counter() - start
    return result, dict(cut_seconds=cut_seconds, enumeration_seconds=seconds,
                        cut_count=len(cuts), maximum_flow=search.capacity,
                        support_index_seconds=search.support_index_seconds, **asdict(search.work))
