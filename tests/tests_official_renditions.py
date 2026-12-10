import hashlib
import io
import json
import shutil
import sys
import tempfile
import unittest
from email.message import Message
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import act_texts as acts


def pdf(lines):
    ops = "BT /F 11 Tf 30 700 Td " + " 0 -20 Td ".join(f"({line}) Tj" for line in lines) + " ET"
    objects = [
        "<< /Type /Catalog /Pages 2 0 R >>",
        "<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
        "<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Contents 4 0 R "
        "/Resources << /Font << /F 5 0 R >> >> >>",
        f"<< /Length {len(ops)} >>\nstream\n{ops}\nendstream",
        "<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>",
    ]
    data = bytearray(b"%PDF-1.4\n")
    offsets = [0]
    for index, obj in enumerate(objects, 1):
        offsets.append(len(data))
        data.extend(f"{index} 0 obj\n{obj}\nendobj\n".encode())
    start = len(data)
    refs = "".join(f"{offset:010} 00000 n \n" for offset in offsets[1:])
    data.extend(f"xref\n0 6\n0000000000 65535 f \n{refs}trailer\n<< /Size 6 /Root 1 0 R >>\n"
                f"startxref\n{start}\n%%EOF".encode())
    return bytes(data)


class Reply(io.BytesIO):
    def __init__(self, data, url):
        super().__init__(data)
        self.url = url
        self.headers = Message()
        self.headers["Content-Length"] = str(len(data))

    def geturl(self):
        return self.url


@unittest.skipUnless(shutil.which("pdftotext"), "Poppler needed for opening-page identity")
class OfficialRenditions(unittest.TestCase):
    def test_checksum_and_identity_remain_distinct(self):
        b = pdf(["The Sample Act, 2025", "Act No. 5 of 2025", "As on the 6th October, 2025"])
        url = "https://indiacode.gov.in/server/api/core/bitstreams/00000000-0000-0000-0000-000000000005/content"
        identity = {"title": "The Sample Act", "year": 2025, "act_number": 5, "as_on": "2025-10-06"}
        observed = hashlib.sha256(b).hexdigest()
        wrong = {"bytes": len(b)+10, "checksum": {"checkSumAlgorithm": "MD5", "value": "0"*32}}
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp)
            f = lambda u: Reply(b, u)
            doc = acts.fetch_pdf(url, path, f, False, wrong, identity=identity)
            self.assertEqual(doc["verification"], "official_rendition_title_checked")
            self.assertEqual(doc["sha256"], observed)
            self.assertEqual(len(doc["source_metadata_differences"]), 2)
            with self.assertRaisesRegex(ValueError, "DSpace size mismatch"):
                acts.fetch_pdf(url, path, f, False, wrong)
            with self.assertRaisesRegex(ValueError, "do not verify"):
                acts.fetch_pdf(url, path, f, False, wrong, {**identity, "act_number": 6})
            with self.assertRaisesRegex(ValueError, "do not verify"):
                acts.fetch_pdf(url, path, f, True, wrong, {**identity, "act_number": 6})
            candidate = next((path / "review" / "receipts").rglob("*.json"))
            self.assertEqual(json.loads(candidate.read_text())["verification"], "identity_unverified")
            self.assertEqual((path / "review" / "pdf" / (observed + ".pdf")).read_bytes(), b)
            with self.assertRaisesRegex(ValueError, "consolidation date"):
                acts.fetch_pdf(url, path, f, False, wrong, {**identity, "as_on": "2025-10-07"})

    def test_scanned_attachment_does_not_prevent_other_language_extraction(self):
        with tempfile.TemporaryDirectory() as tmp:
            dest = Path(tmp)
            pdfs = dest / "pdf"
            pdfs.mkdir()
            docs = []
            for lines in ([], ["The readable attachment"]):
                b = pdf(lines)
                digest = hashlib.sha256(b).hexdigest()
                (pdfs / f"{digest}.pdf").write_bytes(b)
                docs.append({"sha256": digest})
            acts.save_json(dest / "records" / (acts.key_for("item") + ".json"), {"attachments": docs})
            with self.assertRaisesRegex(ValueError, "no extractable text"):
                acts.extract_text(dest, "item", shutil.which("pdftotext"))
            self.assertTrue((dest / "text" / (docs[1]["sha256"] + ".txt")).is_file())
            self.assertTrue((dest / "text_failures" / (docs[0]["sha256"] + ".json")).is_file())

    def test_gazette_recovery_label_and_shards(self):
        selected = json.loads((acts.ROOT/"data/act_texts/selected_editions.jsonl").read_text().splitlines()[0])
        g = selected["gazette_edition"]
        b = pdf([g["title"], f"No. {g['act_number']} of {g['year']}"])
        def fetch(url):
            if url != g["urls"][0]:
                raise OSError("origin unavailable")
            return Reply(b, url)
        with tempfile.TemporaryDirectory() as tmp:
            dest = Path(tmp)
            self.assertEqual(acts.collect_official(selected, dest, fetch, False), "downloaded")
            rec = json.loads(next((dest/"records").glob("*.json")).read_text())
            self.assertEqual(rec["attachments"][0]["verification"], "official_gazette_title_checked")
            self.assertEqual(rec["attachments"][0]["edition"], g["label"])
            self.assertTrue(rec["unresolved_originals"])
            self.assertTrue(rec["attempt_errors"])
            acts.extract_text(dest, selected["id"], shutil.which("pdftotext"))
            self.assertEqual(len(list((dest/"text").glob("*.txt"))), 1)
        self.assertEqual(acts.parse_part("12/12"), (12, 12))

    def test_prior_artifact_revalidates_identity_and_recovers_from_damaged_pdfs(self):
        url = "https://indiacode.gov.in/server/api/core/bitstreams/00000000-0000-0000-0000-000000000005/content"
        raw = pdf(["THE SAMPLE ACT, 2025", "ACT NO. 5 OF 2025"])
        metadata = {"bytes": len(raw) + 4}
        identity = {"title": "The Sample Act, 2025", "act_number": "5", "year": "2025"}
        with tempfile.TemporaryDirectory() as tmp:
            old, new = Path(tmp) / "old", Path(tmp) / "new"
            first = acts.fetch_pdf(url, old, lambda u: Reply(raw, u), False, metadata, identity)
            def offline(url):
                self.fail("valid prior bytes should avoid a second HTTP transfer")
            again = acts.fetch_pdf(url, new, offline, False, metadata, identity, prior_cache=old)
            self.assertEqual(again["retrieved_at"], first["retrieved_at"])
            self.assertEqual(again["identity"]["evidence"]["language"], "en")
            self.assertIn("revalidated_at", again)
            with self.assertRaisesRegex(ValueError, "do not verify"):
                acts.fetch_pdf(url, Path(tmp) / "changed", lambda u: Reply(raw, u), False, metadata,
                               {**identity, "act_number": "6"}, prior_cache=old)
            (old / "pdf" / (first["sha256"] + ".pdf")).write_bytes(b"damaged")
            restored = acts.fetch_pdf(url, Path(tmp) / "repair", lambda u: Reply(raw, u), False,
                                      metadata, identity, prior_cache=old)
            self.assertNotIn("revalidated_at", restored)


if __name__ == "__main__":
    unittest.main()
