import base64
import hashlib
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import index_sci_pages as idx


def read_positions(out, term):
    key = hashlib.sha256(term.encode()).hexdigest()[:24]
    shard = json.loads((out / "shards" / (key[:2] + ".json")).read_bytes())
    result, previous, value, shift = [], 0, 0, 0
    for byte in base64.b64decode(shard[key[2:]]):
        value |= (byte & 127) << shift
        if byte < 128:
            previous += value
            result.append(previous)
            value = shift = 0
        else:
            shift += 7
    return result


class IndexTests(unittest.TestCase):
    def test_unicode_contract(self):
        self.assertEqual(list(idx.tokens("ＡBc__हिंदी; ①, a-\nb")), ["abc", "हिंदी", "1", "a", "b"])
        self.assertEqual(idx.delta_bytes(0), b"\x00")
        self.assertEqual(idx.delta_bytes(16384), b"\x80\x80\x01")

    def test_page_positions_empty_pages_and_receipt_mismatch(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            source = root / "sci"
            receipts = source / "receipts"
            receipts.mkdir(parents=True)
            pdfs = root / "pdf"
            pdfs.mkdir()
            reports = []
            for i, (kind, file) in enumerate(idx.NAMES.items()):
                data = b"%PDF-1.7\n" + str(i).encode() + b"\n%%EOF\n"
                digest = hashlib.sha256(data).hexdigest()
                (pdfs / (digest + ".pdf")).write_bytes(data)
                row = dict(id=str(i), kind=kind, title=kind)
                (source / (file + ".jsonl")).write_text(json.dumps(row) + "\n")
                reports.append(dict(id=str(i), kind=kind, url="https://www.sci.gov.in/case.pdf",
                                    sha256=digest, bytes=len(data), pdf_header_offset=0))
            text = "".join(json.dumps(r) + "\n" for r in reports)
            (receipts / "documents.jsonl").write_text(text)
            (receipts / "coverage.json").write_text(json.dumps(dict(
                verified_records=3, public_manifest_sha256=idx.digest(text.encode()), source_run="test",
                artifact_sha256="zip-hash")))
            pages = iter([(["Alpha beta", "", "beta alpha"], True, None), ([""], True, None),
                          ([], False, "pdfinfo_failed")])
            with patch.object(idx.subprocess, "run") as run:
                run.return_value.stderr = b"pdftotext version test\n"
                result = idx.index(source, root / "out", pdf_dir=pdfs, extract=lambda _: next(pages))
            self.assertEqual(result["tokens_total"], 4)
            self.assertEqual(result["pages_total"], 4)
            self.assertEqual(result["pages_with_text"], 2)
            self.assertEqual(result["documents_with_unknown_page_count"], 1)
            self.assertEqual(result["documents"][0]["page_tokens"], [2, 0, 2])
            self.assertEqual([r["status"] for r in result["documents"]], ["indexed", "no_text", "extraction_error"])
            self.assertEqual(read_positions(root / "out", "alpha"), [0, 3])
            self.assertEqual(read_positions(root / "out", "beta"), [1, 2])
            self.assertEqual(set(result["shards"]), {f"{i:02x}" for i in range(256)})
            path = pdfs / (reports[0]["sha256"] + ".pdf")
            path.write_bytes(path.read_bytes().replace(b"0", b"9"))
            with self.assertRaisesRegex(ValueError, "Unverified PDF"):
                idx.index(source, root / "bad", pdf_dir=pdfs)
