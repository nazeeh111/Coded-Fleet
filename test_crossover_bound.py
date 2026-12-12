from fractions import Fraction as F
from itertools import combinations, product
from math import inf
import unittest

from crossover_bound import cheapest_test, common_prefix, crossing, delay, vote


HOME = ((0, 0), (1, 1))
SWAP = ((0, 1), (1, 0))
PAIR = (0, 0)
DRIFT = dict(s=1, eta=F(1, 5), slope=F(1, 10), cap=1)


def price(t, prev, p):
    return 2 * int(p != prev) + 3 * int(p == SWAP)


class DelayBound(unittest.TestCase):
    def test_equality_and_ineligibility(self):
        self.assertEqual(delay(**DRIFT, capacity=2), 6)
        self.assertEqual(delay(**DRIFT, capacity=0), inf)
        self.assertEqual(delay(1, F(1, 5), F(1, 10), F(2, 5), 2), inf)
        self.assertIsNone(cheapest_test([[HOME]] * 20, HOME, PAIR, price, **DRIFT))
        self.assertIsNone(cheapest_test([[HOME, SWAP]] * 5, HOME, PAIR, price, **DRIFT))
        best = cheapest_test([[HOME, SWAP]] * 6, HOME, PAIR, price, **DRIFT)
        self.assertEqual(best, (8, 6, (HOME,)*4 + (SWAP,)*2))

    def test_all_early_schedules_are_ambiguous(self):
        for plan in product((HOME, SWAP), repeat=5):
            prefix = common_prefix(plan, PAIR, **DRIFT)
            self.assertEqual(len(prefix), 10)
            self.assertLessEqual(sum(abs(a-y)>DRIFT["eta"] for t,i,j,a,b,y in prefix), 1)
            self.assertLessEqual(sum(abs(b-y)>DRIFT["eta"] for t,i,j,a,b,y in prefix), 1)
        # At the threshold h=2 eta, even a crossing can return the midpoint.
        data = common_prefix([SWAP]*6, PAIR, **DRIFT)
        self.assertEqual(len(data), 10)
        self.assertEqual(data[7][-1], F(1, 5))

    def test_decimal_drift_equality(self):
        args = dict(s=0, eta=.25, slope=.1, cap=1)
        self.assertEqual(delay(**args, capacity=2), 6)
        self.assertEqual(cheapest_test([[SWAP]] * 6, HOME, PAIR, price, **args)[1], 6)
        self.assertEqual(len(common_prefix([SWAP] * 6, PAIR, **args)), 10)
        self.assertEqual(vote([(5, 0, 1, .25)], PAIR, **args), "?")
        self.assertEqual(vote([(6, 0, 1, .35)], PAIR, **args), "robot")

    def test_large_integer_votes(self):
        # Floating division by two would round this odd value up to h-eta.
        h = 2**53 + 3
        eta = (h - 1) // 2
        for i, j, high, low in [(0, 1, "robot", "route"), (1, 0, "route", "robot")]:
            for value, expected in [(h - eta, high), (eta, low)]:
                self.assertEqual(vote([(1, i, j, value)], PAIR, s=0, eta=eta,
                                      slope=h, cap=h), expected)

    def test_matching_upper_bound(self):
        plan = (HOME,)*4 + (SWAP,)*2
        for name, side in (("robot", 0), ("route", 1)):
            for corrupted in range(12):
                rows = []
                for t, batch in enumerate(plan, 1):
                    for job in batch:
                        h = F(t, 10)
                        y = h - F(1, 5) if job[side] == 0 else F(1, 5)
                        if len(rows) == corrupted:
                            y = -1000 if job[side] == 0 else 1000
                        rows.append((t, *job, y))
                self.assertEqual(vote(rows[:10], PAIR, **DRIFT), "?")
                self.assertEqual(vote(rows, PAIR, **DRIFT), name)

    def test_minimum_price_against_brute_force(self):
        def price_at(t, prev, p):
            return (t % 3 + 1) * (p == SWAP) + 5 * (prev != p)
        for forced in combinations(range(8), 2):
            menus = [[HOME] if t in forced else [HOME, SWAP] for t in range(8)]
            best = cheapest_test(menus, HOME, PAIR, price_at, **DRIFT)
            options = []
            for plan in product(*menus):
                votes = cost = 0
                prev = HOME
                for t, p in enumerate(plan, 1):
                    if t > 4:
                        votes += sum(crossing(PAIR, job) for job in p)
                    cost += price_at(t, prev, p)
                    if votes >= 3:
                        options.append((cost, t))
                        break
                    prev = p
            self.assertEqual(best[:2] if best else None, min(options, default=None))
