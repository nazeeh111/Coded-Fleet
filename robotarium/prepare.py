"""Prepare the three standalone scripts and run each against a pinned RPS checkout.

No network or hardware submission. Raw logs go under ignored project storage.
"""
import argparse
from hashlib import sha1, sha256
from importlib import metadata
import json
import os
from pathlib import Path
import subprocess
import sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
MODES = ("baseline", "robot_hold", "route_hold")
PIN = json.loads((HERE / "upstream.json").read_text())


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def check_source(checkout):
    for name, blob in PIN["git_blobs"].items():
        b = (checkout / name).read_bytes()
        if sha1(b"blob %d\0" % len(b) + b).hexdigest() != blob:
            raise ValueError(f"source differs from pinned GitHub revision in {name}")


def prepare(out):
    out.mkdir(parents=True, exist_ok=True)
    original = (HERE / "crossover.py").read_text()
    if original.count("MODE = 'baseline'") != 1:
        raise ValueError("expected a single condition selector")
    scripts = {}
    for mode in MODES:
        content = original.replace("MODE = 'baseline'", f"MODE = '{mode}'")
        script = out / (mode + ".py")
        compile(content, script.name, "exec")
        script.write_text(content)
        scripts[mode] = script
    (out / "SHA256SUMS").write_text("".join(f"{digest(p)}  {p.name}\n" for p in scripts.values()))
    return scripts


def simulate(checkout, out, scripts):
    from analyze import analyze
    check_source(checkout)
    env = dict(os.environ, PYTHONPATH=str(checkout.resolve()), MPLBACKEND="Agg",
               MPL_IGNORE_SYSTEM_FONTS="1", VECLIB_MAXIMUM_THREADS="1",
               MPLCONFIGDIR=str(ROOT / "work" / "matplotlib"))
    versions = {k: metadata.version(k) for k in ("numpy", "matplotlib", "cvxopt")}
    summary = {"source": "official-simulator", "revision": PIN["revision"],
               "python": sys.version.split()[0], "packages": versions, "conditions": []}
    for mode, script in scripts.items():
        process = subprocess.run([sys.executable, "-W", "default", str(script)], cwd=out,
                                 env=env, text=True, capture_output=True)
        log = out / (mode + ".log")
        log.write_text(process.stdout)
        (out / (mode + ".stderr")).write_text(process.stderr)
        if (process.returncode != 0 or "No errors or warnings in your simulation!" not in process.stdout
                or process.stderr.strip() or "WARNING" in process.stdout.upper().replace(
                    "NO ERRORS OR WARNINGS IN YOUR SIMULATION!", "")):
            raise RuntimeError(f"inspect {log.name} and {mode}.stderr before using this script")
        # A zero radius below is a diagnostic only. It does not calibrate hardware noise.
        result = analyze(log, "official-simulator", 0)
        rows = result["records"]
        if rows[0]["mode"] != mode:
            raise ValueError("condition and file mismatch")
        summary["conditions"].append(dict(
            mode=mode, script_sha256=digest(script), log_sha256=digest(log), jobs=len(rows),
            controller_ticks=sum(r["batch_ticks"] for r in rows[::3]),
            commanded_hold_ticks=sum(r["imposed_ticks"] for r in rows),
            raw_ticks=[r["total_ticks"] for r in rows], cut=result["raw"]["cut"]))
        print(mode, summary["conditions"][-1], flush=True)
    (out / "simulator.json").write_text(json.dumps(summary, indent=2) + "\n")
    return summary


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--simulator", type=Path, help="root of the pinned official simulator checkout")
    args = cli.parse_args()
    out = ROOT / "work" / "robotarium" / ("checked" if args.simulator else "prepared")
    scripts = prepare(out)
    print((out / "SHA256SUMS").read_text(), end="")
    if args.simulator:
        simulate(args.simulator.resolve(), out, scripts)
    else:
        print("Prepared only. No official simulation or physical submission.")


if __name__ == "__main__":
    main()
