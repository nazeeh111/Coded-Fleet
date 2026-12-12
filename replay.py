"""Build a portable replay and re-decode the visible observations while bundling."""
import argparse
import gzip
import json
from pathlib import Path

from diagnose import replay


def samples(archive, seed):
    examples = []
    with gzip.open(archive, "rt", encoding="utf-8") as f:
        for line in f:
            data = json.loads(line)
            if data["layout"]["seed"] != seed:
                continue
            if data["source"] != "synthetic":
                raise ValueError("only simulator traces belong in this viewer")
            for end, row in enumerate(data["rounds"], 1):
                decoded = replay(data, end)
                if data["policy"] != "oracle":
                    if any(decoded[k] != v for k, v in row["diagnosis"].items()):
                        raise ValueError(f"record replay mismatch at round {end}")
                row["decoded"] = decoded
            examples.append(data)
    if len(examples) != 14:
        raise ValueError("expected six policies in both directions and two model controls")
    return examples


def build(seed=1000):
    data = samples("results/traces.jsonl.gz", seed)
    payload = json.dumps(data, separators=(",", ":"), allow_nan=False).replace("<", "\\u003c")
    template = Path("viewer.html").read_text()
    if template.count("/*DATA*/[]") != 1:
        raise ValueError("missing replay placeholder")
    dest = Path("output/replay.html")
    dest.parent.mkdir(exist_ok=True)
    dest.write_text(template.replace("/*DATA*/[]", payload))
    print("Built", dest, "from", len(data), "verified simulated runs on layout", seed)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--seed", type=int, choices=range(1000, 1040), default=1000)
    build(cli.parse_args().seed)
