#!/usr/bin/env python3
"""Discover topics, evaluate a modeled case, or check a caller-supplied inference."""
import argparse
import json
import re
import subprocess
import sys
from datetime import date
from pathlib import Path

from agent_case import case_annotations, validate_case
from agent_topics import THEOREMS, checked_paths, published_links
from engine import SPEC
from prior_use import PASSAGES

ROOT = Path(__file__).resolve().parents[1]
VERSION = "1.0"
PRIOR_SCOPE = "Only mapped, attributed passages in data/prior_use/passages.json were searched. Reuse elsewhere is unknown."


class AgentError(Exception):
    def __init__(self, code, message):
        super().__init__(message)
        self.code = code


def require(ok, message, code="invalid_request"):
    if not ok:
        raise AgentError(code, message)


def check_keys(obj, required, optional=()):
    require(isinstance(obj, dict), "Expected a JSON object.")
    missing = sorted(set(required) - obj.keys())
    extra = sorted(obj.keys() - set(required) - set(optional))
    require(not missing, "Missing fields: " + ", ".join(missing))
    require(not extra, "Unknown fields: " + ", ".join(extra))


def duplicate_guard(pairs):
    out = {}
    for key, value in pairs:
        require(key not in out, "Duplicate field: " + key)
        out[key] = value
    return out


def read_json_request(data):
    def invalid_constant(name):
        raise AgentError("invalid_request", "Invalid JSON number: " + name)
    try:
        return json.loads(data, object_pairs_hook=duplicate_guard, parse_constant=invalid_constant)
    except (ValueError, RecursionError) as exc:
        raise AgentError("invalid_request", "Request is not valid JSON.") from exc


def text_ok(value, limit):
    return isinstance(value, str) and value.strip() and len(value) <= limit


def validate_context(obj):
    fields = {"court", "jurisdiction", "stage", "reliefSought", "opposingPosition"}
    check_keys(obj, set(), fields | {"relevantDates"})
    for field in fields & obj.keys():
        require(text_ok(obj[field], 2000), "Invalid caseContext field: " + field)
    dates = obj.get("relevantDates", [])
    require(isinstance(dates, list), "relevantDates must be a list.")
    for event in dates:
        check_keys(event, {"event", "date"})
        require(text_ok(event["event"], 256), "Invalid event label.")
        d = event["date"]
        require(isinstance(d, str) and re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}", d),
                "Each event date must be YYYY-MM-DD.")
        try:
            date.fromisoformat(d)
        except ValueError:
            raise AgentError("invalid_request", "Event date is not a valid calendar date.") from None


def validate_facts(raw, vocabulary):
    require(isinstance(raw, dict), "facts must be an object keyed by fact ID.")
    extra = sorted(raw.keys() - vocabulary.keys())
    require(not extra, "Unknown facts in this topic: " + ", ".join(extra))
    states = {}
    for key in vocabulary:
        entry = raw.get(key, {"value": None})
        check_keys(entry, {"value"}, {"evidence"})
        value = entry["value"]
        require(type(value) is bool or value is None, "Use true, false or null for " + key)
        evidence = entry.get("evidence", [])
        require(isinstance(evidence, list) and all(text_ok(x, 512) for x in evidence),
                "Invalid evidence reference for " + key)
        require(len(evidence) == len(set(evidence)), "Duplicate evidence reference for " + key)
        basis = "unknown" if value is None else "referenced" if evidence else "reported"
        states[key] = {"value": value, "evidence": evidence, "basis": basis}
    return states


def metadata(mode):
    return {"mode": mode, "model": "NyayLean.Arguments and NyayLean.Combinations", "theorems": THEOREMS,
            "scope": "Results are conditional on the encoded legal interpretations, the topic and the "
                     "supplied facts. The engine does not authenticate evidence, determine a legal outcome "
                     "or establish that relief can be joined."}


def status(paths):
    kinds = {p["status"] for p in paths}
    for kind in ("supported", "conditional", "contradicted"):
        if kind in kinds:
            return kind
    raise AgentError("engine_inconsistent", "Candidate has no enumerated derivation.")


def minimum_changes(paths):
    """Subset-minimal premise sets across routes. False facts remain labelled as such."""
    gaps = {frozenset((kind, fact) for kind in ("unknown", "contradicted") for fact in p[kind]) for p in paths}
    minimal = [g for g in gaps if not any(h < g for h in gaps)]
    return [{k: sorted(f for kind, f in g if kind == k) for k in ("unknown", "contradicted")}
            for g in sorted(minimal, key=lambda g: (len(g), sorted(g)))]


def route(tokens, states, joint=False):
    sequence = [t for p in tokens for t in p] if joint else tokens
    facts = list(dict.fromkeys(t[2:] for t in sequence if t.startswith("f:")))
    missing = [f for f in facts if states[f]["value"] is None]
    denied = [f for f in facts if states[f]["value"] is False]
    return {"tokens": tokens, "status": "contradicted" if denied else "conditional" if missing else "supported",
            "unknown": missing, "contradicted": denied}


def enumeration(spec, selected, topic, facts):
    try:
        rule_paths, joint_paths = checked_paths(spec)
    except ValueError as error:
        raise AgentError("engine_inconsistent", str(error)) from error
    return {"rules": {i: [route(p, facts) for p in rule_paths[i]] for i in selected},
            "joints": [{"grounds": g["grounds"], "paths": [route(ps, facts, True) for ps in g["routes"]]}
                       for g in joint_paths.get(topic, [])]}


def live_query(selected, direct, facts):
    query = {"knownTrue": [k for k, v in facts.items() if v["value"] is True],
             "knownFalse": [k for k, v in facts.items() if v["value"] is False],
             "selected": selected, "direct": direct}
    try:
        run = subprocess.run(["lake", "env", "lean", "--run", "scripts/agent_query.lean"], cwd=ROOT,
                             input=json.dumps(query) + "\n", text=True, capture_output=True, timeout=120)
    except (OSError, subprocess.TimeoutExpired) as exc:
        raise AgentError("engine_unavailable", "Live Lean unavailable: " + str(exc) +
                         ". Build with lake build, or explicitly select --engine snapshot.") from exc
    require(run.returncode == 0, "Lean evaluator failed: " + (run.stdout + run.stderr).strip()[-2000:],
            "engine_unavailable")
    try:
        return json.loads(run.stdout)
    except ValueError as exc:
        raise AgentError("engine_inconsistent", "Lean did not return valid JSON.") from exc


def ordered(result):
    return {"rules": result["rules"], "joints": sorted(result["joints"], key=lambda g: g["grounds"])}


def prior_use(rule_id, corpus):
    support, opposition, court, references = [], [], [], {}
    for row in corpus["records"]:
        if rule_id not in row["rules"]:
            continue
        if row["kind"] == "holding":
            court.append(row["id"])
        elif row["position"] == "supports":
            support.append(row["id"])
        elif row["position"] == "opposes":
            opposition.append(row["id"])
        else:
            continue
        case = corpus["cases"][row["caseId"]]
        ref = {k: case[k] for k in ("case", "citation", "date", "url")}
        ref.update(side=row["side"], pinpoint=row["pinpoint"], argument=row["text"],
                   treatment=row["treatment"], treatmentPinpoint=row["treatmentPinpoint"])
        references[row["id"]] = ref
    if rule_id is None:
        classification = "joint_history_unverified"
    elif support:
        classification = "support_in_sample"
    elif opposition:
        classification = "opposition_only_in_sample"
    else:
        classification = "no_attributed_match_in_sample"
    return {"scope": PRIOR_SCOPE, "classification": classification, "support": support, "opposition": opposition,
            "court": court, "references": references}


def candidate(identifier, grounds, paths, spec, corpus, joint=False):
    definitions = spec["rules"]
    deps = []
    for p in paths:
        for chain in p["tokens"] if joint else [p["tokens"]]:
            deps.extend(t[2:] for t in chain if t.startswith("r:"))
    citations = [{"rule": k, "source": definitions[k]["source"], "pinpoint": definitions[k]["pinpoint"]}
                 for k in dict.fromkeys(deps)]
    result = {"id": identifier, "title": " + ".join(definitions[k]["title"] for k in grounds),
              "hypothesis": joint or definitions[grounds[0]]["kind"] == "Combined submission",
              "status": status(paths), "paths": paths, "minimumChanges": minimum_changes(paths),
              "sourceIds": list(dict.fromkeys(c["source"] for c in citations)), "citations": citations,
              "evidenceNeeded": list(dict.fromkeys(definitions[k]["evidence"] for k in grounds)),
              "counterargument": list(dict.fromkeys(definitions[k]["counter"] for k in grounds)),
              "priorUse": prior_use(None if joint else identifier, corpus)}
    if joint:
        result["grounds"] = grounds
    return result


def analysis(rules, joints):
    supported, unresolved, contradicted = [], [], []
    for item in rules:
        reference = {"id": item["id"], "title": item["title"]}
        if item["status"] == "supported":
            supported.append(reference)
        elif item["status"] == "conditional":
            feasible = [path for path in item["paths"] if not path["contradicted"]]
            unresolved.append({**reference, "minimumMissing": [g["unknown"] for g in minimum_changes(feasible)]})
        else:
            contradicted.append({**reference, "minimumChanges": item["minimumChanges"]})
    joint_count = sum(j["status"] == "supported" for j in joints)
    summary = (f"{len(supported)} of {len(rules)} encoded requests have a complete path on the supplied facts. "
               f"{len(unresolved)} need additional facts. Supplied facts block every path for {len(contradicted)}. "
               f"{joint_count} joint candidates have complete factual paths.")
    return {"summary": summary, "supportedRuleCount": len(supported), "supportedJointCount": joint_count,
            "supportedRequests": supported, "unresolved": unresolved, "contradicted": contradicted}


def submitted_inference(request, mode):
    check_keys(request, {"schemaVersion", "operation", "atoms", "legalPremises", "facts", "conclusion"})
    atoms = request["atoms"]
    require(isinstance(atoms, dict) and 1 <= len(atoms) <= 10, "Declare between one and ten atoms.")
    for key, label in atoms.items():
        require(re.fullmatch(r"[A-Za-z][A-Za-z0-9_]{0,47}", key) and text_ok(label, 512),
                "Invalid atom identifier or description: " + key)
    premises = request["legalPremises"]
    require(isinstance(premises, list) and 1 <= len(premises) <= 16, "Supply 1–16 cited legal premises.")
    nodes = 0

    def expression(node, depth=1):
        nonlocal nodes
        nodes += 1
        require(depth <= 24 and nodes <= 256, "Expressions exceed depth 24 or the 256-node budget.")
        require(isinstance(node, dict) and len(node) == 1, "Each expression needs exactly one operator.")
        operator, argument = next(iter(node.items()))
        if operator == "atom":
            require(isinstance(argument, str) and argument in atoms, "Expression uses an undeclared atom.")
        elif operator == "not":
            expression(argument, depth + 1)
        else:
            require(operator in ("and", "or", "implies") and isinstance(argument, list) and len(argument) == 2,
                    "Use a declared atom, not, or a two-operand and, or or implies expression.")
            for operand in argument:
                expression(operand, depth + 1)

    constraints = []
    for premise in premises:
        check_keys(premise, {"expression", "source", "pinpoint"})
        require(text_ok(premise["source"], 512) and text_ok(premise["pinpoint"], 256),
                "Each legal premise requires a citation and specific pinpoint.")
        expression(premise["expression"])
        constraints.append(premise["expression"])
    expression(request["conclusion"])
    states = validate_facts(request["facts"], atoms)
    for key, state in states.items():
        require(len(state["evidence"]) <= 8, "Use at most eight evidence references for " + key)
        if state["value"] is not None:
            require(state["evidence"], "A known factual assignment requires an evidence reference for " + key)
            atom = {"atom": key}
            constraints.append(atom if state["value"] else {"not": atom})

    from inference_logic import InferenceMismatch, check_inference
    try:
        verdict = check_inference(list(atoms), constraints, request["conclusion"], mode=mode)
    except InferenceMismatch as exc:
        raise AgentError("engine_inconsistent", str(exc)) from exc
    except RuntimeError as exc:
        raise AgentError("engine_unavailable", str(exc)) from exc
    except ValueError as exc:
        raise AgentError("invalid_request", str(exc)) from exc
    return {**request, "ok": True, **verdict, "legalSourceStatus": "caller_cited_unverified",
            "legalAcceptance": "unresolved", "priorUse": "unresolved",
            "engine": {"mode": "live-lean" if mode == "live" else "verified-enumeration",
                       "model": "NyayLean.Reasoning", "valuations": 2 ** len(atoms)}}


def handle(request, mode="live"):
    require(isinstance(request, dict), "Request must be an object.")
    require(request.get("schemaVersion") == VERSION, "Supported schemaVersion is 1.0.")
    op = request.get("operation")
    if op == "checkInference":
        return submitted_inference(request, mode)
    require(op in ("discover", "evaluate"), "operation must be discover, evaluate or checkInference.")
    spec = json.loads(SPEC.read_text())
    base = {"schemaVersion": VERSION, "ok": True, "operation": op}
    if op == "discover":
        check_keys(request, {"schemaVersion", "operation"})
        topics = {t: {**entry, "rules": [i for i, r in spec["rules"].items() if r["topic"] == t]}
                  for t, entry in spec["topics"].items()}
        return {**base, "engine": metadata("registry"), "topics": topics,
                "publishedData": published_links(topics)}
    check_keys(request, {"schemaVersion", "operation", "topic", "facts"}, {"caseId", "caseContext", "case"})
    topic = request["topic"]
    require(isinstance(topic, str) and topic in spec["topics"], "Unknown topic ID.")
    if "caseId" in request:
        require(text_ok(request["caseId"], 256), "Invalid caseId.")
        base["caseId"] = request["caseId"]
    if "caseContext" in request:
        validate_context(request["caseContext"])
        base["caseContext"] = request["caseContext"]
        base["caseContextUse"] = "Supplied context is echoed. Only registered fact assignments affect derivability."
    facts = validate_facts(request["facts"], spec["topics"][topic]["facts"])
    if "case" in request:
        try:
            validate_case(request["case"], spec["topics"][topic]["facts"])
        except ValueError as error:
            raise AgentError("invalid_request", str(error)) from error
        base.update(case_annotations(request["case"], facts))
    selected = [i for i, r in spec["rules"].items() if r["topic"] == topic]
    direct = [i for i in selected if spec["rules"][i]["kind"] == "Direct application"]
    result = enumeration(spec, selected, topic, facts)
    if mode == "live":
        live = live_query(selected, direct, facts)
        require(ordered(live) == ordered(result), "Live Lean and independently expanded derivations differ.",
                "engine_inconsistent")
        result = live
    corpus = json.loads(PASSAGES.read_text())
    rules = [candidate(i, [i], result["rules"][i], spec, corpus) for i in selected]
    joints = [candidate("+".join(g["grounds"]), g["grounds"], g["paths"], spec, corpus, joint=True)
              for g in sorted(result["joints"], key=lambda g: (len(g["grounds"]), g["grounds"]))]
    used = {s for item in rules + joints for s in item["sourceIds"]}
    return {**base, "topic": topic, "facts": facts, "rules": rules, "jointArguments": joints,
            "analysis": analysis(rules, joints),
            "sources": {s: spec["sources"][s] for s in sorted(used)},
            "engine": metadata("live-lean" if mode == "live" else "verified-enumeration")}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("request", nargs="?", default="-", help="JSON file or - for standard input")
    parser.add_argument("--engine", choices=["live", "snapshot"], default="live",
                        help="live runs Lean; snapshot uses the pinned, CI-compared finite derivations")
    args = parser.parse_args()
    try:
        try:
            data = sys.stdin.read() if args.request == "-" else Path(args.request).read_text(encoding="utf-8")
        except (OSError, UnicodeError) as exc:
            raise AgentError("input_unavailable", "The supplied request could not be read.") from exc
        result = handle(read_json_request(data), args.engine)
    except (AgentError, OSError) as exc:
        code = exc.code if isinstance(exc, AgentError) else "engine_unavailable"
        result = {"schemaVersion": VERSION, "ok": False, "error": {"code": code, "message": str(exc)}}
    print(json.dumps(result, separators=(",", ":")))
    return 0 if result["ok"] else 2


if __name__ == "__main__":
    sys.exit(main())
