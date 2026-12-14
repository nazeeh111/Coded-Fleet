"""Independent small-grid and exact-arithmetic controls for diagnostic ranges."""
from fractions import Fraction
from itertools import product
from pathlib import Path
import json
import random
import subprocess
import sys
import unittest
from unittest.mock import patch

import codec
from diagnose import analyze, replay, trace


class Support(unittest.TestCase):
    def test_gapped_fit_has_two_explanations_but_no_middle(self):
        args = [sys.executable, "-S", "diagnose.py", "examples/gapped.json"]
        plain = json.loads(subprocess.check_output(args))
        report = json.loads(subprocess.check_output([*args, "--explain"]))
        proof = report.pop("support")
        self.assertEqual(report, plain)
        self.assertEqual(report["route_bounds"], [[1, 3]])
        self.assertEqual(proof["route_ranges"], [[[1, 1], [3, 3]]])
        self.assertEqual(proof["feasible_deletions"], 2)
        self.assertEqual(report["bad"], [])
        self.assertEqual(proof["selected_bad"], [0])
        self.assertEqual([r["status"] for r in proof["records"]],
                         ["conditional", "always_fits", "conditional"])

    def test_touching_intervals_and_rational_endpoints(self):
        data = dict(robots=1, routes=1, budget=1, records=[[0, 0, y] for y in (0, 1, 2)], radius=1)
        self.assertEqual(analyze(data, True)["support"]["route_ranges"], [[(0, 2)]])
        unit = Fraction(1, 3)
        data.update(records=[[0, 0, y] for y in (0, "2/3", "4/3")], radius="1/3")
        self.assertEqual(analyze(data, True)["support"]["route_ranges"], [[(unit, unit), (1, 1)]])
        data.update(records=[], radius=-1)
        with self.assertRaisesRegex(ValueError, "nonnegative"):
            analyze(data, True)
        with self.assertRaises(ValueError):
            codec.decode(1, 1, [], 0, -1)

    def test_deleted_record_can_still_be_forced_inside(self):
        rows = [(0, 0, y) for y in [2, 2, 2, 2, 20]]
        result = codec.decode(1, 1, rows, 2, [0, 0, 0, 1, 2], explain=True)
        self.assertEqual(result["bad"], [4])
        self.assertEqual(result["support"]["selected_bad"], [4])
        self.assertEqual(result["support"]["feasible_deletions"], 4)
        self.assertEqual([r["status"] for r in result["support"]["records"]],
                         ["always_fits"] * 4 + ["excluded"])

    def test_all_pairs_on_integer_oracle(self):
        # A potential lies within three retained edges of the anchor. All
        # fixed-deletion extrema are integral with integer data and radii.
        rng = random.Random(17)
        positions = list(product(range(2), repeat=2)) * 2
        counters = {"ok": 0, "reject": 0}
        for case in range(12):
            rows = [(i, j, rng.randint(-1, 1)) for i, j in positions]
            radii = [rng.choice([0, 1]) if case < 8 else 1 for _ in rows]
            if case % 2 == 0:
                rows[-1] = (1, 1, 2)
            extent = 3 * max(abs(y)+r for (_, _, y), r in zip(rows, radii))
            groups = [[] for _ in rows]
            for a, b, c in product(range(-extent, extent+1), repeat=3):
                x = (0, a, b, c)
                predicted = tuple(x[i] + x[2+j] for i, j in positions)
                misses = [h for h, (_, _, y) in enumerate(rows) if abs(y-predicted[h]) > radii[h]]
                if len(misses) <= 1:
                    for skipped in misses or range(len(rows)):
                        groups[skipped].append(x + predicted)
            groups = [group for group in groups if group]
            with patch.object(codec, "_fit", wraps=codec._fit) as fit:
                result = codec.decode(2, 2, rows, 1, radii, explain=True)
                self.assertEqual(fit.call_count, len(rows))
            counters[result["status"]] += 1
            self.assertEqual(result["status"], "ok" if groups else "reject")
            if not groups:
                continue
            support = result["support"]
            self.assertEqual(support["feasible_deletions"], len(groups))
            actual = support["robot_ranges"] + support["route_ranges"]
            actual.extend(r["prediction_ranges"] for r in support["records"])
            for axis, ranges in enumerate(actual):
                oracle = set()
                for group in groups:
                    projected = [row[axis] for row in group]
                    # Sample twice per unit so an open gap between two
                    # consecutive integral endpoints is not mistaken for a span.
                    oracle.update(range(2*min(projected), 2*max(projected)+1))
                agreed = {v for a, b in ranges for v in range(2*a, 2*b+1)}
                self.assertEqual(agreed, oracle)
                self.assertTrue(all(a[1] < b[0] for a, b in zip(ranges, ranges[1:])))
            self.assertEqual([r["index"] for r in support["records"] if r["status"] == "excluded"],
                             result["bad"])
        self.assertGreater(min(counters.values()), 0)

    def test_blind_replay_preserves_decisions(self):
        data = trace("results/traces.jsonl.gz", 1000, "robot-first", "coded")
        blind = {"rounds": [{"t": row["t"], "jobs": [
            {key: z[key] for key in ("i", "j", "record", "base")} for z in row["jobs"]]}
            for row in data["rounds"]]}
        explained = replay(blind, 4, explain=True)
        detail = explained.pop("support")
        self.assertEqual(explained, replay(blind, 4))
        forced = [{k:r[k] for k in ("round", "robot", "route")}
                  for r in detail["records"] if r["status"] == "excluded"]
        self.assertEqual(forced, explained["bad_jobs"])
        self.assertEqual(len(forced), 1)
        with self.assertRaises(ValueError):
            codec.decode(1, 1, [(0, 0, 1.)], 0, 1, explain=True)

    def test_existing_examples_preserve_answers(self):
        for name in ("ambiguous", "corrupt", "noisy", "inconsistent"):
            case = json.loads(Path("examples", name+".json").read_text(), parse_float=Fraction)
            current = analyze(case, explain=True)
            current.pop("support", None)
            current.pop("paths", None)
            self.assertEqual(current, analyze(case))
