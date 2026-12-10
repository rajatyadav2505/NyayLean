"""Validate optional local case materials without assigning legal truth to an assertion."""
import re
from datetime import date

ASSERTION_STATUSES = ("evidenced", "alleged", "denied", "disputed", "unknown")


def fields(value, location, required, optional=()):
    if not isinstance(value, dict):
        raise ValueError(f"{location} must be an object.")
    missing = set(required) - value.keys()
    extra = value.keys() - set(required) - set(optional)
    if missing:
        raise ValueError(f"{location} lacks required properties: {', '.join(sorted(missing))}.")
    if extra:
        raise ValueError(f"{location} has unknown properties: {', '.join(sorted(extra))}.")


def nonblank(value, location):
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{location} must be a nonblank string.")


def array(value, location):
    if not isinstance(value, list):
        raise ValueError(f"{location} must be an array.")
    return value


def validate_case(case, vocabulary):
    fields(case, "case", (), ("asOf", "jurisdiction", "posture", "relief", "parties", "sources", "assertions"))
    for key in ("jurisdiction", "posture", "relief"):
        if key in case:
            nonblank(case[key], f"case.{key}")
    if "asOf" in case:
        day = case["asOf"]
        if not isinstance(day, str) or not re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}", day):
            raise ValueError("case.asOf must be a calendar date in YYYY-MM-DD format.")
        try:
            date.fromisoformat(day)
        except ValueError:
            raise ValueError("case.asOf must be a valid calendar date.") from None
    ids = {}
    for group, keys in (("parties", ("id", "role")), ("sources", ("id", "label", "locator"))):
        ids[group] = set()
        for index, row in enumerate(array(case.get(group, []), f"case.{group}")):
            loc = f"case.{group}[{index}]"
            fields(row, loc, keys)
            for key in keys:
                nonblank(row[key], f"{loc}.{key}")
            if row["id"] in ids[group]:
                raise ValueError(f"{loc}.id duplicates {row['id']!r}.")
            ids[group].add(row["id"])

    for index, row in enumerate(array(case.get("assertions", []), "case.assertions")):
        loc = f"case.assertions[{index}]"
        fields(row, loc, ("fact", "statement", "status", "sourceIds"), ("partyId",))
        for key in ("fact", "statement", "status"):
            nonblank(row[key], f"{loc}.{key}")
        if row["fact"] not in vocabulary or row["status"] not in ASSERTION_STATUSES:
            raise ValueError(f"{loc} has an unknown topic fact or assertion status.")
        if "partyId" in row:
            nonblank(row["partyId"], f"{loc}.partyId")
            if row["partyId"] not in ids["parties"]:
                raise ValueError(f"{loc}.partyId is not declared in case.parties.")
        cited = array(row["sourceIds"], f"{loc}.sourceIds")
        for source in cited:
            nonblank(source, f"{loc}.sourceIds")
            if source not in ids["sources"]:
                raise ValueError(f"{loc} cites an undeclared source {source!r}.")
        if len(cited) != len(set(cited)):
            raise ValueError(f"{loc}.sourceIds contains duplicate references.")
        if row["status"] == "evidenced" and not cited:
            raise ValueError(f"{loc} is marked evidenced and needs at least one sourceId.")


def case_annotations(case, facts):
    """Preserve source references; contested accounts never set a modeled fact."""
    statuses = {}
    for row in case.get("assertions", []):
        statuses.setdefault(row["fact"], set()).add(row["status"])
    notes = []
    for fact, assessment in facts.items():
        value = assessment["value"]
        if value is None:
            continue
        entries = statuses.get(fact, set())
        if entries.intersection({"denied", "disputed"}):
            reason = "A party denies or disputes this premise. Its value is a scenario assumption."
        elif entries and "evidenced" not in entries:
            reason = "The case materials record an assertion but identify no evidenced assertion for this premise."
        elif not entries and not assessment.get("evidence"):
            reason = "This premise has an explicit value without a case assertion or evidence locator."
        else:
            continue
        notes.append({"fact": fact, "status": value, "reason": reason})
    return {"case": case, "assumptionNotes": notes}

