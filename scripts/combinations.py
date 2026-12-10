#!/usr/bin/env python3
"""Build same-topic conjunctions and check the browser catalogue against Lean."""
import argparse
import itertools
import json
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUTPUT = ROOT / "web/combinations.json"


def enumerate_groups(spec, paths):
    topics = {}
    for ground, rule in spec["rules"].items():
        if rule["kind"] == "Direct application":
            topics.setdefault(rule["topic"], []).append(ground)
    result = {}
    for topic, direct in topics.items():
        groups = []
        for size in range(2, len(direct) + 1):
            for subset in itertools.combinations(direct, size):
                routes = itertools.product(*(paths[ground] for ground in subset))
                groups.append({"grounds": list(subset), "routes": [list(choice) for choice in routes]})
        result[topic] = groups
    return result


def ordered(data):
    # Ground and derivation order within a conjunction matters. Group list order
    # is presentation-only: Python groups by size and Lean recursively selects.
    return {topic: sorted(groups, key=lambda group: group["grounds"]) for topic, groups in data.items()}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--write", action="store_true")
    parser.add_argument("--verify-lean", action="store_true")
    args = parser.parse_args()
    spec = json.loads((ROOT / "data/arguments/rules.json").read_text())
    paths = json.loads((ROOT / "web/paths.json").read_text())
    data = enumerate_groups(spec, paths)
    payload = json.dumps(data, ensure_ascii=False, separators=(",", ":")) + "\n"
    if args.write:
        OUTPUT.write_text(payload)
    elif not OUTPUT.exists() or OUTPUT.read_text() != payload:
        raise SystemExit("Stale web/combinations.json. Run scripts/combinations.py --write.")
    if args.verify_lean:
        output = subprocess.run(["lake", "env", "lean", "--run", "scripts/export_combinations.lean"],
                                cwd=ROOT, text=True, capture_output=True)
        if output.returncode:
            raise SystemExit(output.stdout + output.stderr)
        if ordered(json.loads(output.stdout)) != ordered(data):
            raise SystemExit("Browser conjunctions differ from the Lean enumeration.")
    groups = [group for topic in data.values() for group in topic]
    print(f"{len(groups)} same-topic conjunctions; {sum(len(group['routes']) for group in groups)} joint routes")


if __name__ == "__main__":
    main()
