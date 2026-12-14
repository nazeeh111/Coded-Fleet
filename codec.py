"""Small-fleet reference codec. Each observation is (robot, route, corrected time)."""
from bisect import bisect_left
from functools import lru_cache
from itertools import combinations, product
from math import inf, isfinite
from numbers import Rational

from paths import certificate


def _finite(x):
    # isfinite coerces very large integers and fractions to float.
    return isinstance(x, Rational) or isfinite(x)


@lru_cache(None)
def crosses(n, m, i, j):
    if not (0 <= i < n and 0 <= j < m):
        raise ValueError("endpoint out of range")
    # Representatives exclude the last vertex. Retain every nonempty subset.
    return tuple(((z >> i) ^ (z >> (n + j))) & 1
                 for z in range(1, 1 << (n + m - 1)))


def cut(n, m, edges):
    if any(type(x) is not int for x in (n, m)):
        raise ValueError("noninteger vertex count")
    if n + m > 12:
        graph = certificate(n, m, edges)
        side = graph["side"]
        mask = sum(1 << i for i in side["robots"]) + sum(1 << (n+j) for j in side["routes"])
        return graph["cut"], mask
    if min(n, m) < 1:
        raise ValueError("empty vertex class")
    counts = [0] * ((1 << (n + m - 1)) - 1)
    for i, j in edges:
        for k, bit in enumerate(crosses(n, m, i, j)):
            counts[k] += bit
    return min(counts), counts.index(min(counts)) + 1


@lru_cache(4096)
def distance(n, m, sorted_edges):
    return cut(n, m, sorted_edges)[0]


def design(n, m, menus, cost, s=1, prior=()):
    """Minimize a whole-schedule cost over eligible menus of matchings.
    A matching is an iterable of (robot, route) jobs. None means infeasible.
    """
    if type(s) is not int or s < 0:
        raise ValueError("invalid budget")
    # Materialize one-shot iterables once, including prior records and jobs.
    prior = tuple(tuple(edge) for edge in prior)
    menus = [[tuple(tuple(e) for e in batch) for batch in menu] for menu in menus]
    best = None
    for plan in product(*menus):
        edges = tuple(sorted((*prior, *(edge for batch in plan for edge in batch))))
        if distance(n, m, edges) > 2*s:
            candidate = cost(plan), plan
            if best is None or candidate[0] < best[0]:
                best = candidate
    return best


def _fit(size, rows, radii, skip):
    # d[u][v] bounds x_v - x_u. Zero radius preserves integer arithmetic.
    d = [[inf]*size for _ in range(size)]
    for k in range(size):
        d[k][k] = 0
    for h, (i, j, y) in enumerate(rows):
        if h not in skip:
            d[j][i] = min(d[j][i], y+radii[h])
            d[i][j] = min(d[i][j], -y+radii[h])
    for k, via in enumerate(d):
        for i, row in enumerate(d):
            a = row[k]
            if a == inf:
                continue
            for j, b in enumerate(via):
                if b != inf and a+b < row[j]:
                    row[j] = a+b
            if row[i] < 0:
                return None
    return d


def _merge(ranges, low, high):
    """Insert one closed interval into an ordered disjoint union in place."""
    begin = bisect_left(ranges, (low,))
    if begin and ranges[begin-1][1] >= low:
        begin -= 1
    end = begin
    while end < len(ranges) and ranges[end][0] <= high:
        low = min(low, ranges[end][0])
        high = max(high, ranges[end][1])
        end += 1
    ranges[begin:end] = [(low, high)]


class _Projections:
    """Marginal supports. Different intervals need not share a common witness."""

    def __init__(self, n, m, rows):
        # Difference x_i - x_j. Routes use the opposite potential sign.
        self.axes = ([(i, 0) for i in range(n)]
                     + [(0, n+j) for j in range(m)]
                     + [(i, j) for i, j, _ in rows])
        self.ranges = [[] for _ in self.axes]
        self.feasible = 0

    def include(self, d):
        self.feasible += 1
        for ranges, (i, j) in zip(self.ranges, self.axes):
            _merge(ranges, -d[i][j], d[j][i])

    def explain(self, n, m, rows, radii, first):
        records, missed = [], []
        for k, (i, j, y) in enumerate(rows):
            radius = radii[k]
            lo, hi = y - radius, y + radius
            ranges = self.ranges[n+m+k]
            possible = any(a <= hi and b >= lo for a, b in ranges)
            certain = ranges[0][0] >= lo and ranges[-1][1] <= hi
            fit = first[i] - first[j]
            if not lo <= fit <= hi:
                missed.append(k)
            records.append(dict(index=k, observed=y, radius=radius, fitted=fit,
                                prediction_ranges=ranges,
                                status="always_fits" if certain else "conditional" if possible else "excluded"))
        return dict(robot_ranges=self.ranges[:n], route_ranges=self.ranges[n:n+m],
                    feasible_deletions=self.feasible, selected_bad=missed, records=records)


def decode(n, m, records, s=1, radius=0, *, explain=False):
    """Gauge x[0]=0. Use integers/Fractions for exact results. radius may be per record.
    Returns a feasible fit, compulsory bad indices and marginal bounds over all fits.
    For rational inputs, explain=True also gives full unions and record-level support.
    """
    if type(s) is not int or s < 0:
        raise ValueError("invalid budget")
    records = list(records)
    if any(type(i) is not int or type(j) is not int for i, j, _ in records):
        raise ValueError("noninteger endpoint")
    rows = [(i, n+j, y) for i, j, y in records]
    if hasattr(radius, '__iter__'):
        radii = list(radius)
    else:
        if radius < 0 or not _finite(radius):
            raise ValueError("invalid noise envelope")
        radii = [radius]*len(rows)
    if len(radii) != len(rows) or any(e < 0 or not _finite(e) for e in radii):
        raise ValueError("invalid noise envelope")
    if any(not _finite(y) for _, _, y in rows):
        raise ValueError("nonfinite input")
    if explain and (any(not isinstance(y, Rational) for _, _, y in rows)
                    or any(not isinstance(r, Rational) for r in radii)):
        raise ValueError("Use integers or fractions for exact support explanations.")
    lam = distance(n, m, tuple(sorted((i,j-n) for i,j,y in rows)))
    if lam <= 2*s:
        return dict(status="insufficient", cut=lam)
    N = n+m
    lower, upper = [inf]*N, [-inf]*N
    compulsory = set(range(len(rows)))
    first = None
    support = _Projections(n, m, rows) if explain else None
    exact = not any(radii)
    # Every smaller deletion can be extended to size s. Such extensions
    # preserve feasibility, so their union gives exact marginal ranges.
    for skip in combinations(range(len(rows)), s):
        d = _fit(N, rows, radii, skip)
        if d is None:
            continue
        if support is not None:
            support.include(d)
        compulsory.intersection_update(skip)
        for i in range(N):
            lower[i] = min(lower[i], -d[i][0])
            upper[i] = max(upper[i], d[0][i])
        if first is None:
            first = d[0]
            if exact and not explain:
                compulsory = {h for h,(i,j,y) in enumerate(rows) if y != first[i]-first[j]}
                break
    if first is None:
        return dict(status="reject", cut=lam)
    result = dict(status="ok", cut=lam, robot=first[:n], route=[-x for x in first[n:]],
                  bad=sorted(compulsory), robot_bounds=list(zip(lower[:n], upper[:n])),
                  route_bounds=[(-upper[i], -lower[i]) for i in range(n, N)])
    if support is not None:
        result["support"] = support.explain(n, m, rows, radii, first)
    return result


def twins(n, m, edges, delta=1):
    """Two anchored worlds differing on a minimum cut, plus a midpoint transcript."""
    edges = list(edges)
    lam, mask = cut(n, m, edges)
    x = [delta*((mask >> i & 1)-(mask & 1)) for i in range(n+m)]
    clean = [x[i]-x[n+j] for i,j in edges]
    y = clean.copy()
    for h in [h for h,v in enumerate(clean) if v][:lam//2]:
        y[h] = 0
    return [0]*(n+m), x, y
