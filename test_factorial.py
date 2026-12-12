"""Check the held-out grid without using the reporting code to compute the answers."""
from collections import Counter, defaultdict
import csv
import gzip
from itertools import product
from pathlib import Path
import unittest

from factorial import measure, simulate


def table(name):
    with Path("results", name + ".csv").open(newline="") as f:
        return list(csv.DictReader(f))


class FactorialStudy(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rows = defaultdict(dict)
        with gzip.open("results/factorial.csv.gz", "rt", newline="") as f:
            for row in csv.DictReader(f):
                key = int(row["seed"]), int(row["switch"]), int(row["phase"]), row["scenario"]
                observer = row["observer"]
                if observer in cls.rows[key]:
                    raise ValueError("duplicate policy on a workload")
                cls.rows[key][observer] = row

    def test_balance_and_costs(self):
        keys = product(range(3000, 3024), range(8, 16), range(6), ("robot-first", "route-first"))
        self.assertEqual(set(self.rows), set(keys))
        observers = {"passive", "adaptive", "periodic", "random", "oracle", "coded",
                     "order0321", "recent", "masked"}
        for group in self.rows.values():
            self.assertEqual(set(group), observers)
            for name, row in group.items():
                cost = sum(float(row[k]) for k in
                           ("travel", "work", "setup", "queue", "noise", "effect", "penalty", "wall"))
                self.assertAlmostEqual(float(row["cost"]), cost)
                self.assertAlmostEqual(float(row["penalty"]), 8 * int(row["failures"]))
                self.assertAlmostEqual(float(row["jobs_min"]) * float(row["wall"]),
                                       60 * (72 - int(row["failures"])))
                self.assertGreaterEqual(float(row["travel"]), float(row["detour"]))
                for k in ("noise", "work", "effect"):
                    self.assertAlmostEqual(float(row[k]), float(group["coded"][k]))
                if name in {"masked", "recent"}:
                    for k in ("cost", "jobs_min", "worst", "wall", "penalty", "setup", "queue"):
                        self.assertEqual(row[k], group["coded"][k])

    def test_aggregate(self):
        means = table("factorial_means")
        self.assertEqual(len(means), 9)
        for aggregate in means:
            name = aggregate["observer"]
            g = [d[name] for d in self.rows.values()]
            self.assertEqual(int(aggregate["episodes"]), 2 * len(g))
            self.assertEqual(int(aggregate["unresolved"]), sum(2 - round(2*float(r["resolved"])) for r in g))
            self.assertEqual(int(aggregate["wrong_calls"]), sum(round(24*float(r["wrong"])) for r in g))
            self.assertEqual(int(aggregate["outside_calls_wrong"]), sum(int(r["outside"]) for r in g))
            self.assertEqual(float(aggregate["max_job"]), max(float(r["worst"]) for r in g))
            for k in ("cost", "seconds", "jobs_min", "worst", "information", "immediate"):
                self.assertAlmostEqual(float(aggregate[k]), sum(float(r[k]) for r in g) / len(g))
        cells = table("factorial_cells")
        self.assertEqual(Counter(r["observer"] for r in cells), {m["observer"]: 48 for m in means})
        for r in cells:
            self.assertEqual(int(r["episodes"]), 96)
        for r in table("factorial_paired"):
            ref, metric = r["reference"], r["metric"]
            diff = sum(float(d["coded"][metric]) -
                       (0 if ref == "zero" else float(d[ref][metric])) for d in self.rows.values())
            self.assertAlmostEqual(float(r["delta"]), diff / len(self.rows))

    def test_regenerate_cases(self):
        for key in ((3000, 8, 0, "robot-first"), (3013, 11, 4, "route-first"),
                    (3023, 15, 5, "robot-first")):
            for observer, row in self.rows[key].items():
                result = measure(simulate(*key, observer), observer)
                for k, v in result.items():
                    if isinstance(v, float):
                        self.assertAlmostEqual(v, float(row[k]))
                    else:
                        self.assertEqual(str(v), row[k])
