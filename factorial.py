"""Fully crossed, matched follow-up. See factorial-plan.md. No tuning on this grid."""
import argparse
import csv
import gzip
import io
import random
from collections import defaultdict
from concurrent.futures import ProcessPoolExecutor
from itertools import product
from statistics import fmean

from benchmark import OUT, episode, save
from fleet import POLICIES, ROUNDS, WINDOW, observe, run
from validation import recent_label

SEEDS = range(3000, 3024)
SWITCHES = range(8, 16)
PHASES = range(6)
DIRECTIONS = ("robot-first", "route-first")
EXECUTED = (*POLICIES, "order0321")
OBSERVERS = (*EXECUTED, "masked", "recent")
KEY = ("seed", "switch", "phase", "scenario", "observer")


def simulate(seed, switch, phase, scenario, observer):
    if observer not in OBSERVERS:
        raise ValueError("unknown observer")
    policy = "coded" if observer in ("masked", "recent") else observer
    order = None
    if policy == "order0321":
        policy, order = "periodic", (0, 3, 2, 1)
    return run(seed, scenario, policy, timing=(switch, phase), order=order)


def measure(data, observer):
    w, rows = data["layout"], data["rounds"]
    switch = w["switch_round"]
    history, seen = [], []
    for row in rows:
        diag = row["masked" if observer == "masked" else "diagnosis"]
        if observer == "recent":
            history.append(observe(row["jobs"]))
            diag = dict(diag, label=recent_label(diag["label"], history))
        seen.append(dict(row, readout=diag))
    events = [episode(section, "readout", observer == "oracle")
              for section in (seen[:switch], seen[switch:])]
    wrong = [r["t"] for r in seen if r["readout"]["label"] not in ("?", r["truth"])]
    jobs = [z for r in rows for z in r["jobs"]]
    wall = sum(r["duration"] for r in rows)
    failed = sum(j["failed"] for j in jobs)
    charges = {name: sum(z[name] for z in jobs)
               for name in ("travel", "detour", "work", "setup", "queue",
                            "noise", "effect", "penalty")}
    total = sum(r["cost"] for r in rows)
    # Detours are already part of travel. The synchronous clock is charged once.
    if abs(total - (sum(charges.values()) - charges["detour"] + wall)) > 1e-8:
        raise ValueError("unbalanced service ledger")
    return dict(seed=w["seed"], switch=switch, phase=w["error_phase"],
                scenario=data["scenario"], observer=observer,
                resolved=sum(e[0] for e in events) / 2, seconds=fmean(e[2] for e in events),
                wrong=len(wrong) / ROUNDS,
                outside=sum(not switch <= t < switch + WINDOW - 1 for t in wrong),
                abstain=sum(r["readout"]["label"] == "?" for r in seen) / ROUNDS,
                reject=sum(r["readout"]["status"] == "reject" for r in seen) / ROUNDS,
                jobs_min=(len(jobs) - failed) * 60 / wall, failures=failed,
                worst=max(j["elapsed"] for j in jobs), wall=wall, **charges, cost=total,
                immediate=sum(r["immediate"] for r in rows),
                information=sum(r["information"] for r in rows))


def layout(seed):
    metrics = []
    for switch, phase, scenario in product(SWITCHES, PHASES, DIRECTIONS):
        reference = None
        for policy in EXECUTED:
            data = simulate(seed, switch, phase, scenario, policy)
            if reference is None:
                reference = data["layout"]
            if data["layout"] != reference:
                raise ValueError("unmatched workloads")
            metrics.append(measure(data, policy))
            if policy == "coded":
                for readout in ("masked", "recent"):
                    metrics.append(measure(data, readout))
    return metrics


def group(rows, keys):
    parts = defaultdict(list)
    for r in rows:
        parts[tuple(r[k] for k in keys)].append(r)
    result = []
    for key, members in parts.items():
        d = dict(zip(keys, key))
        for field in members[0]:
            if field not in KEY:
                d[field] = fmean(m[field] for m in members)
        d["max_job"] = max(m["worst"] for m in members)
        d["episodes"] = 2 * len(members)
        d["unresolved"] = sum(round(2 * (1 - m["resolved"])) for m in members)
        d["wrong_calls"] = sum(round(ROUNDS * m["wrong"]) for m in members)
        d["calls"] = sum(round(ROUNDS * (1 - m["abstain"])) for m in members)
        d["wrong_given_call"] = d["wrong_calls"] / d["calls"] if d["calls"] else ""
        d["outside_calls_wrong"] = sum(m["outside"] for m in members)
        result.append(d)
    return result


def contrasts(by_layout):
    """Resample layouts together for all metrics. No windows as sampling units."""
    by_key = {(r["observer"], r["seed"]): r for r in by_layout}
    rng = random.Random(31019)
    indices = [rng.choices(range(len(SEEDS)), k=len(SEEDS)) for _ in range(4000)]
    result = []
    for reference in (*OBSERVERS, "zero"):
        if reference == "coded":
            continue
        metrics = ("immediate", "information") if reference == "zero" else (
            "resolved", "seconds", "wrong", "abstain", "jobs_min", "worst", "failures", "cost")
        for metric in metrics:
            x = [by_key["coded", seed][metric] - (
                0 if reference == "zero" else by_key[reference, seed][metric]) for seed in SEEDS]
            means = sorted(fmean(x[j] for j in draw) for draw in indices)
            result.append(dict(reference=reference, metric=metric, delta=fmean(x),
                               low=means[99], high=means[3899]))
    return result


def archive(rows):
    OUT.mkdir(exist_ok=True)
    with gzip.GzipFile(OUT / "factorial.csv.gz", "wb", mtime=0) as stream:
        with io.TextIOWrapper(stream, encoding="utf-8", newline="") as out:
            writer = csv.DictWriter(out, fieldnames=rows[0], lineterminator="\n")
            writer.writeheader()
            writer.writerows(rows)
    by_layout = group(rows, ("observer", "seed"))
    for file, table in (
        ("factorial_means", group(rows, ("observer",))),
        ("factorial_layouts", by_layout),
        ("factorial_cells", group(rows, ("observer", "switch", "phase"))),
        ("factorial_paired", contrasts(by_layout)),
    ):
        save(file + ".csv", table)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--workers", type=int, default=2)
    args = parser.parse_args()
    all_rows = []
    with ProcessPoolExecutor(args.workers) as workers:
        for seed, rows in zip(SEEDS, workers.map(layout, SEEDS)):
            print(seed, len(rows), flush=True)
            all_rows.extend(rows)
    archive(all_rows)


if __name__ == "__main__":
    main()
