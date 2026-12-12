"""Offline timing parser. Run identity comes from the operator, never from a print tag."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import re
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from codec import decode

SOURCES = ("local-kinematics", "official-simulator", "hardware")
MODES = ("baseline", "robot_hold", "route_hold")


def parse(path, source, *, run_id=None, script_sha256=None):
    """Keep a partial or aborted run as a ledger. No causal fit for a failed run."""
    if source not in SOURCES:
        raise ValueError("unknown source")
    content = Path(path).read_bytes()
    if source == "hardware":
        if not run_id or not run_id.strip() or not re.fullmatch("[a-f0-9]{64}", script_sha256 or ""):
            raise ValueError("hardware requires a portal run ID and SHA-256 of the submitted script")
        if any(p.read_bytes() == content for p in HERE.glob("local_*.log")):
            raise ValueError("a local harness log cannot be hardware evidence")
        if b"Your simulation took approximately" in content:
            raise ValueError("a simulator log cannot be hardware evidence")
    rows = []
    for line in content.decode("utf-8").splitlines():
        if not line.startswith("CF "):
            continue
        _, mode, *fields = line.split()
        batch, i, j, elapsed, hold, duration, abort = map(int, fields)
        if (batch, i) != divmod(len(rows), 3) or j != (i + batch) % 3 or batch >= 6:
            raise ValueError("unexpected, missing or duplicate job")
        if mode not in MODES or (rows and rows[-1]["mode"] != mode):
            raise ValueError("invalid condition")
        if not 1 <= duration <= 421 or abort not in (0, 1):
            raise ValueError("invalid batch clock or abort flag")
        if i and (duration, bool(abort)) != (rows[-1]["batch_ticks"], rows[-1]["abort"]):
            raise ValueError("jobs in a batch must share a clock and abort state")
        if not i and batch and any(r["failed"] or r["abort"] for r in rows[-3:]):
            raise ValueError("cannot continue a failed batch")
        requested = 45 * int((mode == "robot_hold" and i == 0) or
                             (mode == "route_hold" and j == 0))
        if hold != min(duration-1, requested) or not (elapsed == -1 or hold <= elapsed < duration):
            raise ValueError("invalid timing ledger")
        if elapsed < 0 and not abort and duration != 421:
            raise ValueError("missing completion without timeout or abort")
        rows.append(dict(mode=mode, batch=batch, i=i, j=j, total_ticks=elapsed,
                         imposed_ticks=hold, batch_ticks=duration, failed=elapsed == -1,
                         abort=bool(abort)))
        if i == 2 and not abort and all(not r["failed"] for r in rows[-3:]):
            if max(r["total_ticks"] for r in rows[-3:]) != duration - 1:
                raise ValueError("batch did not end at the last return")
    if not rows or len(rows) % 3:
        raise ValueError("missing or incomplete batch log")
    failures = sum(r["failed"] for r in rows)
    aborted = any(r["abort"] for r in rows)
    status = "aborted" if aborted else "timeout" if failures else "incomplete" if len(rows) < 18 else "complete"
    return dict(source=source, run_id=run_id, script_sha256=script_sha256,
                log_sha256=sha256(content).hexdigest(), status=status, records=rows,
                failed_jobs=failures, unlogged_jobs=18-len(rows),
                elapsed_batch_ticks=sum(r["batch_ticks"] for r in rows[::3]),
                requested_wait_ticks=sum(r["imposed_ticks"] for r in rows))


def analyze(path, source, radius, *, run_id=None, script_sha256=None, allow_partial=False):
    result = parse(path, source, run_id=run_id, script_sha256=script_sha256)
    if result["status"] != "complete":
        if not allow_partial:
            raise ValueError("incomplete or aborted run, use parse() to retain its ledger")
        return result
    def fit(adjust):
        return decode(3, 3, [(r["i"], r["j"], r["total_ticks"]-adjust*r["imposed_ticks"])
                            for r in result["records"]], 1, radius)
    result.update(raw=fit(0), hold_removed=fit(1))
    return result


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("log")
    cli.add_argument("--source", required=True, choices=SOURCES)
    cli.add_argument("--radius", type=int, required=True, help="independent calibration bound in ticks")
    cli.add_argument("--run-id")
    cli.add_argument("--script-sha256")
    args = cli.parse_args()
    try:
        result = analyze(args.log, args.source, args.radius, run_id=args.run_id,
                         script_sha256=args.script_sha256, allow_partial=True)
    except (OSError, ValueError) as error:
        cli.error(str(error))
    print(json.dumps(result, indent=2))
    if result["status"] != "complete":
        sys.exit(1)
