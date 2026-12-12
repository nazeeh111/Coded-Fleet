"""Preserve separate official runs and render an offline replay of recorded poses."""
import argparse
import gzip
import json
import re
from pathlib import Path
import shutil

from analyze import parse
from prepare import HERE, MODES, PIN, ROOT, digest, prepare

EVIDENCE = ROOT / "results" / "robotarium"
WORK = ROOT / "work" / "robotarium"
SUCCESS = "No errors or warnings in your simulation!"


def preserve():
    """Called explicitly, only after all standalone and pose runs succeeded."""
    checked, captured = WORK / "checked", WORK / "capture"
    summary = json.loads((checked / "simulator.json").read_text())
    if summary["revision"] != PIN["revision"] or [c["mode"] for c in summary["conditions"]] != list(MODES):
        raise ValueError("missing or unpinned standalone runs")
    files = [checked / "simulator.json"]
    for item in summary["conditions"]:
        mode = item["mode"]
        blob = captured / (mode + ".json.gz")
        data = json.loads(gzip.decompress(blob.read_bytes()))
        if data["mode"] != mode or data["revision"] != PIN["revision"]:
            raise ValueError("wrong telemetry run")
        if item["script_sha256"] != digest(checked / (mode + ".py")):
            raise ValueError("changed standalone script")
        for folder, checksum in [(checked, item["log_sha256"]), (captured, data["capture_log_sha256"])]:
            path = folder / (mode + ".log")
            text = path.read_text()
            if SUCCESS not in text or digest(path) != checksum:
                raise ValueError("missing or changed simulator diagnostics")
            if re.search(r"/(?:Users|home)/[^/]+|@|Traceback|Warning:", text):
                raise ValueError("inspect the log before archiving")
            parsed = parse(path, "official-simulator")
            if parsed["status"] != "complete":
                raise ValueError("failed run")
        if data["controller_sha256"] != digest(HERE / "crossover.py"):
            raise ValueError("changed controller")
        files.extend([blob, checked / (mode + ".log"), captured / (mode + ".log")])
    EVIDENCE.mkdir(exist_ok=True)
    for path in files:
        dest = path.name if path.suffix != ".log" else path.stem + "-" + path.parent.name + ".txt"
        shutil.copyfile(path, EVIDENCE / dest)


def runs():
    """Check controller and run identities, even when rebuilding without RPS."""
    summary = json.loads((EVIDENCE / "simulator.json").read_text())
    if summary["source"] != "official-simulator" or summary["revision"] != PIN["revision"]:
        raise ValueError("expected the specified official simulator")
    scripts = prepare(WORK / "prepared")
    if [item["mode"] for item in summary["conditions"]] != list(MODES):
        raise ValueError("missing conditions")
    for item in summary["conditions"]:
        mode = item["mode"]
        data = json.loads(gzip.decompress((EVIDENCE / (mode + ".json.gz")).read_bytes()))
        if (data["source"], data["revision"], data["mode"]) != ("official-simulator", PIN["revision"], mode):
            raise ValueError("unattributed capture")
        if digest(scripts[mode]) != item["script_sha256"] or digest(HERE / "crossover.py") != data["controller_sha256"]:
            raise ValueError("script mismatch")
        for group, sha in (("checked", item["log_sha256"]), ("capture", data["capture_log_sha256"])):
            log = EVIDENCE / f"{mode}-{group}.txt"
            if sha != digest(log) or SUCCESS not in log.read_text():
                raise ValueError("log mismatch")
            d = parse(log, "official-simulator")
            if d["status"] != "complete" or d["records"][0]["mode"] != mode:
                raise ValueError("run incomplete")
            if group == "checked":
                if (item["raw_ticks"] != [r["total_ticks"] for r in d["records"]]
                        or item["controller_ticks"] != d["elapsed_batch_ticks"]
                        or item["commanded_hold_ticks"] != d["requested_wait_ticks"]):
                    raise ValueError("standalone ledger mismatch")
            else:
                if len(data["poses"]) != d["elapsed_batch_ticks"] or len(data["records"]) != 18:
                    raise ValueError("capture clock mismatch")
                for r, supplied in zip(d["records"], data["records"]):
                    if any(r[k] != v for k, v in supplied.items()):
                        raise ValueError("capture ledger mismatch")
        yield data


def build():
    examples = list(runs())
    for case in examples:
        # Preserve the original coordinates at full precision in the archive.
        case["poses"] = [[[round(x, 6) for x in p] for p in frame] for frame in case["poses"]]
    text = (HERE / "poses.html").read_text()
    if text.count("/*POSES*/[]") != 1:
        raise ValueError("missing viewer placeholder")
    body = json.dumps(examples, separators=(",", ":"), allow_nan=False).replace("<", "\\u003c")
    out = ROOT / "output" / "robotarium.html"
    out.parent.mkdir(exist_ok=True)
    out.write_text(text.replace("/*POSES*/[]", body))
    print(out.name, sum(len(case["poses"]) for case in examples), "pre-step poses of the fleet")


if __name__ == "__main__":
    args = argparse.ArgumentParser(description=__doc__)
    args.add_argument("--preserve", action="store_true", help="archive verified runs from work/")
    if args.parse_args().preserve:
        preserve()
    build()
