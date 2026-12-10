"""Publish self-contained reference files for assistants that can read public URLs."""
import hashlib
import json
from pathlib import Path

from combinations import OUTPUT, enumerate_groups
from engine import MODEL, PATHS, SPEC, compile_rules

ROOT = Path(__file__).resolve().parents[1]
PUBLIC = "https://raw.githubusercontent.com/rajatyadav2505/NyayLean/gh-pages/"
TOPICS = PUBLIC + "web/agent-topics/"
THEOREMS = ["NyayLean.Arguments.supported_iff_enumerated", "NyayLean.Combinations.all_hold_iff_joint_route"]
GUIDE = {
    "premises": "Read the complete fact statement. Mark it true, false, or unknown in your private working record. A disputed assertion or missing document alone leaves it unknown.",
    "tokens": "An f: token is a required fact. An r: token points to the rule that supplies the interpretive step and its source. Use that rule’s pinpoint.",
    "path": "A path is contradicted when any required fact is false. It is supported when every required fact is true. Otherwise it is conditional.",
    "rule": "An individual rule is supported if any path is supported, conditional if at least one path is conditional and none is supported, and contradicted when every path is contradicted.",
    "joint": "Each joint route contains one path per ground. Apply the same fact test to all its paths together, then compare alternative joint routes. Check separately whether the remedies can be joined.",
    "report": "Label your assessment a manual reading of published paths. Identify the route, decisive fact assumptions, missing evidence, contrary argument and authority. Keep those assumptions out of public URLs.",
}


def published_links(topics):
    return {"rules": PUBLIC + "data/arguments/rules.json",
            "paths": PUBLIC + "web/paths.json",
            "jointPaths": PUBLIC + "web/combinations.json",
            "topicIndex": TOPICS + "index.json",
            "topics": {topic: TOPICS + topic + ".json" for topic in topics}}


def checked_paths(spec):
    """Check the same generated artifacts that CI compares to the pinned Lean exporters."""
    model, derived = compile_rules(spec)
    paths = json.loads(PATHS.read_text(encoding="utf-8"))
    joints = json.loads(OUTPUT.read_text(encoding="utf-8"))
    if MODEL.read_text(encoding="utf-8") != model or paths != derived:
        raise ValueError("Generated Lean model or path snapshot is stale.")
    if joints != enumerate_groups(spec, paths):
        raise ValueError("Joint route snapshot is stale.")
    return paths, joints


def write_topics(directory):
    spec = json.loads(SPEC.read_text(encoding="utf-8"))
    paths, joints = checked_paths(spec)
    links = published_links(spec["topics"])
    provenance = {"mode": "published-paths",
                  "toolchain": (ROOT / "lean-toolchain").read_text(encoding="utf-8").strip(),
                  "individualTheorem": THEOREMS[0], "jointTheorem": THEOREMS[1],
                  "snapshotSha256": hashlib.sha256(json.dumps([spec, paths, joints], sort_keys=True,
                                                                separators=(",", ":")).encode()).hexdigest(),
                  "scope": "These are registered alternatives for a finite rulebook. Release CI compares the enumeration with Lean. The files contain no case-specific evaluation."}
    directory.mkdir(parents=True, exist_ok=True)
    index = {"schemaVersion": "1.0", "provenance": provenance, "topics": {}}
    for topic, description in spec["topics"].items():
        rules = {}
        sources = {}
        for rule_id, rule in spec["rules"].items():
            if rule["topic"] != topic:
                continue
            source_id = rule["source"]
            sources[source_id] = spec["sources"][source_id]
            rules[rule_id] = {"title": rule["title"], "kind": rule["kind"], "paths": paths[rule_id],
                              "sourceId": source_id, "pinpoint": rule["pinpoint"],
                              "counterargument": rule["counter"], "evidenceNeeded": rule["evidence"]}
        groups = joints.get(topic, [])
        pack = {"schemaVersion": "1.0", "topic": topic, "title": description["title"],
                "facts": description["facts"], "rules": rules, "sources": sources,
                "jointArguments": groups, "provenance": provenance, "evaluationGuide": GUIDE}
        (directory / (topic + ".json")).write_text(json.dumps(pack, ensure_ascii=False, indent=2) + "\n",
                                                   encoding="utf-8")
        index["topics"][topic] = {"title": description["title"], "url": links["topics"][topic],
                                  "ruleCount": len(rules), "jointCount": len(groups)}
    (directory / "index.json").write_text(json.dumps(index, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

