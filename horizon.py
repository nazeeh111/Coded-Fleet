"""Shortest uniformly correcting service block for a fixed 3 by 3 menu."""
from itertools import combinations, permutations

MATCHINGS = tuple(permutations(range(3)))


def shortest(menu, s=1):
    """Return a shortest plan, or None if every horizon is impossible.

    Repeatable perfect matchings only. No switch costs in this horizon result.
    Use codec.design for price optimization at the chosen horizon.
    """
    if type(s) is not int or s < 0:
        raise ValueError("invalid corruption budget")
    menu = sorted(set(tuple(p) for p in menu))
    if any(p not in MATCHINGS for p in menu):
        raise ValueError("each batch must be a permutation of 0, 1, 2")

    def disjoint(family):
        return all(len(set(col)) == len(family) for col in zip(*family))

    if s:
        for a, b, c in combinations(menu, 3):
            if disjoint((a, b, c)):
                return (a,) * s + (b,) * s + (c,)
    for a, b in combinations(menu, 2):
        if disjoint((a, b)):
            return (a, b) * (s + 1)
    return None
