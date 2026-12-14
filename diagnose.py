"""Replay a timing file, or reconstruct a window from a synthetic service trace."""
import argparse
import gzip
import json
from fractions import Fraction
from pathlib import Path

from codec import decode
from fleet import WINDOW, envelopes, infer, observe
from paths import certificate, decode_exact


def number(x):
    if type(x) not in (int, Fraction, str):
        raise ValueError("expected an integer, decimal or fraction")
    return Fraction(x)


def analyze(obj, explain=False):
    """JSON decimals are parsed as rational numbers, without binary rounding."""
    if not isinstance(obj, dict) or set(obj) - {"robots", "routes", "budget", "records", "radius"}:
        raise ValueError("expected robots, routes, budget, records, and optional radius")
    n, m, s = obj["robots"], obj["routes"], obj["budget"]
    if type(s) is not int or s < 0:
        raise ValueError("budget must be a nonnegative integer")
    if not isinstance(obj["records"], list):
        raise ValueError("records must be a list")
    rows = [(i, j, number(t)) for i, j, t in obj["records"]]
    radius = obj.get("radius", 0)
    if isinstance(radius, list):
        radii = [number(v) for v in radius]
    else:
        bound = number(radius)
        if bound < 0:
            raise ValueError("radius must be nonnegative")
        radii = [bound] * len(rows)
    if len(radii) != len(rows) or any(r < 0 for r in radii):
        raise ValueError("one nonnegative radius required per record")
    if not any(radii):
        return dict(model="exact", **decode_exact(n, m, rows, s, explain=explain))
    graph = certificate(n, m, [(i, j) for i, j, _ in rows])
    if graph["cut"] <= 2 * s:
        return dict(model="bounded", **decode_exact(n, m, rows, s))
    out = decode(n, m, rows, s, radii, explain=explain)
    out.update(graph, model="bounded", required=2*s+1, identifiable=True)
    return out


def replay(data, end, *, explain=False):
    """Read IDs, recorded times and known offsets only. end is one-based."""
    if not 1 <= end <= len(data["rounds"]):
        raise ValueError("round outside trace")
    recent = data["rounds"][max(0, end - WINDOW):end]
    batches = [observe(row["jobs"]) for row in recent]
    result, _ = infer(batches)
    ids = [(r["t"] + 1, z["i"], z["j"]) for r in recent for z in r["jobs"]]
    graph = certificate(3, 3, [(i, j) for _, i, j in ids])
    if result["cut"] != graph["cut"]:
        raise ArithmeticError("cut implementations disagree")
    if explain and result["status"] == "ok":
        # Reconstruct the decimal evidence separately. Keep the recorded
        # floating-point policy unchanged, and never condition on hidden causes.
        rows = [(z["i"], z["j"], Fraction(str(z["record"])) - Fraction(str(z["base"])))
                for r in recent for z in r["jobs"]]
        exact = decode(3, 3, rows, 1, envelopes(batches, exact=True), explain=True)
        if exact["status"] != result["status"] or exact["bad"] != result["bad"]:
            raise ValueError("Decimal reconstruction disagrees with the recorded exclusion decision.")
        result["support"] = exact["support"]
        for row, (t, i, j) in zip(result["support"]["records"], ids):
            row.update(round=t, robot=i, route=j)
    return dict(result, model="bounded", required=3, identifiable=graph["cut"] >= 3,
                side=graph["side"], crossing=graph["crossing"],
                bad_jobs=[dict(round=ids[k][0], robot=ids[k][1], route=ids[k][2])
                          for k in result["bad"]], end_round=end, window=len(recent))


def trace(path, seed, scenario, policy):
    with gzip.open(path, "rt", encoding="utf-8") as source:
        for line in source:
            d = json.loads(line)
            if (d["layout"]["seed"], d["scenario"], d["policy"]) == (seed, scenario, policy):
                return d
    raise ValueError("no such trace for this seed, scenario and policy")


def rational(x):
    if isinstance(x, Fraction):
        return int(x) if x.denominator == 1 else str(x)
    raise TypeError("not a rational number")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    source = parser.add_mutually_exclusive_group(required=True)
    source.add_argument("file", type=Path, nargs="?", help="JSON record file")
    source.add_argument("--trace", type=Path, help="benchmark traces.jsonl.gz")
    parser.add_argument("--seed", type=int, default=1000)
    parser.add_argument("--scenario", default="robot-first")
    parser.add_argument("--policy", default="coded")
    parser.add_argument("--round", type=int, default=4, help="one-based end of the window")
    parser.add_argument("--explain", action="store_true", help="show exact path votes or bounded feasible ranges and record exclusions")
    args = parser.parse_args()
    try:
        if args.file:
            result = analyze(json.loads(args.file.read_text(), parse_float=Fraction), args.explain)
        else:
            result = replay(trace(args.trace, args.seed, args.scenario, args.policy), args.round, explain=args.explain)
        print(json.dumps(result, default=rational, indent=2, allow_nan=False))
    except (KeyError, ValueError, TypeError, ZeroDivisionError, OSError) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    main()
