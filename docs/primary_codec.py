"""Small-fleet reference codec. Each observation is (robot, route, corrected time)."""
from functools import lru_cache
from itertools import combinations, product
from math import inf, isfinite


@lru_cache(None)
def crosses(n, m, i, j):
    if not (0 <= i < n and 0 <= j < m):
        raise ValueError("endpoint out of range")
    # Representatives exclude the last vertex. Retain every nonempty subset.
    return tuple(((z >> i) ^ (z >> (n + j))) & 1
                 for z in range(1, 1 << (n + m - 1)))


def cut(n, m, edges):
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
    if s < 0 or int(s) != s:
        raise ValueError("invalid budget")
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


def decode(n, m, records, s=1, radius=0):
    """Gauge x[0]=0. Use integers/Fractions for exact results. radius may be per record.
    Returns a feasible fit, compulsory bad indices and marginal bounds over all fits.
    """
    if not isinstance(s, int) or s < 0:
        raise ValueError("invalid budget")
    rows = [(i, n+j, y) for i, j, y in records]
    radii = list(radius) if hasattr(radius, '__iter__') else [radius]*len(rows)
    if len(radii) != len(rows) or any(e < 0 or not isfinite(e) for e in radii):
        raise ValueError("invalid noise envelope")
    if any(not isfinite(y) for _, _, y in rows):
        raise ValueError("nonfinite input")
    lam = distance(n, m, tuple(sorted((i,j-n) for i,j,y in rows)))
    if lam <= 2*s:
        return dict(status="insufficient", cut=lam)
    N = n+m
    lower, upper = [inf]*N, [-inf]*N
    compulsory = set(range(len(rows)))
    first = None
    # Every smaller deletion can be extended to size s. Such extensions
    # preserve feasibility, so their union gives exact marginal ranges.
    for skip in combinations(range(len(rows)), s):
        d = _fit(N, rows, radii, skip)
        if d is None:
            continue
        compulsory.intersection_update(skip)
        for i in range(N):
            lower[i] = min(lower[i], -d[i][0])
            upper[i] = max(upper[i], d[0][i])
        if first is None:
            first = d[0]
            if not any(radii):
                compulsory = {h for h,(i,j,y) in enumerate(rows) if y != first[i]-first[j]}
                break
    if first is None:
        return dict(status="reject", cut=lam)
    return dict(status="ok", cut=lam, robot=first[:n], route=[-x for x in first[n:]],
                bad=sorted(compulsory), robot_bounds=list(zip(lower[:n],upper[:n])),
                route_bounds=[(-upper[i],-lower[i]) for i in range(n,N)])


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
