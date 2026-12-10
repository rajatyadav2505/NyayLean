"""Recover pinned public mirror bytes only when current government ORIGINAL metadata agrees."""
import argparse
import hashlib
import json
from pathlib import Path, PurePosixPath
import re
import sys
import tempfile
from urllib.parse import quote, urlsplit
from urllib.request import HTTPRedirectHandler, Request, build_opener
from uuid import UUID

if __package__:
    from .act_texts import AGENT, OfficialRedirect, ROOT, dspace_attachments, save_json, timestamp
else:
    from act_texts import AGENT, OfficialRedirect, ROOT, dspace_attachments, save_json, timestamp

MIRROR_REPO = "judicialmind/india-acts"
MIRROR_REVISION = "e49e267b01ad38eda9e5fbb5b58e8504d5d2572a"


class MirrorRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        parsed = urlsplit(newurl)
        host = parsed.hostname or ""
        if (parsed.scheme != "https" or parsed.username or parsed.port not in (443, None)
                or not (host == "huggingface.co" or host.endswith((".hf.co", ".huggingface.co")))):
            raise ValueError("Unexpected mirror download redirect")
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def retrieve(row, destination, official_fetch, mirror_fetch, *, current=None):
    page = f"https://indiacode.gov.in/items/{UUID(row['item'])}"
    if current is None:
        current = dspace_attachments(row["item"], official_fetch)
    primary = f"https://indiacode.gov.in/server/api/core/bitstreams/{UUID(row['bitstream'])}/content"
    asset = current.get(primary)
    if not asset or not asset.get("checksum"):
        raise ValueError("No matching government ORIGINAL bitstream with a publisher checksum")
    published = asset["checksum"]
    if (published["checkSumAlgorithm"].lower() != "md5" or published["value"].lower() != row["publisher_md5"]
            or asset["bytes"] != row["bytes"]):
        raise ValueError("Government source length or checksum differs from the pinned edition")
    path = PurePosixPath(row["mirror_path"])
    jurisdiction = row.get("jurisdiction")
    if jurisdiction:
        prefix = jurisdiction.replace(" ", "_")
        scoped = (len(path.parts) >= 4 and path.parts[0] == "state"
                  and path.parts[1] in {"english", "hindi"} and path.parts[2] == prefix)
        # State copies may have a renamed basename. The government size and MD5
        # plus the pinned mirror object's hash independently determine the bytes.
    else:
        scoped = path.parts[:1] == ("central",) and path.name.casefold() == asset["filename"].casefold()
    if path.is_absolute() or ".." in path.parts or not scoped:
        raise ValueError("The mirror's path, filename, or pinned object identifier is invalid")
    object_keys = row.keys() & {"lfs_sha256", "git_blob_sha1"}
    if len(object_keys) != 1:
        raise ValueError("A mirror candidate requires exactly one pinned object identifier")
    object_kind = object_keys.pop()
    object_id = row[object_kind]
    lfs = object_kind == "lfs_sha256"
    if not isinstance(object_id, str) or not re.fullmatch(r"[0-9a-f]{64}" if lfs else r"[0-9a-f]{40}", object_id):
        raise ValueError("The mirror's pinned object identifier is invalid")
    origin = f"https://huggingface.co/datasets/{MIRROR_REPO}/resolve/{MIRROR_REVISION}/{quote(str(path))}"
    objects = destination / "pdf"
    objects.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=objects) as staging:
        pending = Path(staging) / "candidate.pdf"
        sha, md5 = hashlib.sha256(), hashlib.md5()
        # Git hashes the object header and payload together. LFS hashes the payload.
        object_hash = sha if lfs else hashlib.sha1(f"blob {asset['bytes']}\0".encode("ascii"))
        with mirror_fetch(origin) as stream, pending.open("wb") as out:
            for chunk in iter(lambda: stream.read(512 * 1024), b""):
                if out.tell() + len(chunk) > asset["bytes"]:
                    raise ValueError("Mirror file exceeds the government-published size")
                sha.update(chunk)
                md5.update(chunk)
                if not lfs:
                    object_hash.update(chunk)
                out.write(chunk)
        if (pending.stat().st_size != asset["bytes"] or md5.hexdigest() != published["value"].lower()
                or object_hash.hexdigest() != object_id):
            raise ValueError("Mirror bytes fail the government size/MD5 or pinned mirror object check")
        with pending.open("rb") as binary:
            if binary.read(5) != b"%PDF-":
                raise ValueError("Invalid PDF header")
            binary.seek(max(0, asset["bytes"] - 2048))
            if b"%%EOF" not in binary.read():
                raise ValueError("Missing PDF end marker")
        pending.replace(objects / (sha.hexdigest() + ".pdf"))
    receipt = {"title_as_catalogued": row["title"], "canonical_act": page, "canonical_attachment": primary,
               "official_filename": asset["filename"],
               "verification": ("official_original_size_md5_and_pinned_mirror_sha256" if lfs
                                else "official_original_size_md5_and_pinned_git_blob"),
               "mirror_object": {object_kind: object_id},
               "bytes": asset["bytes"], "official_checksum": published, "observed_sha256": sha.hexdigest(),
               "mirror": origin, "mirror_commit": MIRROR_REVISION, "retrieved_at": timestamp()}
    save_json(destination / "receipts" / (row["bitstream"] + ".json"), receipt)
    return receipt


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    official = build_opener(OfficialRedirect())
    mirror = build_opener(MirrorRedirect())
    def fetch(opener):
        return lambda url: opener.open(Request(url, headers={"User-Agent": AGENT, "Accept-Encoding": "identity"}), timeout=60)
    inventory = ROOT / "data/act_texts/mirror_pilot.jsonl"
    outcomes = []
    for line in inventory.read_text(encoding="utf-8").splitlines():
        row = json.loads(line)
        try:
            receipt = retrieve(row, args.output, fetch(official), fetch(mirror))
            result = {"item": row["item"], "receipt": receipt}
        except (OSError, KeyError, ValueError) as error:
            result = {"item": row["item"], "error": str(error)}
        outcomes.append(result)
        print(json.dumps(result, ensure_ascii=False), flush=True)
    save_json(args.output / "summary.json", outcomes)
    return int(any("error" in row for row in outcomes))


if __name__ == "__main__":
    sys.exit(main())
