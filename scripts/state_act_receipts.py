"""Reconcile the archived State/UT document batches and emit lasting, per-item receipts."""
import argparse
from collections import Counter
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import re
import stat
import subprocess
import tempfile
from time import monotonic, sleep
import zipfile

if __package__:
    from .state_act_selection import audit_capture, jsonl, read_rows
else:
    from state_act_selection import audit_capture, jsonl, read_rows


def api(path):
    return json.loads(subprocess.check_output(["gh", "api", path]))


def digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def materialize(repository, artifact, dest):
    """Check the platform's ZIP digest before examining any document or receipt."""
    expected = artifact.get("digest", "")
    if artifact.get("expired") or not re.fullmatch(r"sha256:[a-f0-9]{64}", expected):
        raise ValueError(f"artifact {artifact['id']} expired or lacks an archive digest")
    archive = dest / "download.zip"
    with archive.open("wb") as out:
        subprocess.run(["gh", "api", f"repos/{repository}/actions/artifacts/{artifact['id']}/zip"], stdout=out, check=True)
    if digest(archive) != expected[7:]:
        raise ValueError(f"receipt archive digest mismatch for {artifact['name']}")
    with zipfile.ZipFile(archive) as packaged:
        names = set()
        for info in packaged.infolist():
            name = PurePosixPath(info.filename)
            if (name.is_absolute() or not name.parts or ".." in name.parts or name in names or
                    stat.S_ISLNK(info.external_attr >> 16) or name == PurePosixPath("download.zip")):
                raise ValueError("unexpected archive member")
            names.add(name)
        packaged.extractall(dest)
    archive.unlink()


def source_run(repository, run_id, wait_minutes):
    base = f"repos/{repository}/actions"
    verified_workflow = api(f"{base}/workflows/state-act-texts.yml")["id"]
    deadline = monotonic() + 60 * wait_minutes
    while True:
        run = api(f"{base}/runs/{run_id}")
        if (run["id"] != run_id or run["workflow_id"] != verified_workflow or run["head_branch"] != "main"
                or not all(run[k]["full_name"] == repository for k in ("repository", "head_repository"))
                or run["event"] not in {"push", "workflow_dispatch"}):
            raise ValueError("unexpected acquisition workflow, event or source repository")
        if run["status"] == "completed":
            return run
        if monotonic() >= deadline:
            raise ValueError(f"source run {run_id} has not finished")
        print(f"Waiting for acquisition run {run_id}: {run['status']}", flush=True)
        sleep(45)


def item_status(row):
    if row["pdf_status"] in {"empty_source_listing", "retrieval_or_verification_failed", "capture_unavailable"}:
        return row["pdf_status"]
    if row["pdf_status"] == "partial":
        return "partial"
    if not all(pdf["text_available"] for pdf in row["pdfs"]):
        return "downloaded_text_incomplete"
    return "downloaded_with_text"


def report(repository, run_id, output, wait_minutes=0):
    run = source_run(repository, run_id, wait_minutes)
    base = f"repos/{repository}/actions"
    listing = json.loads(subprocess.check_output(["gh", "api", "--paginate", "--slurp",
                                                  f"{base}/runs/{run_id}/artifacts?per_page=100"]))
    artifacts = {}
    for page in listing:
        for entry in page["artifacts"]:
            if entry["workflow_run"]["id"] != run_id or entry["name"] in artifacts:
                raise ValueError("artifact source or name is ambiguous")
            artifacts[entry["name"]] = entry
    selection = artifacts["state-act-selection"]
    with tempfile.TemporaryDirectory() as stage:
        path = Path(stage)
        materialize(repository, selection, path)
        inventory = path / "selection.jsonl"
        selected = read_rows(inventory)
        coverage = json.loads((path / "coverage.json").read_bytes())
        if len(selected) != coverage["selected_records"] or digest(inventory) != coverage["selection_sha256"]:
            raise ValueError("selection artifact disagrees with its coverage receipt")
        shard_names = {match.group(2) for name in artifacts
                       if (match := re.fullmatch(r"state-act-documents-(\d+)-of-(\d+)(?:-incomplete)?", name))}
        if len(shard_names) > 1:
            raise ValueError("inconsistent number of artifact shards")
        n = int(next(iter(shard_names))) if shard_names else 1
        if not 1 <= n <= max(1, len(selected)):
            raise ValueError("invalid source shard count")
        results, batches, unavailable = [], [], False
        for i in range(1, n + 1):
            expected = selected[i - 1::n]
            name = f"state-act-documents-{i}-of-{n}"
            artifact = artifacts.get(name)
            batch = {"part": f"{i}/{n}", "items_expected": len(expected)}
            if artifact:
                batch.update(artifact_id=artifact["id"], archive_digest=artifact["digest"],
                             artifact_url=f"https://github.com/{repository}/actions/runs/{run_id}/artifacts/{artifact['id']}")
            try:
                if not artifact:
                    raise ValueError("missing audited artifact; " + ("incomplete archive present" if name + "-incomplete" in artifacts else "no archive present"))
                with tempfile.TemporaryDirectory() as shard:
                    folder = Path(shard)
                    materialize(repository, artifact, folder)
                    existing = (folder / "outcomes.jsonl").read_bytes()
                    audit_capture(folder, inventory, batch["part"])
                    if (folder / "outcomes.jsonl").read_bytes() != existing:
                        raise ValueError("rechecked per-item outcomes differ from source-run receipts")
                    batch["document_summary"] = json.loads((folder / "summary.json").read_bytes())
                    batch["outcomes_sha256"] = hashlib.sha256(existing).hexdigest()
                    for row in read_rows(folder / "outcomes.jsonl"):
                        results.append({**row, "batch": batch["part"]})
            except (OSError, ValueError, KeyError, zipfile.BadZipFile, subprocess.CalledProcessError) as exc:
                # An existing artifact that could not be verified must be retried.
                # Do not freeze a temporary transport failure as a jurisdictional gap.
                if artifact:
                    raise ValueError(f"could not verify {name}: {exc}") from exc
                unavailable = True
                batch["error"] = str(exc)
                for row in expected:
                    results.append({**{k: row[k] for k in ("id", "title", "url", "jurisdiction", "enactment_date_as_catalogued")},
                                    "batch": batch["part"], "pdf_status": "capture_unavailable", "pdfs": [], "failure": str(exc)})
            batches.append(batch)
    if len(results) != len(selected) or {r["id"] for r in results} != {r["id"] for r in selected}:
        raise ValueError("receipt union does not reconcile with the selected item identifiers")
    results.sort(key=lambda r: (r["jurisdiction"], r["id"]))
    by_jurisdiction = {}
    total = Counter()
    for row in results:
        status = item_status(row)
        row["outcome"] = status
        total[status] += 1
        counts = by_jurisdiction.setdefault(row["jurisdiction"], Counter())
        counts[status] += 1
    pdfs = {p["sha256"] for r in results for p in r["pdfs"]}
    texts = {p["sha256"] for r in results for p in r["pdfs"] if p["text_available"]}
    content = jsonl(results)
    summary = dict(workflow=run["html_url"], run_id=run_id, attempt=run["run_attempt"], source_head=run["head_sha"],
                   source_conclusion=run["conclusion"], observation_date=coverage["observation_date"],
                   selection_sha256=coverage["selection_sha256"], selection_archive_digest=selection["digest"],
                   selected_records=len(selected), jurisdiction_count=len(by_jurisdiction), outcomes=dict(total),
                   records_with_verified_pdf=sum(bool(r["pdfs"]) for r in results), unique_verified_pdfs=len(pdfs),
                   unique_extracted_texts=len(texts), jurisdictions=by_jurisdiction,
                   outcomes_sha256=hashlib.sha256(content).hexdigest(), batches=batches,
                   notes="Per-item outcomes distinguish no published original, retrieval or identity verification failure, incomplete capture, partial renditions and incomplete text. The official source dates are catalogue metadata.")
    output.mkdir(parents=True, exist_ok=True)
    (output / "coverage.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2) + "\n")
    (output / "outcomes.jsonl").write_bytes(content)
    print(json.dumps({k: summary[k] for k in ("selected_records", "jurisdiction_count", "outcomes", "records_with_verified_pdf",
                                              "unique_verified_pdfs", "unique_extracted_texts", "jurisdictions")}, ensure_ascii=False))
    return unavailable


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run", type=int, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--wait-minutes", type=int, default=0)
    options = parser.parse_args()
    if options.run < 1 or not 0 <= options.wait_minutes <= 300:
        parser.error("invalid run ID or wait duration")
    # Incomplete audit receipts still publish, and the workflow flags them afterwards.
    report(os.environ["GITHUB_REPOSITORY"], options.run, options.output, options.wait_minutes)
