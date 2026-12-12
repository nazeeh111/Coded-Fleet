"""Independent checks of the flow decoder, counterexamples and raw log replay."""
from fractions import Fraction
from itertools import combinations, product
import json
from pathlib import Path
import random
import unittest

from codec import cut, decode
from diagnose import analyze, replay, trace
from paths import certificate, decode_exact


class Paths(unittest.TestCase):
    def check_graph(self, n, m, edges, budget, bad=()):
        a = [Fraction(i, 11) for i in range(n)]
        b = [Fraction(-j - 1, 13) for j in range(m)]
        records = [(i, j, a[i] + b[j] + (17 - 3 * (k % 9) if k in bad else 0))
                   for k, (i, j) in enumerate(edges)]
        out = decode_exact(n, m, records, budget, explain=True)
        self.assertEqual(out["cut"], cut(n, m, edges)[0])
        side = out["side"]
        self.assertNotIn(0, side["robots"])
        self.assertTrue(side["robots"] or side["routes"])
        self.assertEqual(out["crossing"], [k for k, (i, j) in enumerate(edges)
                         if (i in side["robots"]) != (j in side["routes"])])
        if out["cut"] <= 2 * budget:
            self.assertFalse(out["identifiable"])
            w = out["counterexample"]
            self.assertNotEqual((w["robot_a"], w["route_a"]), (w["robot_b"], w["route_b"]))
            for name in ("a", "b"):
                self.assertEqual(w["robot_" + name][0], 0)
                errors = [k for k, (i, j) in enumerate(edges)
                          if w["transcript"][k] != w["robot_" + name][i] + w["route_" + name][j]]
                self.assertEqual(errors, w["bad_" + name])
                self.assertLessEqual(len(errors), budget)
            return
        self.assertTrue(out["identifiable"])
        self.assertEqual(out["status"], "ok")
        self.assertEqual((out["robot"], out["route"], out["bad"]), (a, b, sorted(bad)))
        self.assertEqual(len(out["paths"]), n + m - 1)
        for sink, group in enumerate(out["paths"], 1):
            used = set()
            self.assertEqual(len(group), 2 * budget + 1)
            for path in group:
                pos = 0
                for k, sign in path:
                    self.assertNotIn(k, used)
                    used.add(k)
                    i, j = edges[k]
                    u, v = (i, n + j) if sign == 1 else (n + j, i)
                    self.assertEqual(pos, u)
                    pos = v
                self.assertEqual(pos, sink)

    def test_multigraphs(self):
        pairs = list(product(range(2), repeat=2))
        for counts in product(range(4), repeat=4):
            edges = [p for p, count in zip(pairs, counts) for _ in range(count)]
            for s in range(3):
                self.check_graph(2, 2, edges, s, range(min(s, len(edges))))

    def test_random_graphs(self):
        rng = random.Random(39)
        for _ in range(140):
            n, m = rng.randrange(1, 6), rng.randrange(1, 6)
            edges = [(rng.randrange(n), rng.randrange(m)) for _ in range(rng.randrange(46))]
            s = rng.randrange(4)
            self.check_graph(n, m, edges, s, rng.sample(range(len(edges)), min(s, len(edges))))

    def test_all_supports(self):
        # K4,4 with each edge repeated twice has cut 8. Check all two-error locations.
        edges = list(product(range(4), repeat=2)) * 2
        for bad in combinations(range(len(edges)), 2):
            self.check_graph(4, 4, edges, 2, bad)

    def test_many_vertices(self):
        rows = [(i, (i + k) % 50, 2*i + (i + k) % 50)
                for i in range(50) for k in range(7)]
        for k in (0, 29, 312):
            i, j, y = rows[k]
            rows[k] = (i, j, y + 10**45)
        out = decode_exact(50, 50, rows, 3)
        self.assertEqual((out["cut"], out["bad"]), (7, [0, 29, 312]))
        self.assertEqual(out["robot"], list(range(0, 100, 2)))
        self.assertEqual(out["route"], list(range(50)))

    def test_reference_agreement(self):
        rng = random.Random(419)
        for _ in range(80):
            rows = [(i, j, 2*i - j + rng.choice((0, 0, 0, 0, 1)))
                    for i, j in product(range(3), repeat=2)]
            out, ref = decode_exact(3, 3, rows, 1), decode(3, 3, rows, 1)
            for name in ("status", "cut", "bad", "robot", "route"):
                self.assertEqual(out.get(name), ref.get(name))

    def test_input_validation(self):
        for n, m, pairs in ((1, 1, [(0, 1)]), (2, 1, [(-1, 0)]), (0, 2, [])):
            with self.assertRaises(ValueError):
                certificate(n, m, pairs)
        for y in (True, 0.1, float("nan")):
            with self.assertRaises(ValueError):
                decode_exact(1, 1, [(0, 0, y)], 0)

    def test_files(self):
        for name, status in (("corrupt", "ok"), ("ambiguous", "insufficient"),
                             ("inconsistent", "reject"), ("noisy", "ok")):
            data = json.loads(Path(f"examples/{name}.json").read_text(), parse_float=Fraction)
            d = analyze(data)
            self.assertEqual(d["status"], status)
            if status == "ok":
                self.assertEqual(d["bad"], [5])
            if name == "corrupt":
                self.assertEqual(d["corrected"][5], 8)
            if name == "noisy":
                for bounds, actual in ((d["robot_bounds"], (0, 3)), (d["route_bounds"], (0, 2))):
                    for (lo, hi), target in zip(bounds, actual):
                        self.assertLessEqual(lo, target)
                        self.assertGreaterEqual(hi, target)

    def test_archived_replay_without_ground_truth(self):
        for policy in ("passive", "adaptive", "periodic", "random", "coded"):
            data = trace("results/traces.jsonl.gz", 1000, "robot-first", policy)
            blind = {"rounds": [{"t": r["t"], "jobs": [
                {key: z[key] for key in ("i", "j", "record", "base")} for z in r["jobs"]]}
                for r in data["rounds"]]}
            for end, row in enumerate(data["rounds"], 1):
                d = replay(blind, end)
                for k, v in row["diagnosis"].items():
                    self.assertEqual(v, d[k])
                if end == 4 and policy in ("coded", "passive"):
                    self.assertEqual(d["identifiable"], policy == "coded")
                    self.assertEqual(len(d["bad_jobs"]), int(policy == "coded"))
