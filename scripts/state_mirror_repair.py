"""Recheck unresolved members of the 49-item State/UT selection using independently pinned PDF bytes."""
import argparse
from collections import Counter, defaultdict
import hashlib
from http.client import HTTPException
import json
from pathlib import Path, PurePosixPath
import re
import shutil
import subprocess
from time import sleep
from urllib.error import HTTPError
from urllib.parse import parse_qs, quote, unquote, urljoin, urlsplit
from urllib.request import Request, build_opener
from uuid import UUID

if __package__:
    from .act_mirror import MIRROR_REPO, MIRROR_REVISION, MirrorRedirect, retrieve
    from .act_texts import AGENT, OfficialRedirect, ROOT, dspace_attachments, extract_pdf_text, file_hash
    from .state_act_selection import jsonl, read_rows
else:
    from act_mirror import MIRROR_REPO, MIRROR_REVISION, MirrorRedirect, retrieve
    from act_texts import AGENT, OfficialRedirect, ROOT, dspace_attachments, extract_pdf_text, file_hash
    from state_act_selection import jsonl, read_rows

SELECTION_SHA = "6422cb926dfa392f97de542363504fd7e08ac92514e2b40d726ba537f7b7b218"
SOURCE_RUN = 48511682377
TREE = f"https://huggingface.co/api/datasets/{MIRROR_REPO}/tree/{MIRROR_REVISION}"
ERRORS = (OSError, HTTPException, KeyError, ValueError, subprocess.SubprocessError)


def fetcher(opener, delay):
    def fetch(url):
        for attempt in range(3):
            sleep(delay + 2 ** attempt - 1)
            try:
                return opener.open(Request(url, headers={"User-Agent": AGENT, "Accept-Encoding": "identity"}), timeout=45)
            except HTTPError as exc:
                if exc.code not in (429, 500, 502, 503, 504) or attempt == 2:
                    raise
    return fetch


def valid_tree_page(url, endpoint, prefix):
    page, target = urlsplit(url), urlsplit(endpoint)
    if (page.scheme, page.netloc) != (target.scheme, target.netloc) or page.fragment:
        return False
    path = unquote(page.path).rstrip("/")
    query_scope = parse_qs(page.query, keep_blank_values=True).get("path")
    scope = "/".join(prefix)
    if query_scope is not None and query_scope != [scope]:
        return False
    if path == unquote(target.path).rstrip("/"):
        return True
    # HF can move the tree subpath to a query parameter in its Next link.
    return path == urlsplit(TREE).path and query_scope == [scope]


def index_state(jurisdiction, fetch, year=None):
    index = defaultdict(list)
    for lang in ("english", "hindi"):
        prefix = ("state", lang, jurisdiction.replace(" ", "_"))
        if year:
            prefix += (year,)
        endpoint = TREE + "/" + "/".join(quote(component, safe="") for component in prefix)
        url, seen, names = endpoint + "?recursive=true&limit=1000", set(), set()
        while url:
            if not valid_tree_page(url, endpoint, prefix):
                raise ValueError("unexpected pinned mirror pagination path: " + urlsplit(url).path)
            # Equivalent escaped paths and the tree-root ?path= variant can refer to the same page.
            query = parse_qs(urlsplit(url).query, keep_blank_values=True)
            if "cursor" in query:
                page_key = ("cursor", tuple(query["cursor"]))
            else:
                page_key = tuple(sorted((k, tuple(v)) for k, v in query.items() if k != "path"))
            if page_key in seen:
                raise ValueError("repeated pinned mirror pagination page")
            seen.add(page_key)
            try:
                with fetch(url) as response:
                    entries = json.load(response)
                    link = response.headers.get("Link", "")
            except HTTPError as error:
                if error.code == 404 and len(seen) == 1:
                    break
                raise
            if not isinstance(entries, list):
                raise ValueError("expected pinned tree listing")
            for entry in entries:
                if entry.get("type") != "file" or not entry["path"].lower().endswith(".pdf"):
                    continue
                path = PurePosixPath(entry["path"])
                if path.parts[:len(prefix)] != prefix or ".." in path.parts or path in names:
                    raise ValueError("invalid state mirror member")
                names.add(path)
                size = entry["size"]
                if not isinstance(size, int) or size <= 0:
                    raise ValueError("invalid mirror member length")
                if "lfs" in entry:
                    key, value = "lfs_sha256", entry["lfs"]["oid"]
                    if entry["lfs"]["size"] != size or not re.fullmatch(r"[0-9a-f]{64}", value):
                        raise ValueError("unexpected LFS object")
                else:
                    key, value = "git_blob_sha1", entry["oid"]
                    if not re.fullmatch(r"[0-9a-f]{40}", value):
                        raise ValueError("unexpected Git object")
                index[size].append((str(path), key, value))
            next_page = re.search(r'<([^>]+)>;\s*rel="?next"?', link)
            url = urljoin(url, next_page[1]) if next_page else None
    return index


def extract_native(dest, sha, program):
    if program:
        extract_pdf_text(dest, sha, program)
        return
    try:
        import pypdf
    except ImportError as exc:
        raise ValueError("verified PDF saved; Poppler and pypdf are unavailable for text extraction") from exc
    try:
        reader = pypdf.PdfReader(dest / "pdf" / (sha + ".pdf"))
        pages = [(page.extract_text() or "") for page in reader.pages]
    except (pypdf.errors.PyPdfError, NotImplementedError, OSError, ValueError) as exc:
        raise ValueError("pypdf could not extract page text: " + str(exc)) from exc
    blanks = [i for i, page in enumerate(pages, 1) if not page.strip()]
    if not pages or len(blanks) == len(pages):
        raise ValueError("verified PDF saved; no extractable page text")
    content = ("\f".join(pages) + "\f").encode("utf-8")
    folder = dest / "text"
    folder.mkdir(parents=True, exist_ok=True)
    (folder / (sha + ".txt")).write_bytes(content)
    metadata = {"pdf_sha256": sha, "text_sha256": hashlib.sha256(content).hexdigest(), "pages": len(pages),
                "pages_with_text": len(pages) - len(blanks), "pages_without_text": blanks,
                "method": "pypdf native page extraction", "version": pypdf.__version__}
    (folder / (sha + ".json")).write_text(json.dumps(metadata, ensure_ascii=False, indent=2) + "\n")



def recover(item, prior, dest, indexes, official, mirror, extractor, date_scoped=False):
    """Only inspect attachments without a previously verified rendition for that ORIGINAL."""
    result = {"item": item["id"], "jurisdiction": item["jurisdiction"], "title": item["title"],
              "prior_status": prior["pdf_status"], "prior_pdfs": prior["pdfs"], "members": []}
    if prior["pdf_status"] == "downloaded":
        result["repair_status"] = "already_retrieved"
        return result
    if prior["pdf_status"] == "capture_unavailable":
        raise ValueError("prior item lacks a verified source-run receipt")
    saved = {p["original_url"] for p in prior["pdfs"]}
    try:
        assets = dspace_attachments(item["id"], official)
        pending = {url: a for url, a in assets.items() if url not in saved}
        if not pending:
            result["repair_status"] = "no_unresolved_published_members" if assets else "empty_official_listing"
            return result
        scope = item["jurisdiction"]
        if date_scoped:
            # The metadata, short title and portal enactment date can carry different years.
            # For large jurisdiction trees, list the matching year directories first.
            years = set(re.findall(r"(?<![0-9])(?:18|19|20)[0-9]{2}(?![0-9])", item["title"]))
            if re.fullmatch(r"[0-9]{4}", item.get("act_year") or ""):
                years.add(item["act_year"])
            if item.get("enactment_date_as_catalogued"):
                years.add(item["enactment_date_as_catalogued"][:4])
            index = defaultdict(list)
            for year in sorted(years):
                cache_key = (scope, year)
                if cache_key not in indexes:
                    indexes[cache_key] = index_state(scope, mirror, year)
                for size, records in indexes[cache_key].items():
                    index[size].extend(records)
            result["mirror_years_checked"] = sorted(years)
        else:
            index = {}
        if not date_scoped or any(a["bytes"] not in index for a in pending.values()):
            if scope not in indexes:
                try:
                    indexes[scope] = index_state(scope, mirror)
                except ERRORS as exc:
                    if not date_scoped:
                        raise
                    result["wide_tree_error"] = str(exc)
            if scope in indexes:
                index = indexes[scope]
                result["full_mirror_scope_checked"] = True
    except ERRORS as exc:
        result.update(repair_status="listing_error", error=str(exc))
        return result
    for url, metadata in sorted(pending.items()):
        bitstream = str(UUID(url.split("/")[-2]))
        member = dict(bitstream=bitstream, original_url=url, filename=metadata["filename"], bytes=metadata["bytes"])
        result["members"].append(member)
        checksum = metadata.get("checksum", {})
        if checksum.get("checkSumAlgorithm", "").lower() != "md5" or not re.fullmatch(r"[0-9a-fA-F]{32}", checksum.get("value", "")):
            member["status"] = "publisher_md5_unavailable"
            continue
        member["publisher_md5"] = checksum["value"].lower()
        found = index.get(metadata["bytes"], [])
        choices = sorted(found, key=lambda c: (PurePosixPath(c[0]).name.casefold() != metadata["filename"].casefold(), c[0]))
        if not choices:
            member["status"] = ("mirror_pagination_incomplete" if result.get("wide_tree_error")
                                else "no_candidate_in_observed_years" if date_scoped and not result.get("full_mirror_scope_checked")
                                else "no_pinned_candidate_of_published_size")
            continue
        problems = []
        for path, kind, oid in choices:
            seed = dict(item=item["id"], title=item["title"], jurisdiction=scope, bitstream=bitstream,
                        bytes=metadata["bytes"], publisher_md5=member["publisher_md5"], mirror_path=path, **{kind: oid})
            try:
                receipt = retrieve(seed, dest, official, mirror, current=assets)
            except ERRORS as exc:
                problems.append(str(exc))
                continue
            sha = receipt["observed_sha256"]
            member.update(status="publisher_original_verified", sha256=sha, mirror=receipt["mirror"],
                          mirror_object=receipt["mirror_object"], verification=receipt["verification"])
            try:
                extract_native(dest, sha, extractor)
                derived = json.loads((dest / "text" / (sha + ".json")).read_bytes())
                member["text_sha256"] = derived["text_sha256"]
            except ERRORS as exc:
                member["text_error"] = str(exc)
            break
        else:
            member.update(status="no_candidate_passed_verification", errors=problems)
    result["repair_status"] = "current_members_checked"
    return result


def summaries(rows):
    before, recovered, texts, known_texts, jurisdictions = set(), set(), set(), set(), {}
    statuses, acts_before, acts_after = Counter(), 0, 0
    for row in rows:
        previous = {p["sha256"] for p in row["prior_pdfs"]}
        known_texts.update(p["sha256"] for p in row["prior_pdfs"] if p["text_available"])
        verified = [m for m in row["members"] if m["status"] == "publisher_original_verified"]
        originals = {m["sha256"] for m in verified}
        before.update(previous)
        recovered.update(originals)
        texts.update(m["sha256"] for m in verified if m.get("text_sha256"))
        status = jurisdictions.setdefault(row["jurisdiction"], Counter())
        status["selected"] += 1
        status["prior_acts_with_pdf"] += bool(previous)
        status["acts_with_newly_checked_publisher_original"] += bool(originals)
        status["acts_with_any_verified_pdf"] += bool(previous or originals)
        acts_before += bool(previous)
        acts_after += bool(previous or originals)
        statuses.update(m["status"] for m in row["members"])
    return dict(selected_records=len(rows), prior_acts_with_pdf=acts_before, acts_with_any_verified_pdf=acts_after,
                previously_uncovered_acts_recovered=acts_after-acts_before,
                acts_still_without_verified_pdf=len(rows)-acts_after, member_outcomes=dict(statuses),
                unique_previous_pdf_objects=len(before), unique_exact_original_objects_recovered=len(recovered),
                exact_original_objects_already_in_direct_capture=len(before & recovered),
                distinct_verified_pdf_objects=len(before | recovered), pdf_objects_with_derived_text=len(known_texts | texts),
                jurisdictions=jurisdictions)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--prior", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--retry-from", type=Path, help="retry only listing failures in an earlier durable recovery")
    args = parser.parse_args()
    inventory = ROOT / "data/state_act_texts/selection.jsonl"
    coverage = json.loads((args.prior / "coverage.json").read_bytes())
    prior_path = args.prior / "outcomes.jsonl"
    if (coverage["run_id"] != SOURCE_RUN or coverage["attempt"] != 1 or coverage["selection_sha256"] != SELECTION_SHA
            or file_hash(inventory) != SELECTION_SHA or file_hash(prior_path) != coverage["outcomes_sha256"]
            or coverage["selected_records"] != 49 or coverage["outcomes"].get("capture_unavailable")):
        raise ValueError("expected the audited 49-item baseline")
    previous = {r["id"]: r for r in read_rows(prior_path)}
    selected = read_rows(inventory)
    if set(previous) != {r["id"] for r in selected} or len(previous) != len(selected):
        raise ValueError("prior and current item UUIDs differ")
    extractor = shutil.which("pdftotext")
    args.output.mkdir(parents=True, exist_ok=True)
    official, mirror = fetcher(build_opener(OfficialRedirect()), 0.7), fetcher(build_opener(MirrorRedirect()), 0.2)
    old_rows, old_proofs, repair_base = {}, [], None
    if args.retry_from:
        old_file = args.retry_from / "joined.jsonl"
        old_receipts = args.retry_from / "original-receipts.jsonl"
        checkpoint = json.loads((args.retry_from / "coverage.json").read_bytes())
        if (checkpoint.get("source_outcomes_sha256") != coverage["outcomes_sha256"]
                or checkpoint.get("selection_sha256") != SELECTION_SHA or checkpoint.get("mirror_commit") != MIRROR_REVISION
                or checkpoint.get("joined_sha256") != file_hash(old_file)
                or checkpoint.get("original_receipts_sha256") != file_hash(old_receipts)):
            raise ValueError("prior repair manifest hashes or source provenance differ")
        old_rows = {r["item"]: r for r in read_rows(old_file)}
        if set(old_rows) != set(previous):
            raise ValueError("prior repair item set differs")
        old_proofs = read_rows(old_receipts)
        repair_base = {"snapshot": args.retry_from.name, "joined_sha256": checkpoint["joined_sha256"],
                       "original_receipts_sha256": checkpoint["original_receipts_sha256"]}
    rows, indexes, retried = [], {}, 0
    for item in selected:
        prior = previous[item["id"]]
        if item["jurisdiction"] != prior["jurisdiction"] or item["url"] != prior["url"]:
            raise ValueError("prior item provenance does not match the selection")
        old = old_rows.get(item["id"])
        if old and (old["jurisdiction"] != item["jurisdiction"] or old["prior_pdfs"] != prior["pdfs"]):
            raise ValueError("prior repair row is not bound to the same Act")
        if old and old.get("repair_status") != "listing_error":
            rows.append(old)
        else:
            retried += bool(old)
            rows.append(recover(item, prior, args.output, indexes, official, mirror, extractor, date_scoped=bool(old)))
    content = jsonl(rows)
    (args.output / "joined.jsonl").write_bytes(content)
    proofs = old_proofs + [json.loads(p.read_bytes()) for p in sorted((args.output / "receipts").glob("*.json"))]
    unique_proofs = {(r["canonical_act"], r["canonical_attachment"], r["observed_sha256"]): r for r in proofs}
    proofs = [receipt for _, receipt in sorted(unique_proofs.items())]
    recovered_pairs = {(r["item"], m["bitstream"], m["sha256"]) for r in rows for m in r["members"] if m["status"] == "publisher_original_verified"}
    receipt_pairs = {(r["canonical_act"].split("/")[-1], r["canonical_attachment"].split("/")[-2], r["observed_sha256"]) for r in proofs}
    if recovered_pairs != receipt_pairs:
        raise ValueError("original recovery proofs do not reconcile")
    (args.output / "original-receipts.jsonl").write_bytes(jsonl(proofs))
    summary = dict(source_run=SOURCE_RUN, source_attempt=1, selection_sha256=SELECTION_SHA, retry_base=repair_base,
                   retry_items=retried, verified_members_without_extracted_text=sum(
                       m["status"] == "publisher_original_verified" and not m.get("text_sha256")
                       for r in rows for m in r["members"]),
                   source_outcomes_sha256=coverage["outcomes_sha256"], mirror_repo=MIRROR_REPO, mirror_commit=MIRROR_REVISION,
                   joined_sha256=hashlib.sha256(content).hexdigest(), original_receipts_sha256=file_hash(args.output / "original-receipts.jsonl"),
                   source_listing_errors=sum(r["repair_status"] == "listing_error" for r in rows), **summaries(rows))
    (args.output / "coverage.json").write_text(json.dumps(summary, indent=2, ensure_ascii=False) + "\n")
    print(json.dumps({k:v for k,v in summary.items() if k != "jurisdictions"}))
    # Empty source listings and absent candidates are recorded; transport and
    # verification errors remain visible to the workflow.
    return bool(summary["source_listing_errors"] or summary["member_outcomes"].get("no_candidate_passed_verification")
                or summary["member_outcomes"].get("mirror_pagination_incomplete"))


if __name__ == "__main__":
    raise SystemExit(main())
