"""Selected conflicts decided by the Supreme Court in the Lean findings export."""


# Each key identifies both the subject of a finding and its checked disposition.
# A synthetic counterexample, disjoint scopes and a revised timetable all have
# separate classifications in the comparison explorer.
DECIDED_CONFLICTS = {
    ("privacy-overruling", "Precedent overruled on a specified proposition"): (
        "Puttaswamy resolved the earlier disagreement on constitutional privacy",
        "Constitution of India, Article 21 and Part III",
        "The operative order of 24 August 2017, clauses (i)–(iii), addresses the denial "
        "of constitutional protection for privacy in M P Sharma and Kharak Singh. "
        "Other holdings in those cases require separate examination.",
    ),
    ("adr-information", "Judicial invalidation to the stated extent"): (
        "Electoral-bond disclosure exemption violated the right to information",
        "Representation of the People Act, 1951, proviso to section 29C(1) and Article 19(1)(a)",
        "Paragraph 216(a) of the 15 February 2024 judgment identifies the proviso "
        "as amended by section 137 of the Finance Act, 2017. This entry concerns the "
        "electoral-bond exemption from reporting contributions.",
    ),
    ("adr-equality", "Judicial invalidation to the stated extent"): (
        "Unlimited corporate political contributions violated Article 14",
        "Companies Act, 2013, deletion of the proviso to section 182(1) and Article 14",
        "Paragraph 216(b) of the 15 February 2024 judgment addresses the 2017 deletion "
        "that removed the cap on corporate contributions. The Court applied a separate "
        "constitutional ground to the disclosure provisions in paragraph 216(a).",
    ),
}


def conflict_entries(findings):
    """Project adjudicated findings into the review register, retaining their sources."""
    entries = []
    seen = set()
    for finding in findings:
        finding_id = finding["id"]
        classification = finding["classification"]
        if finding_id in seen:
            raise ValueError(f"Duplicate conflict finding {finding_id}")
        seen.add(finding_id)
        scope = DECIDED_CONFLICTS.get((finding_id, classification))
        if scope is None:
            continue
        sources = finding["authorities"]
        if not sources or any(not source.get("title") or not source.get("url") for source in sources):
            raise ValueError(f"Missing authority for conflict finding {finding_id}")
        title, provision, limits = scope
        entries.append({
            "id": finding_id,
            "category": "conflict",
            "kind": classification,
            "title": title,
            "provision": provision,
            "summary": finding["explanation"],
            "limits": limits,
            "sources": [{"title": source["title"], "url": source["url"]} for source in sources],
        })
    return entries
