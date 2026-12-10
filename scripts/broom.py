"""Reconstruct Broom's alphabetical register from the exact Cornell edition's PDF text layer."""
import argparse
import hashlib
import json
import statistics
import subprocess
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data/maxims"
DIGEST = "6ca939fbd3fba3a39337ca4ffbfdd198bd2b99ecaee150cf3013866e959c36d8"

# Each scan has a slightly different margin. For each column the last
# coordinate is the baseline just before its small-print editorial footnotes.
# The page heading is removed separately. Coordinates are in PDF points.
GEOMETRY = [
    (25, 172, 510, 460), (33, 179, 560, 560), (29, 176, 560, 560),
    (23, 168, 520, 526), (28, 175, 479, 450), (26, 172, 531, 552),
    (24, 172, 550, 389), (33, 178, 530, 531), (23, 171, 536, 503),
    (19, 164, 550, 550), (25, 174, 533, 533), (23, 168, 488, 460),
    (25, 174, 385, 480),
]


def extract(pdf):
    if hashlib.sha256(pdf.read_bytes()).hexdigest() != DIGEST:
        raise ValueError("the PDF does not match the verified Cornell 1874 scan")
    result = subprocess.run(["pdftotext", "-bbox", "-f", "23", "-l", "35", str(pdf), "-"],
                            check=True, capture_output=True)
    pages = ET.fromstring(result.stdout).findall(".//{*}page")
    if len(pages) != len(GEOMETRY):
        raise ValueError("unexpected number of alphabetical-list pages")
    entries = []
    for page, (source, geometry) in enumerate(zip(pages, GEOMETRY), 23):
        left, right, left_end, right_end = geometry
        points = [(float(w.get("xMin")), float(w.get("yMax")), w.text or "")
                  for w in source.findall(".//{*}word")
                  if float(w.get("yMin")) > (260 if page == 23 else 58)]
        for side, margin, end in (("left", left, left_end), ("right", right, right_end)):
            words = [w for w in points if (w[0] < right - 4) == (side == "left") and w[1] <= end]
            lines = []
            for word in sorted(words, key=lambda w: w[1]):
                if not lines or word[1] - statistics.mean(w[1] for w in lines[-1]) > 4.7:
                    lines.append([])
                lines[-1].append(word)
            for group in lines:
                group.sort()
                # Two stray OCR dots sit in the margin before indented continuations.
                if page in (24, 32) and side == "left" and group[0][2] == ".":
                    group = group[1:]
                if not group:
                    continue
                x = group[0][0]
                line = " ".join(w[2] for w in group)
                if page == 34 and side == "right" and line == "PAOX":
                    continue
                if x <= margin + 4:
                    entries.append({"id": f"broom-alpha-{len(entries)+1:04}", "ocr": "",
                                    "pdf_page": page, "end_pdf_page": page, "column": side})
                if not entries:
                    raise ValueError("orphan OCR continuation")
                entry = entries[-1]
                text = entry["ocr"]
                if text.endswith("-"):
                    text = text[:-1] + line
                else:
                    text = (text + " " + line).strip()
                entry.update(ocr=text, end_pdf_page=page)
    return entries


def verify():
    chapters = json.loads((DATA / "index.json").read_text())
    alphabet = json.loads((DATA / "alphabetical.json").read_text())
    uses = json.loads((DATA / "applications.json").read_text())
    edition = json.loads((DATA / "source.json").read_text())
    if (edition["pdf_sha256"] != DIGEST or len(chapters) != edition["chapter_headings"]
            or len(alphabet) != edition["alphabetical_ocr_entries"]
            or hashlib.sha256((DATA / "alphabetical.json").read_bytes()).hexdigest() != edition["alphabetical_sha256"]):
        raise ValueError("edition counts or source OCR fingerprint differ from the reviewed snapshot")
    if not chapters or [r["page"] for r in chapters] != sorted(set(r["page"] for r in chapters)):
        raise ValueError("chapter heading pages inconsistent")
    ids = {row["id"] for row in chapters}
    if len(ids) != len(chapters) or any(row["id"] != f'broom-p{row["page"]}' for row in chapters):
        raise ValueError("invalid chapter index identifier")
    if {row["pdf_page"] for row in alphabet} != set(range(23, 36)):
        raise ValueError("incomplete alphabetical page coverage")
    for i, row in enumerate(alphabet, 1):
        if (row["id"] != f"broom-alpha-{i:04}" or not row["ocr"] or
                not row["pdf_page"] <= row["end_pdf_page"] <= row["pdf_page"] + 1):
            raise ValueError(f"invalid alphabetical row {i}")
    for row in uses:
        if (row["maxim_id"] not in ids or not row["url"].startswith("https://api.sci.gov.in/")
                or not all(row.get(k) for k in ("case", "pinpoint", "principle", "limit", "lean"))):
            raise ValueError(f'incomplete authority link for {row.get("maxim_id")}')
    print(f"{len(chapters)} chapter headings; {len(alphabet)} alphabetical OCR entries; "
          f"{len(uses)} sourced Indian applications")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--pdf", type=Path, help="compare OCR extraction to the checked-in register")
    parser.add_argument("--write", action="store_true", help="write alphabetical OCR register from --pdf")
    args = parser.parse_args()
    if args.write and not args.pdf:
        parser.error("--write requires --pdf")
    if args.pdf:
        result = extract(args.pdf)
        path = DATA / "alphabetical.json"
        if args.write:
            path.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        elif json.loads(path.read_text()) != result:
            raise ValueError("alphabetical register differs from PDF extraction")
    verify()


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, subprocess.SubprocessError) as error:
        sys.exit(str(error))
