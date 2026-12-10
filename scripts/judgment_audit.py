"""Attach checked Lean results to attributed legal propositions and book references."""
import json
import subprocess
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data" / "interpretation"


def read_register(filename):
    return json.loads((DATA / filename).read_text(encoding="utf-8"))


def lean_result(script):
    result = subprocess.run(["lake", "env", "lean", "--run", "scripts/" + script],
                            cwd=ROOT, capture_output=True, text=True)
    if result.returncode:
        raise RuntimeError(f"{script} failed\n{result.stdout}{result.stderr}")
    return json.loads(result.stdout)


def by_id(rows):
    items = {row["id"]: row for row in rows}
    if len(items) != len(rows) or "" in items:
        raise ValueError("Review register contains duplicate or empty IDs")
    return items


def assemble(book, reviews, reports, canon_examples):
    principles = by_id(book["principles"])
    cases = by_id(reviews["cases"])
    findings = by_id(reviews["findings"])
    labels = reviews["factLabels"]
    if reports is not None and set(reports) != set(findings):
        raise ValueError("The Lean export and the editorial findings have different IDs")
    for principle in principles.values():
        principle["examples"] = []
        printed, scanned = principle["printedPages"], principle["pdfPages"]
        if not printed or len(printed) != len(scanned) or not all(
                0 < p <= book["source"]["pdfPageCount"] for p in scanned):
            raise ValueError("Incomplete Maxwell citation: " + principle["id"])
    for example in canon_examples:
        principles[example["principleId"]]["examples"].append(example)
    if reports is not None and any(not p["examples"] for p in principles.values()):
        raise ValueError("Missing executable interpretation example for a Maxwell principle")

    for case in cases.values():
        case["findings"] = []
    for finding in findings.values():
        if finding["category"] not in {"merit", "error", "issue"} or not finding["attribution"].strip():
            raise ValueError("Unattributed reasoning assessment: " + finding["id"])
        if not finding["principleIds"] or set(finding["principleIds"]) - principles.keys():
            raise ValueError("Invalid interpretive reference: " + finding["id"])
        if finding["conclusion"] in finding["requires"]:
            raise ValueError("Conclusion assumed as a premise: " + finding["id"])
        scenario_ids = by_id(finding["scenarios"])
        fact_ids = {finding["conclusion"], *finding["requires"]}
        for scenario in scenario_ids.values():
            for field in ("established", "denied", "disputed"):
                fact_ids.update(scenario[field])
        if fact_ids - labels.keys():
            raise ValueError("Missing fact label in " + finding["id"])
        proof = reports[finding["id"]] if reports is not None else {
            "status": "notRun", "supporting": [], "witnesses": [], "missing": []}
        cited = {*proof["supporting"], *proof["witnesses"], *(m["scenario"] for m in proof["missing"])}
        if cited - scenario_ids.keys():
            raise ValueError("Unknown scenario in the Lean export: " + finding["id"])
        if proof["status"] == "counterexample" and not proof["witnesses"]:
            raise ValueError("Missing counterexample witness: " + finding["id"])
        if proof["status"] == "supportedInScope" and not proof["supporting"]:
            raise ValueError("No applicable supporting scenario: " + finding["id"])
        finding["proof"] = proof
        cases[finding["caseId"]]["findings"].append(finding)
    return {"book": book["source"], "principles": list(principles.values()),
            "factLabels": labels, "cases": list(cases.values())}


def build(preview=False):
    return assemble(read_register("maxwell-principles.json"), read_register("reviews.json"),
                    None if preview else lean_result("export_judgment_arguments.lean"),
                    [] if preview else lean_result("export_canons.lean"))
