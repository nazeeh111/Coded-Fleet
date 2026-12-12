"""Minimax crossing cost for a known pair of drifting worlds.

Nonnegative transition charges are known and independent of the latent world.
Any round may have its own menu of eligible batches. The DP minimizes the
charge through the first certified decision, optionally by a deadline.
"""
from fractions import Fraction
from math import inf


def _exact(x):
    """Interpret decimal float literals by their shortest decimal representation."""
    return Fraction(str(x)) if isinstance(x, float) else Fraction(x)


def _parameters(s, eta, slope, cap):
    eta, slope, cap = map(_exact, (eta, slope, cap))
    if type(s) is not int or s < 0 or eta < 0 or slope <= 0 or cap <= 0:
        raise ValueError("invalid error, noise or drift parameters")
    return eta, slope, cap


def delay(s, eta, slope, cap, capacity):
    """Rounds from a common zero past. Fraction inputs avoid equality issues."""
    eta, slope, cap = _parameters(s, eta, slope, cap)
    if type(capacity) is not int or capacity < 0:
        raise ValueError("invalid crossing capacity")
    if capacity == 0 or cap <= 2 * eta:
        return inf
    return (2 * eta) // slope + (2*s + capacity) // capacity


def crossing(pair, job):
    i, j = job
    return (i == pair[0]) != (j == pair[1])


def cheapest_test(menus, initial, pair, charge, *, s, eta, slope, cap):
    """Return least cost, earliest round at that cost and a plan, or None.

    Menus and transition charges are known in advance.
    Each round must serve an eligible batch until stopping. charge(t,prev,batch)
    is a nonnegative known charge. Include all detour, setup and queue terms
    whose total is being bounded. A test reaches certainty at 2*s+1 votes.
    """
    eta, slope, cap = _parameters(s, eta, slope, cap)
    initial = tuple(tuple(job) for job in initial)
    states = {(initial, 0): (0, ())}
    best = None
    for t, menu in enumerate(menus, 1):
        new = {}
        visible = min(t * slope, cap) > 2 * eta
        for batch in menu:
            batch = tuple(tuple(job) for job in batch)
            gain = sum(crossing(pair, job) for job in batch) if visible else 0
            for (prev, count), (cost, plan) in states.items():
                step = charge(t, prev, batch)
                if not 0 <= step < inf:
                    raise ValueError("transition charges must be finite and nonnegative")
                value = cost + step
                candidate = plan + (batch,)
                if count + gain >= 2*s + 1:
                    if best is None or (value, t) < best[:2]:
                        best = value, t, candidate
                else:
                    key = batch, count + gain
                    if key not in new or value < new[key][0]:
                        new[key] = value, candidate
        states = new
        if not states:
            break
    return best


def common_prefix(plan, pair, *, s, eta, slope, cap):
    """Two clean timing sequences and a common record prefix through 2*s votes.

    All values have known offsets removed. Stop before the first observation
    that forces a distinction. A partial terminal batch is only a display aid.
    """
    eta, slope, cap = _parameters(s, eta, slope, cap)
    votes = 0
    prefix = []
    for t, batch in enumerate(plan, 1):
        h = min(t * slope, cap)
        for i, j in batch:
            a, b = int(i == pair[0]) * h, int(j == pair[1]) * h
            if abs(a - b) <= 2 * eta:
                y = (a + b) / 2
            elif votes < 2 * s:
                y = a if votes % 2 == 0 else b
                votes += 1
            else:
                return prefix
            prefix.append((t, i, j, a, b, y))
    return prefix


def vote(rows, pair, *, s, eta, slope, cap):
    """Classify two known worlds by records that cannot fit both noise intervals.

    Abstain until at least 2*s+1 such assignments. The simple binary test
    assumes one of the worlds, and does not replace general model checking.
    """
    eta, slope, cap = _parameters(s, eta, slope, cap)
    a_votes = b_votes = 0
    for t, i, j, y in rows:
        h = min(t * slope, cap)
        if h <= 2 * eta or not crossing(pair, (i, j)):
            continue
        if (2 * _exact(y) > h) == (i == pair[0]):
            a_votes += 1
        else:
            b_votes += 1
    if a_votes + b_votes <= 2 * s:
        return "?"
    return "robot" if a_votes > b_votes else "route"


if __name__ == "__main__":
    home = ((0, 0), (1, 1))
    swap = ((0, 1), (1, 0))
    args = dict(s=1, eta=Fraction(1, 5), slope=Fraction(1, 10), cap=1)

    def toll(t, prev, batch):
        # One per cross, plus a joint aisle fee and an interruption per switch.
        return 3 * (batch == swap) + 2 * (prev != batch)

    cost, t, plan = cheapest_test([[home, swap]]*6, home, (0, 0), toll, **args)
    print("Earliest possible round", delay(**args, capacity=2))
    print("Minimum toll by round", t, "=", cost, "for", ["swap" if p==swap else "home" for p in plan])
    print("Indistinguishable through round 5 (t, i, j, A, B, record)")
    for row in common_prefix(plan[:5], (0, 0), **args):
        print(*row)
