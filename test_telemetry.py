from pathlib import Path
import tempfile
import unittest

from robotarium.analyze import analyze, parse
from robotarium.prepare import prepare


class Telemetry(unittest.TestCase):
    def setUp(self):
        Path("work").mkdir(exist_ok=True)
        self.tmp = tempfile.TemporaryDirectory(dir="work", ignore_cleanup_errors=True)
        self.addCleanup(self.tmp.cleanup)
        self.log = Path(self.tmp.name) / "trial.log"
        self.baseline = Path("robotarium/local_baseline.log").read_text()

    def test_source_and_holds(self):
        self.log.write_text(self.baseline)
        with self.assertRaises(ValueError):
            parse(self.log, "hardware")
        with self.assertRaises(ValueError):
            parse(self.log, "hardware", run_id="test", script_sha256="0"*64)
        self.log.write_text("Your simulation took approximately 60 real seconds to execute.\n" +
                            self.baseline)
        with self.assertRaises(ValueError):
            parse(self.log, "hardware", run_id="test", script_sha256="0"*64)
        self.log.write_text(self.baseline.replace("baseline", "robot_hold"))
        with self.assertRaises(ValueError):
            parse(self.log, "local-kinematics")

    def test_failure_ledger(self):
        self.log.write_text("".join(f"CF baseline 0 {i} {i} -1 0 421 0\n" for i in range(3)))
        result = analyze(self.log, "local-kinematics", 5, allow_partial=True)
        self.assertEqual(result["status"], "timeout")
        self.assertEqual(result["elapsed_batch_ticks"], 421)
        self.assertEqual(result["failed_jobs"], 3)
        self.assertEqual(result["unlogged_jobs"], 15)
        self.assertNotIn("raw", result)
        with self.assertRaises(ValueError):
            analyze(self.log, "local-kinematics", 5)
        self.log.write_text("".join(f"CF robot_hold 0 {i} {i} -1 {10 if i==0 else 0} 11 1\n"
                                    for i in range(3)))
        result = parse(self.log, "local-kinematics")
        self.assertEqual(result["status"], "aborted")
        self.assertEqual(result["requested_wait_ticks"], 10)

    def test_corrupted_batch_clock(self):
        lines = self.baseline.splitlines()
        first = lines[0].split()
        first[-2] = str(int(first[-2]) + 1)
        self.log.write_text("\n".join([" ".join(first), *lines[1:]]))
        with self.assertRaises(ValueError):
            parse(self.log, "local-kinematics")

    def test_three_script_conditions(self):
        outputs = prepare(Path(self.tmp.name))
        baseline = Path("robotarium/crossover.py").read_text()
        for mode, path in outputs.items():
            self.assertEqual(path.read_text().replace(f"MODE = '{mode}'", "MODE = 'baseline'"),
                             baseline)
            d = parse("robotarium/local_" + mode + ".log", "local-kinematics")
            self.assertEqual((d["status"], d["failed_jobs"], d["unlogged_jobs"]), ("complete", 0, 0))
            self.assertEqual(d["requested_wait_ticks"], 270 if mode != "baseline" else 0)
