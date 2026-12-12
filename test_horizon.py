import unittest
from itertools import combinations, combinations_with_replacement
from functools import lru_cache

from codec import cut
from horizon import MATCHINGS, shortest


@lru_cache(None)
def separation(plan):
    return cut(3, 3, [job for p in plan for job in enumerate(p)])[0]


class Horizon(unittest.TestCase):
    def test_all_menus(self):
        counts = [0, 0, 0]
        for r in range(7):
            for menu in combinations(MATCHINGS, r):
                for s in range(4):
                    answer = shortest(menu, s)
                    if s == 1:
                        counts[0 if answer is None else len(answer) - 2] += 1
                    if answer is None:
                        self.assertEqual(separation(menu), 0)
                    else:
                        self.assertGreater(separation(answer), 2*s)
                        # A shorter plan can be padded to one just below the candidate.
                        for shorter in combinations_with_replacement(menu, len(answer) - 1):
                            self.assertLessEqual(separation(shorter), 2*s)
        self.assertEqual(counts, [16, 15, 33])

    def test_one_forbidden_edge(self):
        for i in range(3):
            for j in range(3):
                menu = [p for p in MATCHINGS if p[i] != j]
                for s in (0, 1, 2, 9):
                    self.assertEqual(len(shortest(menu, s)), 2*s + 2)
                    self.assertEqual(separation(shortest(menu, s)), 2*s + 2)

    def test_malformed(self):
        with self.assertRaises(ValueError):
            shortest([(0, 0, 2)])
