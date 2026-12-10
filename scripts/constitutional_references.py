"""Extract literal article citations from the numbered body of a pinned Constitution PDF."""
import argparse
from collections import Counter
import csv
from dataclasses import dataclass
import hashlib
import json
from pathlib import Path
import re
import subprocess
import tempfile
from urllib.request import Request, urlopen
import xml.etree.ElementTree as ET

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data" / "constitution"
SHA256 = "c2e0f5f7a670d362038190d6792a688a37c25b3918b62f924cb7fe7444ae2608"
BYTE_COUNT = 3389876
# One-based physical pages in this exact edition. Art 395 ends on p. 283.
FIRST_PAGE, LAST_PAGE = 33, 283
ARTICLE = r"[1-9][0-9]{0,2}(?:[A-Z]+)?(?:[-‑–][A-Z]+)?"
HEADING = re.compile(r"^\s*(?:(?:\d+\s*)?[\[\(]\s*)*(" + ARTICLE + r")\s*\.\s*")
CITATION = re.compile(r"\b(?i:articles?)\s+(?P<id>" + ARTICLE + r")(?!\w|[-‑–][A-Za-z])")
NEXT_ID = re.compile(r"\s*(?:,\s*(?:(?:and|or)\s+)?|(?:and|or|to)\s+|[-–—]\s*)(?P<id>" + ARTICLE + r")(?!\w|[-‑–][A-Za-z])")
NOTE = re.compile(r"^\s*\d{1,2}\.\s*(?:Ins\.|Subs\.|Subst\.|Omitted\b|Rep\.|See\b|The (?:words?|Constitution)\b|Art\.|S\.\s*\d|Clause\b)", re.I)


@dataclass
class Line:
    text: str
    # Top and bottom in PDF points from the top of the physical page.
    y_min: float
    y_max: float


def key(article):
    return re.sub(r"[-‑–]", "", article)


def words(text):
    return re.findall(r"[a-z0-9]+", text.lower())


def page_lines(page):
    fragments = []
    for line in page.iterfind(".//{*}line"):
        parts = []
        for w in line.iterfind("{*}word"):
            if not w.text:
                continue
            box = tuple(float(w.attrib[k]) for k in ("xMin", "yMin", "xMax", "yMax"))
            parts.append((w.text, *box))
        if parts:
            fragments.append(parts)
    return fragments


def read_pdf_pages(pdf, first_page=FIRST_PAGE, last_page=LAST_PAGE):
    cmd = ["pdftotext", "-f", str(first_page), "-l", str(last_page), "-bbox-layout",
           "-enc", "UTF-8", str(pdf), "-"]
    xml = subprocess.run(cmd, check=True, stdout=subprocess.PIPE).stdout
    pages = [page_lines(p) for p in ET.fromstring(xml).iterfind(".//{*}page")]
    if len(pages) != last_page - first_page + 1:
        raise ValueError("Unexpected number of article-body pages")
    sizes = Counter(round((y1-y0)*2)/2 for page in pages for line in page
                    for word, _, y0, _, y1 in line if re.search("[A-Za-z]{3}", word))
    if not sizes:
        raise ValueError("No detectable English article text")
    nominal = sizes.most_common(1)[0][0]
    return {first_page+i: body_lines(p, nominal) for i, p in enumerate(pages)}, nominal


def body_lines(fragments, nominal):
    # Superscript apparatus, footnotes and running matter generally use smaller
    # type. Never carry a footnote over to the next line on the same page.
    pieces = []
    for fragment in fragments:
        keep = [w for w in fragment if w[4]-w[2] >= nominal * .9]
        if keep:
            x = min(w[1] for w in keep)
            top, bottom = min(w[2] for w in keep), max(w[4] for w in keep)
            pieces.append((top, bottom, x, " ".join(w[0] for w in keep)))
    # Poppler sometimes emits a bold article number and roman text as separate lines.
    groups = []
    for top, bottom, x, text in sorted(pieces):
        if groups and abs((top+bottom)/2 - groups[-1][0]) < nominal * .35:
            groups[-1][1].append((x, top, bottom, text))
        else:
            groups.append(((top+bottom)/2, [(x, top, bottom, text)]))
    result = []
    for _, fragments in groups:
        s = " ".join(e[3] for e in sorted(fragments)).strip()
        if NOTE.match(s):
            break
        if re.fullmatch(r"[\d\s\[\]*]+", s) or "THE CONSTITUTION OF INDIA" in s or re.match(r"^\(?Part [IVX]+\b", s, re.I):
            continue
        result.append(Line(s, min(e[1] for e in fragments), max(e[2] for e in fragments)))
    return result


def reference_spans(text, aliases):
    for start in CITATION.finditer(text):
        if key(start["id"]) not in aliases:
            continue
        seq = [start]
        pos = start.end()
        while (following := NEXT_ID.match(text, pos)):
            if key(following["id"]) not in aliases:
                break
            seq.append(following)
            pos = following.end()
        # A reference qualified by a different instrument is not an intra-Constitution edge.
        qualifier = text[pos:]
        if re.match(r"\s+of\s+(?:the|that|a|any|such|an)\b(?!\s+Constitution\b)",
                    qualifier, flags=re.I) or re.match(r"\s+of the Constitution of (?!India\b)", qualifier, re.I):
            continue
        for match in seq:
            target = aliases.get(key(match["id"]))
            if target is not None:
                yield target, start.start(), pos, match.start("id"), match.end("id")


def extract(pages, index, url):
    rows = list(index)
    rank = {r["article"]: i for i, r in enumerate(rows)}
    aliases = {key(a): a for a in rank}
    if len(aliases) != len(rank):
        raise ValueError("Ambiguous spelling in the article index")
    active, last_rank = None, -1
    found, uncertain, edges = {}, [], []
    for page, lines in pages.items():
        segments = []
        for i, line in enumerate(lines):
            m = HEADING.match(line.text)
            if m:
                number = aliases.get(key(m[1]))
                # Digits are often repeated in footnotes and embedded lists.
                # The actual heading must also match its indexed title in book order.
                if number is not None and rank[number] > last_rank:
                    r = rows[rank[number]]
                    title = words(r["heading"])[:5]
                    following = line.text[m.end():] + " " + " ".join(l.text for l in lines[i+1:i+4])
                    if title and words(following)[:len(title)] == title:
                        last_rank = rank[number]
                        found[number] = page
                        active = None if "omitted" in r["index_status"].lower() else number
                    else:
                        active = None
                        uncertain.append({"candidate": number, "pdf_page": page})
                else:
                    # An unrecognised numbered block must not inherit the preceding article.
                    active = None
            if active is not None:
                if segments and segments[-1][0] == active and segments[-1][1][-1][0] == i-1:
                    segments[-1][1].append((i, line))
                else:
                    segments.append((active, [(i, line)]))
        # Use exact excerpts from filtered lines on a single physical page.
        # Inline article lists yield only the numbers literally present.
        for source, section in segments:
            text = "\n".join(line.text for _, line in section)
            for target, a, b, c, d in reference_spans(text, aliases):
                first, last = text.count("\n", 0, a), text.count("\n", 0, b)
                loc = {
                    "line_start": section[first][0]+1, "line_end": section[last][0]+1,
                    "start_column": a-(text.rfind("\n", 0, a)+1)+1,
                    "end_column": b-(text.rfind("\n", 0, b)+1),
                    "y_min": round(section[first][1].y_min, 2), "y_max": round(section[last][1].y_max, 2),
                    "quote": text[a:b], "target_start": c-a, "target_end": d-a,
                }
                edge = {"source": f"Art {source}", "target": f"Art {target}", "kind": "textual reference",
                        "pdf_page": page, "span": loc, "url": f"{url}#page={page}",
                        "note": f'PDF p. {page} · {" ".join(loc["quote"].split())}'}
                edges.append(edge)
    coverage = {"article_headings_matched": len(found), "matched_articles": found,
                "unmatched_articles": [a for a in rank if a not in found],
                "unresolved_heading_candidates": uncertain, "reference_occurrences": len(edges),
                "distinct_article_pairs": len({(e["source"], e["target"]) for e in edges})}
    return {"coverage": coverage, "edges": edges}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--pdf", type=Path, help="Existing copy of the pinned PDF; otherwise download it")
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    edition = json.loads((DATA / "edition.json").read_text())
    with (DATA / "articles.tsv").open(encoding="utf-8") as f:
        index = list(csv.DictReader(f, delimiter="\t"))
    with tempfile.TemporaryDirectory() as tmp:
        pdf = args.pdf
        if pdf is None:
            pdf = Path(tmp) / "constitution.pdf"
            req = Request(edition["url"], headers={"User-Agent": "Mozilla/5.0 (NyayLean reference index)"})
            with urlopen(req, timeout=100) as src:
                pdf.write_bytes(src.read(BYTE_COUNT+1))
        if pdf.stat().st_size != BYTE_COUNT or hashlib.sha256(pdf.read_bytes()).hexdigest() != SHA256:
            raise ValueError("PDF does not match pinned edition; review pagination and index before updating")
        pages, nominal = read_pdf_pages(pdf)
    payload = extract(pages, index, edition["url"])
    found = payload["coverage"]["matched_articles"]
    if found.get("1") != FIRST_PAGE or found.get("395") != LAST_PAGE or len(found) < 250:
        raise ValueError(f"Article-body validation failed: {len(found)} headings, 1={found.get('1')}, 395={found.get('395')}")
    pairs = {(r["source"], r["target"]) for r in payload["edges"]}
    if ("Art 13", "Art 368") not in pairs or ("Art 15", "Art 30") not in pairs:
        raise ValueError("Missing sentinel citations in articles 13 or 15; review extraction")
    payload["edition"] = {"url": edition["url"], "as_of": edition["as_of"], "sha256": SHA256,
                          "bytes": BYTE_COUNT, "first_pdf_page": FIRST_PAGE, "last_pdf_page": LAST_PAGE,
                          "body_word_box_height_points": nominal}
    payload["method"] = ("Explicit article numbers on the same PDF page in matched article bodies or headings. "
                         "Page-local line and column numbers refer to size-filtered Poppler text, both one-based and inclusive. "
                         "Target offsets in the quote are zero-based, end-exclusive. Bounding heights are PDF points from page top. "
                         "Article ranges index their printed endpoints. Uncertain headings, smaller type and unnumbered citations can be missed.")
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile("w", dir=args.output.parent, delete=False, encoding="utf-8") as f:
        pending = Path(f.name)
        try:
            json.dump(payload, f, ensure_ascii=False, indent=2)
            f.write("\n")
        except BaseException:
            pending.unlink(missing_ok=True)
            raise
    pending.replace(args.output)
    print(f'{len(found)} headings; {len(payload["edges"])} literal article references')


if __name__ == "__main__":
    main()
