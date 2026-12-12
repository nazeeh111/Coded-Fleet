"""Check experimental controls on actual executed jobs, separately from the summaries."""
import csv
import gzip
from pathlib import Path
from statistics import fmean
from unittest import TestCase
from unittest.mock import patch

import fleet
from factorial import measure
from fleet import HOME, bill, cheapest, execute, infer, observe, run


def csv_rows(name):
    with Path("results", name + ".csv").open() as f:
        return list(csv.DictReader(f))


class Feedback(TestCase):
    def test_full_grid(self):
        def key(row):
            return tuple(row[k] for k in ("seed", "switch", "phase", "scenario"))

        with gzip.open("results/factorial.csv.gz", "rt") as f:
            base = {key(r): r for r in csv.DictReader(f) if r["observer"] == "coded"}
        self.assertEqual(len(base), 2304)
        extra = csv_rows("feedback_runs")
        self.assertEqual(len(extra), 2 * len(base))
        for variant in ("blind", "unconstrained"):
            group = {key(r): r for r in extra if r["observer"] == variant}
            self.assertEqual(set(group), set(base))
            for k, row in group.items():
                for field in ("work", "noise", "effect"):
                    self.assertAlmostEqual(float(row[field]), float(base[k][field]))
            for row in csv_rows("feedback_paired"):
                if row["reference"] != variant:
                    continue
                metric = row["metric"]
                diff = fmean(float(base[k][metric]) - float(group[k][metric]) for k in base)
                self.assertAlmostEqual(diff, float(row["delta"]))
            for k in [("3000", "8", "0", "robot-first"), ("3023", "15", "5", "route-first")]:
                d = run(int(k[0]), k[3], "coded", timing=(int(k[1]), int(k[2])), variant=variant)
                for name, value in measure(d, variant).items():
                    if isinstance(value, float):
                        self.assertAlmostEqual(value, float(group[k][name]))
                    else:
                        self.assertEqual(str(value), group[k][name])

    def test_no_label_feedback(self):
        # Human-readable labels are endpoints. Numerical predictions drive dispatch.
        def hide_labels(window):
            d, predictions = infer(window)
            return dict(d, label="?"), predictions

        original = run(3017, "route-first", "coded", timing=(11, 5))
        with patch.object(fleet, "infer", hide_labels):
            muted = run(3017, "route-first", "coded", timing=(11, 5))
        self.assertTrue(any(r["diagnosis"]["label"] != "?" for r in original["rounds"]))
        for r, u in zip(original["rounds"], muted["rounds"]):
            self.assertEqual(u["diagnosis"]["label"], "?")
            for k in ("assignment", "jobs", "duration", "cost"):
                self.assertEqual(r[k], u[k])

    def test_one_step_counterfactuals(self):
        # Rebuild both histories and hold the executed previous assignment fixed.
        for scenario in ("robot-first", "route-first"):
            d = run(3003, scenario, "coded", timing=(12, 3))
            prev, full, hidden = HOME, [], []
            w = d["layout"]
            for t, r in enumerate(d["rounds"]):
                def value(history):
                    _, pred = infer(history[-5:])
                    p = cheapest(w, prev, pred)
                    _, effects = fleet.causes(w, t, scenario)
                    return bill([z["elapsed"] for z in execute(w, t, prev, p, effects)])
                if r["probe"]:
                    self.assertAlmostEqual(r["immediate"], value(full) - r["cost"])
                    self.assertEqual(r["information"], 0)
                else:
                    self.assertAlmostEqual(r["cost"], value(full))
                    self.assertAlmostEqual(r["information"], value(hidden) - r["cost"])
                    self.assertEqual(r["immediate"], 0)
                full.append(observe(r["jobs"]))
                hidden.append([] if r["probe"] else full[-1])
                prev = r["assignment"]
