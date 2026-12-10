import hashlib
import io
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import act_mirror as mirror


class OriginalMirror(unittest.TestCase):
    def test_both_publisher_and_pinned_mirror_checks_are_mandatory(self):
        data = b"%PDF-1.4\nexample\n%%EOF"
        uid = "aaaaaaaa-bbbb-cccc-dddd-eeeeeeeeeeee"
        view = f"https://indiacode.gov.in/server/api/core/bitstreams/{uid}/content"
        size, sha, md5 = len(data), hashlib.sha256(data).hexdigest(), hashlib.md5(data).hexdigest()
        row = dict(item=uid, bitstream=uid, mirror_path="central/hindi/1900/1_The_Act/H1900-01.pdf",
                   lfs_sha256=sha, publisher_md5=md5, title="Sample Act", bytes=size)
        asset = {"filename":"H1900-01.pdf","bytes":size,"checksum":{"checkSumAlgorithm":"MD5","value":md5}}
        with tempfile.TemporaryDirectory() as tmp, patch.object(mirror, "dspace_attachments", return_value={view: asset}):
            dest = Path(tmp)
            receipt = mirror.retrieve(row, dest, None, lambda url: io.BytesIO(data))
            self.assertEqual(receipt["observed_sha256"], sha)
            self.assertEqual(receipt["canonical_attachment"], view)
            self.assertEqual((dest / "pdf" / (sha + ".pdf")).read_bytes(), data)
            ordinary = {k: v for k, v in row.items() if k != "lfs_sha256"}
            oid = hashlib.sha1(b"blob " + str(len(data)).encode() + b"\0" + data).hexdigest()
            receipt = mirror.retrieve({**ordinary, "git_blob_sha1": oid}, dest, None, lambda u: io.BytesIO(data))
            self.assertEqual(receipt["mirror_object"], {"git_blob_sha1": oid})
            self.assertEqual(receipt["observed_sha256"], sha)
            with self.assertRaises(ValueError):
                mirror.retrieve({**ordinary, "git_blob_sha1": "0"*40}, dest, None, lambda u: io.BytesIO(data))
            for field, value in (("lfs_sha256", "0"*64), ("publisher_md5", "0"*32), ("bytes", size+1)):
                with self.subTest(field=field), self.assertRaises(ValueError):
                    mirror.retrieve({**row, field: value}, dest / field, None, lambda url: io.BytesIO(data))
                self.assertFalse(list((dest / field).rglob("*.pdf")))
            with self.assertRaises(ValueError):
                mirror.retrieve(row, dest / "changed", None, lambda url: io.BytesIO(data.replace(b"example", b"changed")))
