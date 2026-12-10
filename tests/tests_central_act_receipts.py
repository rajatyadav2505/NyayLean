import hashlib
import json
from pathlib import Path
import tempfile
import unittest

from scripts import central_act_receipts as receipts


class CentralReceiptTests(unittest.TestCase):
    def test_union_distinguishes_act_original_file_and_text(self):
        inventory = [dict(id=i, title=i, url="https://indiacode.gov.in/items/" + i) for i in ("a", "b", "c")]
        one = dict(sha256="1", bytes=40, text_sha256="2", text_bytes=6, original_url="source-A", bitstream="A")
        two = {**one, "original_url": "source-B", "bitstream": "B"}
        a = dict(outcome="downloaded", attachments=[one])
        b = dict(outcome="partial", attachments=[two])
        fail = dict(outcome="failed", attachments=[])
        _, counts = receipts.joined(inventory, {1: {"a": a, "b": fail, "c": fail}, 2: {"a": a, "b": b}})
        self.assertEqual(counts["unique_verified_pdf_objects"], 1)
        self.assertEqual(counts["acts_with_verified_pdf"], 2)
        self.assertEqual(counts["unique_item_source_pdf_associations"], 2)
        self.assertEqual(counts["verified_item_dspace_bitstream_pairs"], 2)
        self.assertEqual(counts["acts_without_pdf_and_pending_or_unavailable_evidence"], 1)
        self.assertEqual(counts["distinct_derived_text_objects"], 1)

    def test_rechecks_each_file_and_checksum(self):
        with tempfile.TemporaryDirectory() as tmp:
            dest = Path(tmp)
            row = dict(id="item", title="Act", url="https://indiacode.gov.in/items/item")
            pdf, text = b"%PDF-1.4\nexample\n%%EOF", b"Example"
            sha, textsha = hashlib.sha256(pdf).hexdigest(), hashlib.sha256(text).hexdigest()
            url = "https://indiacode.gov.in/server/api/core/bitstreams/eff46afa-35c5-4c5a-b2dd-1cbae23cb861/content"
            receipt = dict(url=url, sha256=sha, bytes=len(pdf), verification="publisher_checksum",
                           source_metadata={"checksum": {"checkSumAlgorithm": "MD5", "value": hashlib.md5(pdf).hexdigest()}})
            summary = dict(part="1/12", inventory_sha256="0"*64, attempted_records=1, downloaded_records=1, cached_records=0,
                           partially_downloaded_records=0, pdf_failures=0, text_failures=0, unique_pdfs_in_cache=1, texts_in_cache=1,
                           pdf_bytes_in_cache=len(pdf), text_bytes_in_cache=len(text), attachment_checks={"publisher_checksum": 1})
            dirs = {f"records/{receipts.key_for(row['id'])}.json":dict(source=row, status="downloaded", attachments=[receipt]),
                    f"editions/{receipts.key_for(url)}/{sha}.json":receipt, "summary.json":summary,
                    f"text/{sha}.json":dict(pdf_sha256=sha, text_sha256=textsha)}
            for name, obj in dirs.items():
                path = dest/name
                path.parent.mkdir(exist_ok=True, parents=True)
                path.write_text(json.dumps(obj))
            (dest/"pdf").mkdir()
            path = dest/"pdf"/(sha+".pdf")
            path.write_bytes(pdf)
            (dest/"text"/(sha+".txt")).write_bytes(text)
            result = receipts.capture(dest, [row], 1, "0"*64)
            self.assertEqual(result["item"]["attachments"][0]["bitstream"], "eff46afa-35c5-4c5a-b2dd-1cbae23cb861")
            path.write_bytes(pdf[:-1]+b"0")
            with self.assertRaisesRegex(ValueError, "PDF bytes"):
                receipts.capture(dest, [row], 1, "0"*64)
