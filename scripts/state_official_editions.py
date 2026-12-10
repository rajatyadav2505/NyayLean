"""Check official alternate editions independently of the selected item's DSpace ORIGINAL."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import json
from pathlib import Path
import re
import subprocess
import tempfile
from urllib.parse import urlsplit
from urllib.request import HTTPRedirectHandler, build_opener

if __package__:
    from .act_ocr import extract_scan
    from .act_texts import ROOT, fetch_pdf, save_json, validate_official_url
    from .state_mirror_repair import fetcher
else:
    from act_ocr import extract_scan
    from act_texts import ROOT, fetch_pdf, save_json, validate_official_url
    from state_mirror_repair import fetcher

REGISTER = ROOT / "data/state_act_texts/official_editions.json"
SELECTION = ROOT / "data/state_act_texts/selection.jsonl"
EDITION_HOSTS = {
    "legislative.assam.gov.in", "goaprintingpress.gov.in", "www.goa.gov.in",
    "megpns.gov.in", "highereducation.tripura.gov.in", "waqfboard.delhi.gov.in",
    "bombayhighcourt.gov.in", "dpsup.up.gov.in",
}


def validate_edition_url(url):
    parts = urlsplit(url)
    if parts.scheme == "https" and parts.netloc in EDITION_HOSTS:
        return url
    return validate_official_url(url)


class EditionRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        validate_edition_url(newurl)
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def entries():
    register = json.loads(REGISTER.read_text())
    inventory = {row["id"]: row for line in SELECTION.read_text().splitlines() if (row := json.loads(line))}
    editions = register["editions"]
    if register["schemaVersion"] != 1 or len({e["item"] for e in editions}) != len(editions):
        raise ValueError("Unexpected edition register version or duplicate selected item")
    for edition in editions:
        item = inventory[edition["item"]]
        if item["title"] != edition["selectedTitle"] or item["jurisdiction"] != edition["jurisdiction"]:
            raise ValueError("Edition is not bound to its selected item")
        validate_edition_url(edition["url"])
        validate_edition_url(edition["indexUrl"])
        if not edition["pages"] or not edition["scope"] or not edition["identifier"]:
            raise ValueError("Missing edition identification")
    return editions


def words(text):
    return re.sub(r"[^a-z0-9]", "", text.casefold())


def find_evidence(pdf, locator):
    first = locator["page"]
    last = locator.get("throughPage", first)
    if first < 1 or last < first or last - first > 4 or not all(words(x) for x in locator["markers"]) or not locator["markers"]:
        raise ValueError("Invalid edition proof page range or markers")
    for method in ("embedded", "ocr-eng"):
        for page in range(first, last + 1):
            if method == "embedded":
                text = subprocess.run(["pdftotext", "-f", str(page), "-l", str(page), "-enc", "UTF-8", str(pdf), "-"],
                                      check=True, capture_output=True, timeout=60).stdout.decode("utf-8")
            else:
                with tempfile.TemporaryDirectory() as work:
                    output = Path(work) / "page.txt"
                    extract_scan(pdf, output, "eng", first_page=page, last_page=page)
                    text = output.read_text()
            normalized = words(text)
            if all(words(marker) in normalized for marker in locator["markers"]):
                return {"pdfPage": page, "method": method, "markers": locator["markers"]}
    raise ValueError(f"Edition identity markers did not match PDF pages {first}–{last}")


def verify(edition, destination, fetch):
    destination.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=destination) as folder:
        cache = Path(folder)
        receipt = fetch_pdf(edition["url"], cache, fetch, refresh=True)
        digest = receipt["sha256"]
        if edition.get("sha256", digest) != digest:
            raise ValueError("Official edition changed since the recorded SHA-256")
        pdf = cache / "pdf" / (digest + ".pdf")
        evidence = [find_evidence(pdf, locator) for locator in edition["pages"]]
        target = destination / "pdf" / pdf.name
        target.parent.mkdir(parents=True, exist_ok=True)
        pdf.replace(target)
    result = {**edition, "canonicalItem": "https://indiacode.gov.in/items/" + edition["item"],
              "verification": "official_alternate_edition_identity_checked", "originalBitstreamVerified": False,
              "sha256": digest, "bytes": receipt["bytes"], "retrievedAt": receipt["retrieved_at"],
              "finalUrl": receipt["final_url"], "pageEvidence": evidence}
    save_json(destination / "receipts" / edition["item"] / (digest + ".json"), result)
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("destination", type=Path)
    args = parser.parse_args()
    def check(edition):
        try:
            fetch = fetcher(build_opener(EditionRedirect()), .4)
            return verify(edition, args.destination, fetch)
        except (OSError, ValueError, subprocess.SubprocessError) as error:
            return {"item": edition["item"], "url": edition["url"], "error": str(error)}

    with ThreadPoolExecutor(max_workers=3) as pool:
        results = list(pool.map(check, entries()))
    for result in results:
        print(json.dumps(result, ensure_ascii=False), flush=True)
    save_json(args.destination / "summary.json", {"schemaVersion": 1, "editions": results})
    return int(any("error" in result for result in results))


if __name__ == "__main__":
    raise SystemExit(main())
