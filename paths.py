"""Exact recovery by edge-disjoint paths, with verifiable graph and error witnesses.

Edges are oriented robot -> route for bookkeeping. Time y = x_robot - x_route.
In the residual network an edge's signed flow is -1, 0 or 1. Parallel edges
have independent capacities. No cut enumeration or floating point arithmetic.
"""
from collections import deque
from fractions import Fraction


def _graph(n, m, edges):
    if any(type(x) is not int or x < 1 for x in (n, m)):
        raise ValueError("robot and route counts must be positive integers")
    adj = [[] for _ in range(n + m)]
    for k, (i, j) in enumerate(edges):
        if type(i) is not int or type(j) is not int or not (0 <= i < n and 0 <= j < m):
            raise ValueError("robot or route ID out of range")
        adj[i].append((n + j, k, 1))
        adj[n + j].append((i, k, -1))
    return adj


def _search(adj, flow, sink, peel):
    """Find an augmenting path, or a directed path in the final unit flow."""
    parent = {0: None}
    queue = deque([0])
    while queue:
        u = queue.popleft()
        for v, k, sign in adj[u]:
            f = flow[k] * sign
            if v in parent or (f != 1 if peel else f == 1):
                continue
            parent[v] = u, k, sign
            if v == sink:
                path = []
                while v != 0:
                    v, k, sign = parent[v]
                    path.append((k, sign))
                return path[::-1], None
            queue.append(v)
    return None, set(parent)


def _flows(adj, count, need):
    # Every cut separates some vertex from 0. Minimum degree is an upper
    # bound and the corresponding singleton is already a valid witness.
    vertex = min(range(len(adj)), key=lambda v: len(adj[v]))
    size = len(adj[vertex])
    side = {vertex} if vertex else set(range(1, len(adj)))
    paths = []
    for sink in range(1, len(adj)):
        if not size:
            break
        flow = [0] * count
        for value in range(size):
            path, reachable = _search(adj, flow, sink, False)
            if path is None:
                size = value
                side = set(range(len(adj))) - reachable
                break
            for k, sign in path:
                flow[k] += sign
        if size >= need > 0:
            votes = []
            for _ in range(need):
                path, _ = _search(adj, flow, sink, True)
                if path is None:
                    raise ArithmeticError("flow decomposition failed")
                for k, sign in path:
                    flow[k] -= sign
                votes.append(path)
            paths.append(votes)
    return size, side, paths


def _certificate(n, edges, size, side):
    boundary = [k for k, (i, j) in enumerate(edges) if (i in side) != (n + j in side)]
    if len(boundary) != size:
        raise ArithmeticError("cut witness has inconsistent size")
    return dict(cut=size, side={"robots": sorted(v for v in side if v < n),
                                "routes": sorted(v - n for v in side if v >= n)},
                crossing=boundary)


def certificate(n, m, edges):
    """Return a minimum nontrivial cut and its zero-based record indices."""
    edges = list(edges)
    adj = _graph(n, m, edges)
    size, side, _ = _flows(adj, len(edges), 0)
    return _certificate(n, edges, size, side)


def decode_exact(n, m, records, s=1, *, explain=False):
    """Decode integer or Fraction triples. Reject floats to avoid rounded equalities."""
    if type(s) is not int or s < 0:
        raise ValueError("budget must be a nonnegative integer")
    records = list(records)
    edges = [(i, j) for i, j, _ in records]
    if any(type(y) not in (int, Fraction) for _, _, y in records):
        raise ValueError("exact timings must be integers or fractions")
    adj = _graph(n, m, edges)
    need = 2 * s + 1
    size, side, paths = _flows(adj, len(edges), need)
    output = _certificate(n, edges, size, side)
    output.update(required=need, identifiable=size >= need)
    if size < need:
        # Witness to failure of a UNIFORM guarantee. This transcript may
        # differ from the supplied times, which might be uniquely explained.
        b = [int(i in side) for i in range(n + m)]
        y = [b[i] - b[n + j] for i, j in edges]
        split = output["crossing"][:size // 2]
        for k in split:
            y[k] = 0
        return dict(output, status="insufficient", counterexample=dict(
            robot_a=[0] * n, route_a=[0] * m, robot_b=b[:n], route_b=[-z for z in b[n:]],
            transcript=y, bad_a=[k for k, v in enumerate(y) if v], bad_b=split))
    x = [0]
    for group in paths:
        estimates = [-sum(sign * records[k][2] for k, sign in path) for path in group]
        x.append(sorted(estimates)[s])
    errors = [y - x[i] + x[n + j] for i, j, y in records]
    bad = [k for k, z in enumerate(errors) if z]
    if len(bad) > s:
        # Any in-budget fit would have won every majority.
        return dict(output, status="reject")
    if explain:
        output["paths"] = paths  # one group per non-anchor vertex in index order
    return dict(output, status="ok", robot=x[:n], route=[-v for v in x[n:]],
                bad=bad, errors=errors, corrected=[r[2] - z for r, z in zip(records, errors)])
