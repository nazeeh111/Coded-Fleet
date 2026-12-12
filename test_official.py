"""Consumer checks on official-simulator artifacts. No Robotarium runtime needed."""
from pathlib import Path
from hashlib import sha256
from math import dist
import gzip
import json
import unittest
from robotarium.prepare import prepare, MODES, PIN
from robotarium.analyze import analyze, parse

OUT = Path("results/robotarium")


class OfficialReplay(unittest.TestCase):
    def test_standalone(self):
        scripts = prepare(Path("work/robotarium/prepared"))
        report = json.loads((OUT / "simulator.json").read_text())
        self.assertEqual(report["source"], "official-simulator")
        self.assertEqual(report["revision"], PIN["revision"])
        self.assertEqual([r["mode"] for r in report["conditions"]], list(MODES))
        for r in report["conditions"]:
            name = r["mode"]
            self.assertEqual(sha256(scripts[name].read_bytes()).hexdigest(), r["script_sha256"])
            log = OUT / f"{name}-checked.txt"
            self.assertIn("No errors or warnings", log.read_text())
            a = analyze(log, "official-simulator", 0)
            self.assertEqual(a["log_sha256"], r["log_sha256"])
            self.assertEqual(a["raw"]["cut"], 6)
            self.assertEqual(r["jobs"], 18)
            self.assertEqual(a["requested_wait_ticks"], 270 if name != "baseline" else 0)
            self.assertEqual(r["controller_ticks"], a["elapsed_batch_ticks"])
            self.assertEqual([z["total_ticks"] for z in a["records"]], r["raw_ticks"])

    def test_first_passage_and_poses(self):
        for name in MODES:
            data = json.loads(gzip.decompress((OUT / f"{name}.json.gz").read_bytes()))
            self.assertEqual(data["source"], "official-simulator")
            self.assertEqual(data["mode"], name)
            self.assertEqual(data["revision"], PIN["revision"])
            self.assertEqual(data["time_step_seconds"], .033)
            a = parse(OUT / f"{name}-capture.txt", "official-simulator")
            self.assertEqual(a["log_sha256"], data["capture_log_sha256"])
            frames = data["poses"]
            self.assertEqual(len(frames), a["elapsed_batch_ticks"])
            closest = min(dist(f[i][:2], f[j][:2]) for f in frames for i in range(3) for j in range(i))
            self.assertAlmostEqual(closest, data["min_pair_distance"])
            self.assertGreater(closest, .17)
            self.assertLess(max(abs(p[1]-(i-1)*.48) for f in frames for i, p in enumerate(f)), .15)
            start = 0
            for k, row in enumerate(a["records"]):
                i, j = row["i"], row["j"]
                job = frames[start:start + row["batch_ticks"]]
                turn = next(t for t, frame in enumerate(job)
                            if t >= row["imposed_ticks"] and frame[i][0] >= (-.06,.06,.18)[j]-.012)
                finished = next(t for t, frame in enumerate(job) if t >= turn and frame[i][0] <= -.30+.012)
                self.assertEqual(finished, row["total_ticks"])
                self.assertEqual(data["records"][k]["total_ticks"], finished)
                if i == 2:
                    start += row["batch_ticks"]
            self.assertEqual(start, len(frames))

    def test_offline_edits(self):
        # Recompute the result without using the driver's classifier or hold labels.
        import csv
        from codec import decode
        with open("results/offline_substitutions.csv") as f:
            rows = list(csv.DictReader(f))
        self.assertEqual(len(rows), 190)
        self.assertEqual(len({(r["mode"], r["radius"], r["edited_index"]) for r in rows}), 190)
        for mode in ("robot_hold", "route_hold"):
            base = parse(OUT / "baseline-checked.txt", "official-simulator")["records"]
            test = parse(OUT / f"{mode}-checked.txt", "official-simulator")["records"]
            for case in (r for r in rows if r["mode"] == mode):
                index, err, rad = map(int, (case["edited_index"], case["added_ticks"], case["radius"]))
                self.assertEqual(case["source"], "offline-simulator-copy")
                self.assertEqual(err, 120 if index >= 0 else 0)
                data = [(x["i"], x["j"], x["total_ticks"] - b["total_ticks"] + err*(k == index))
                        for k, (x, b) in enumerate(zip(test, base))]
                fit = decode(3, 3, data, 1, rad)
                self.assertEqual(fit["cut"], 6)
                self.assertEqual(fit["status"], case["status"])
                self.assertEqual(list(map(int, case["compulsory"].split())), fit.get("bad", []))
                if rad in (10, 15, 20) and index >= 0:
                    self.assertEqual(fit["bad"], [index])
                    group = "robot" if mode == "robot_hold" else "route"
                    self.assertEqual(case["label"], "R0" if group == "robot" else "T0")
                    bounds = fit[group + "_bounds"]
                    self.assertGreater(bounds[0][0], max(b[1] for b in bounds[1:]))
        self.assertEqual(sum(r["status"] == "reject" and r["radius"] == "5"
                             and r["edited_index"] != "-1" for r in rows), 32)
