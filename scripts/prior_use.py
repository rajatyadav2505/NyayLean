"""Search attributed passages in a bounded, hand-reviewed Supreme Court sample."""
import argparse
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PASSAGES = ROOT / "data/prior_use/passages.json"
RULES = ROOT / "data/arguments/rules.json"


def words(value):
    return set(re.findall(r"[a-z0-9]+", value.lower()))


def load():
    data = json.loads(PASSAGES.read_text())
    rules = json.loads(RULES.read_text())["rules"]
    ids = set()
    for row in data["records"]:
        if row["id"] in ids or row["caseId"] not in data["cases"]:
            raise ValueError(f"Invalid record identity: {row['id']}")
        ids.add(row["id"])
        if set(row["rules"]) - rules.keys():
            raise ValueError(f"Unknown mapped rule: {row['id']}")
        if row["kind"] == "holding":
            assert row["position"] == "court only"
        elif row["kind"] == "submission":
            assert row["position"] in {"supports", "opposes", "issue only"}
        else:
            raise ValueError(f"Unknown kind: {row['kind']}")
    return data, rules


def search(data, rule="", terms=""):
    required = words(terms)
    found = {"submissions": [], "courtPassages": []}
    for row in data["records"]:
        case = data["cases"][row["caseId"]]
        text = " ".join([case["case"], case["citation"], row["side"], row["text"], row["terms"]])
        if rule and rule not in row["rules"] or not required.issubset(words(text)):
            continue
        key = "submissions" if row["kind"] == "submission" else "courtPassages"
        found[key].append({**row, "source": case})
    return found


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--rule", help="Exact argument rule ID (default: all)")
    parser.add_argument("--terms", default="", help="Require all words in the annotated argument or source")
    args = parser.parse_args()
    data, rules = load()
    if args.rule and args.rule not in rules:
        parser.error("Unknown argument rule: " + args.rule)
    found = search(data, args.rule, args.terms)
    if not found["submissions"]:
        status = "No attributed match in this sample"
    elif args.rule and not any(r["position"] == "supports" for r in found["submissions"]):
        status = "Only opposing submissions matched this candidate"
    else:
        status = "Attributed submissions found"
    print(json.dumps({"asOf": data["asOf"], "reviewedInstruments": len(data["cases"]),
                      "reviewedPassages": len(data["records"]), "status": status,
                      "coverage": "Historical use outside the reviewed passages is unknown.", **found},
                     ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
