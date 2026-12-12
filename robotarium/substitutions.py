"""Offline substitutions on baseline-subtracted simulator logs. Inputs stay unchanged."""
import csv
from collections import Counter
from statistics import median

from analyze import parse
from codec import decode
from prepare import ROOT

OUT = ROOT / "results"
ARCHIVE = OUT / "robotarium"
RADII = (0, 5, 10, 15, 20)
SHIFT = 120


def matched(mode):
    if mode not in ("robot_hold", "route_hold"):
        raise ValueError("expected one hold condition")
    def read(name):
        log = parse(ARCHIVE / (name + "-checked.txt"), "official-simulator")
        if log["status"] != "complete":
            raise ValueError("missing jobs")
        return log["records"]
    pairs = list(zip(read("baseline"), read(mode)))
    for a, b in pairs:
        if any(a[k] != b[k] for k in ("batch", "i", "j")):
            raise ValueError("unmatched job")
    return [(b["i"], b["j"], b["total_ticks"] - a["total_ticks"]) for a, b in pairs]


def classify(rows, radius):
    # The model has no access to the condition, edit location or wait columns.
    fit = decode(3, 3, rows, 1, radius)
    labels = []
    if fit["status"] == "ok":
        for group, key in (("R", "robot_bounds"), ("T", "route_bounds")):
            for i, (lo, _) in enumerate(fit[key]):
                if all(i == j or lo > hi for j, (_, hi) in enumerate(fit[key])):
                    labels.append(group + str(i))
    return (labels[0] if len(labels) == 1 else "?"), fit


def audit():
    for mode in ("robot_hold", "route_hold"):
        rows = matched(mode)
        for radius in RADII:
            for index in range(-1, len(rows)):
                sample = [(i, j, y + SHIFT * (h == index)) for h, (i, j, y) in enumerate(rows)]
                label, fit = classify(sample, radius)
                yield dict(source="offline-simulator-copy", mode=mode, radius=radius,
                           edited_index=index, added_ticks=SHIFT if index >= 0 else 0,
                           cut=fit["cut"], status=fit["status"], label=label,
                           compulsory=" ".join(map(str, fit.get("bad", []))))


def main():
    out = list(audit())
    with (OUT / "offline_substitutions.csv").open("w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=out[0], lineterminator="\n")
        writer.writeheader()
        writer.writerows(out)
    for mode in ("robot_hold", "route_hold"):
        field = 0 if mode == "robot_hold" else 1
        data = matched(mode)
        print(mode, "median change on target / other jobs",
              *(median(r[2] for r in data if (r[field] == 0) == selected) for selected in (True, False)))
        for radius in RADII:
            group = [r for r in out if r["mode"] == mode and r["radius"] == radius and r["edited_index"] >= 0]
            print("radius", radius, Counter((r["status"], r["label"]) for r in group),
                  "exact index", sum(r["compulsory"] == str(r["edited_index"]) for r in group))


if __name__ == "__main__":
    main()
