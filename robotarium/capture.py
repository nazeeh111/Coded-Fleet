"""Replay the public controller in the official simulator with a read-only pose tap.

Run after prepare.py --simulator. This program is local-only. Submit the verified
standalone script, never this recording wrapper.
"""
import argparse
from contextlib import redirect_stdout
import gzip
import json
import math
import os
from pathlib import Path
import sys
import warnings

from analyze import analyze
from prepare import HERE, MODES, PIN, ROOT, check_source, digest


class Recorder:
    def __init__(self, simulator):
        self.simulator = simulator
        self.poses = []

    def get_poses(self):
        p = self.simulator.get_poses()
        self.poses.append(p.T.tolist())
        return p

    def set_velocities(self, ids, velocities):
        self.simulator.set_velocities(ids, velocities)

    def step(self):
        self.simulator.step()


def packet(mode, records, poses, dt):
    """Associate pre-step poses with the CF batch ledger. No interpolation."""
    if len(poses) != sum(r["batch_ticks"] for r in records[::3]):
        raise ValueError("controller clock and pose count disagree")
    minimum, lateral, farthest = math.inf, 0.0, 0.0
    for frame in poses:
        if len(frame) != 3 or any(len(p) != 3 or not all(map(math.isfinite, p)) for p in frame):
            raise ValueError("missing or invalid pose")
        for i, (x, y, theta) in enumerate(frame):
            lateral = max(lateral, abs(y - (i - 1) * .48))
            farthest = max(farthest, abs(x))
            for j in range(i):
                minimum = min(minimum, math.dist((x, y), frame[j][:2]))
    if minimum < .17 or lateral > .15 or farthest > .60:
        raise ValueError("unexpected lane excursion or spacing")
    offset = 0
    for batch in range(6):
        group = records[3*batch:3*batch+3]
        if not group or len({r["batch_ticks"] for r in group}) != 1:
            raise ValueError("inconsistent batch")
        for record in group:
            i, j = record["i"], record["j"]
            hold = record["imposed_ticks"]
            elapsed = record["total_ticks"]
            xs = [p[i][0] for p in poses[offset:offset+record["batch_ticks"]]]
            target = [-.06, .06, .18][j] - .012
            hit = next((t for t in range(hold, len(xs)) if xs[t] >= target), None)
            if hit is None or next((t for t in range(hit, len(xs)) if xs[t] <= -.30+.012), None) != elapsed:
                raise ValueError("first passage or return disagrees with logged completion")
        offset += group[0]["batch_ticks"]
    return dict(source="official-simulator", mode=mode, revision=PIN["revision"],
                sample="before controller step", time_step_seconds=dt,
                units=["metres", "metres", "radians"], records=records, poses=poses,
                min_pair_distance=minimum, max_lane_deviation=lateral, max_abs_x=farthest)


def record(checkout, mode):
    check_source(checkout)
    os.environ.update(MPLBACKEND="Agg", MPL_IGNORE_SYSTEM_FONTS="1",
                      MPLCONFIGDIR=str(ROOT / "work" / "matplotlib"), VECLIB_MAXIMUM_THREADS="1")
    sys.path.insert(0, str(checkout.resolve()))
    from crossover import START, trial
    from rps.robotarium import Robotarium
    from rps.utilities.barrier_certificates import create_uni_barrier_certificate_with_boundary

    directory = ROOT / "work" / "robotarium" / "capture"
    directory.mkdir(exist_ok=True, parents=True)
    log = directory / (mode + ".log")
    with log.open("w") as f, redirect_stdout(f), warnings.catch_warnings(record=True) as messages:
        warnings.simplefilter("always")
        sim = Robotarium(number_of_robots=3, initial_conditions=START.copy(),
                         show_figure=False, sim_in_real_time=False)
        arena = Recorder(sim)
        safe = create_uni_barrier_certificate_with_boundary(safety_radius=.17)
        complete = trial(arena, safe, mode)
        sim.debug()
    if messages or not complete or "No errors or warnings in your simulation!" not in log.read_text():
        raise RuntimeError([str(m.message) for m in messages] or "failed simulator diagnostics")
    records = analyze(log, "official-simulator", 0)["records"]
    data = packet(mode, records, arena.poses, float(sim.TIME_STEP))
    data.update(controller_sha256=digest(HERE / "crossover.py"), capture_log_sha256=digest(log))
    print(mode, len(arena.poses), "frames, minimum distance", data["min_pair_distance"],
          "m, maximum lateral deviation", data["max_lane_deviation"], "m")
    with gzip.GzipFile(directory / (mode + ".json.gz"), "wb", mtime=0) as f:
        f.write((json.dumps(data, separators=(",", ":"), allow_nan=False) + "\n").encode())


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--simulator", type=Path, required=True)
    parser.add_argument("--mode", choices=MODES)
    args = parser.parse_args()
    for mode in ([args.mode] if args.mode else MODES):
        record(args.simulator, mode)


if __name__ == "__main__":
    main()
