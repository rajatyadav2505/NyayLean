"""Compare publicly served copies against the final State DSpace listing and link exact matches."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
from tempfile import NamedTemporaryFile
from urllib.parse import urlsplit
from urllib.request import HTTPRedirectHandler, Request, build_opener
from uuid import UUID

if __package__:
    from .act_texts import AGENT, save_json, timestamp
    from .state_official_editions import entries, validate_edition_url, words
else:
    from act_texts import AGENT, save_json, timestamp
    from state_official_editions import entries, validate_edition_url, words

ROOT_URL = "https://raw.githubusercontent.com/rajatyadav2505/NyayLean/source-snapshots/"
LEDGER = "state-act-texts/repairs/48511682377-1/48514856969-2/joined.jsonl"
LEDGER_HASH = "009728233780f1a46b937374d95a52228eda39acbd33300769942be6c155aa3d"
SCAN_HOST = "indiacode.ecourtsindia.com"
PORTAL = "https://indiacode.gov.in/server/api/core/bitstreams/"


class Redirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        target = urlsplit(newurl)
        if not (target.scheme == "https" and target.netloc == SCAN_HOST):
            validate_edition_url(newurl)
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def opening(url):
    return build_opener(Redirect()).open(Request(url, headers={"User-Agent": AGENT, "Accept-Encoding": "identity"}), timeout=20)


def uncovered(content):
    if hashlib.sha256(content).hexdigest() != LEDGER_HASH:
        raise ValueError("Unexpected original publisher listing SHA-256")
    rows = [json.loads(line) for line in content.splitlines()]
    if len(rows) != 49 or len({r["item"] for r in rows}) != 49:
        raise ValueError("Unexpected State selection")
    for row in rows:
        UUID(row["item"])
        for member in row["members"]:
            if (member["original_url"] != PORTAL + str(UUID(member["bitstream"])) + "/content"
                    or member["bytes"] < 1 or not re.fullmatch("[a-f0-9]{32}", member["publisher_md5"])):
                raise ValueError("Incomplete primary publisher fingerprint")
    return [row for row in rows if not row["prior_pdfs"] and not any(m.get("sha256") for m in row["members"])]


def match_copy(url, members, dest, fetch=opening):
    limit = max(m["bytes"] for m in members)
    sha, md5 = hashlib.sha256(), hashlib.md5(usedforsecurity=False)
    with NamedTemporaryFile(dir=dest) as out:
        with fetch(url) as response:
            for block in iter(lambda: response.read(256 * 1024), b""):
                if out.tell() + len(block) > limit:
                    raise ValueError("larger than every remaining listed attachment")
                sha.update(block)
                md5.update(block)
                out.write(block)
            final = response.geturl()
        size = out.tell()
        matches = [m for m in members if (m["bytes"], m["publisher_md5"]) == (size, md5.hexdigest())]
        if not matches:
            raise ValueError("no publisher length and MD5 match")
        out.flush()
        out.seek(0)
        if not out.read(1024).startswith(b"%PDF-"):
            raise ValueError("missing PDF header")
        out.seek(max(0, size-2048))
        if b"%%EOF" not in out.read():
            raise ValueError("missing PDF trailer")
        pdf_hash = sha.hexdigest()
        cache = dest / "pdf" / (pdf_hash + ".pdf")
        cache.parent.mkdir(exist_ok=True)
        try:
            os.link(out.name, cache)
        except FileExistsError:
            with cache.open("rb") as previous:
                if hashlib.file_digest(previous, "sha256").hexdigest() != pdf_hash:
                    raise ValueError("existing cached file digest differs")
    return [{"bitstream": m["bitstream"], "originalUrl": m["original_url"], "sourceUrl": url,
             "finalUrl": final, "filename": m["filename"], "bytes": size, "publisherMD5": m["publisher_md5"],
             "sha256": pdf_hash, "retrievedAt": timestamp()} for m in matches]


def provision(pdf):
    text = subprocess.run(["pdftotext", "-enc", "UTF-8", str(pdf), "-"], capture_output=True,
                          check=True, timeout=90).stdout.decode("utf-8")
    for page, content in enumerate(text.split("\f"), 1):
        normalized = words(content)
        for marker in ("This Act may be called", "This Act shall be called"):
            if words(marker) in normalized:
                return {"pdfPage": page, "printedWording": marker, "provision": "short-title clause"}
    return None


def check(row, official, dest):
    result = {"item": row["item"], "title": row["title"], "jurisdiction": row["jurisdiction"],
              "listed": len(row["members"]), "verified": [], "attempts": []}
    pending = list(row["members"])
    candidates = [m["original_url"] for m in pending]
    if official:
        candidates.append(official["url"])
    candidates.append("https://" + SCAN_HOST + "/scan/" + row["item"] + ".pdf")
    for url in dict.fromkeys(candidates):
        if not pending:
            break
        try:
            matches = match_copy(url, pending, dest)
        except (OSError, ValueError) as error:
            result["attempts"].append({"url": url, "outcome": str(error)})
            continue
        for match in matches:
            try:
                match["provision"] = provision(dest / "pdf" / (match["sha256"] + ".pdf"))
            except (OSError, UnicodeError, subprocess.SubprocessError) as error:
                match["provision"] = None
                match["textError"] = str(error)
        result["verified"].extend(matches)
        ids = {m["bitstream"] for m in matches}
        pending = [m for m in pending if m["bitstream"] not in ids]
    print(json.dumps(result, ensure_ascii=False), flush=True)
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("destination", type=Path)
    dest = parser.parse_args().destination
    dest.mkdir(parents=True, exist_ok=True)
    with opening(ROOT_URL + LEDGER) as response:
        tasks = uncovered(response.read())
    candidates = {e["item"]: e for e in entries()}
    with ThreadPoolExecutor(max_workers=3) as pool:
        results = list(pool.map(lambda r: check(r, candidates.get(r["item"]), dest), tasks))
    save_json(dest / "summary.json", {"schemaVersion": 1, "listing": ROOT_URL + LEDGER,
              "listingSha256": LEDGER_HASH, "inspected": len(results),
              "actsWithVerifiedOriginal": sum(bool(r["verified"]) for r in results), "results": results})


if __name__ == "__main__":
    main()
