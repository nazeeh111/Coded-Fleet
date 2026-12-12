"""Exploratory closed-loop controls on the same factorial grid.

The blind controller withholds scheduled records from dispatch and inference.
The unrestricted controller keeps all records but drops the four-batch cut
constraint. Both roll forward their own states, including the previous matching.
"""
import argparse
import csv
import gzip
import random
from concurrent.futures import ProcessPoolExecutor
from itertools import product
from statistics import fmean

from benchmark import OUT, save
from factorial import DIRECTIONS, PHASES, SEEDS, SWITCHES, group, measure
from fleet import run


def layout(seed):
    return [measure(run(seed, scenario, "coded", variant=variant, timing=(switch, phase)), variant)
            for switch, phase, scenario, variant in
            product(SWITCHES, PHASES, DIRECTIONS, ("blind", "unconstrained"))]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--workers", type=int, default=2)
    args = parser.parse_args()
    rows = []
    with ProcessPoolExecutor(args.workers) as pool:
        for seed, batch in zip(SEEDS, pool.map(layout, SEEDS)):
            rows.extend(batch)
            print(seed, len(batch), flush=True)
    with gzip.open(OUT / "factorial.csv.gz", "rt", newline="") as f:
        original = {(int(r["seed"]), int(r["switch"]), int(r["phase"]), r["scenario"]): r
                    for r in csv.DictReader(f) if r["observer"] == "coded"}
    for r in rows:
        a = original[r["seed"], r["switch"], r["phase"], r["scenario"]]
        if any(abs(r[k] - float(a[k])) > 1e-8 for k in ("work", "noise", "effect")):
            raise ValueError("unmatched inputs")
    save("feedback_runs.csv", rows)
    save("feedback_means.csv", group(rows, ("observer",)))
    paired = []
    layout_means = group(rows, ("observer", "seed"))
    with (OUT / "factorial_layouts.csv").open() as f:
        base = {int(row["seed"]): row for row in csv.DictReader(f) if row["observer"] == "coded"}
    rng = random.Random(31019)
    index = [rng.choices(range(len(SEEDS)), k=len(SEEDS)) for _ in range(4000)]
    for ref in ("blind", "unconstrained"):
        by_seed = {r["seed"]: r for r in layout_means if r["observer"] == ref}
        for key in ("cost", "resolved", "seconds", "wrong", "abstain", "jobs_min", "worst"):
            x = [float(base[s][key]) - by_seed[s][key] for s in SEEDS]
            bs = sorted(fmean(x[j] for j in sample) for sample in index)
            paired.append(dict(reference=ref, metric=key, delta=fmean(x), low=bs[99], high=bs[3899]))
    save("feedback_paired.csv", paired)


if __name__ == "__main__":
    main()
