import json
import sys
import tempfile
import unittest
from pathlib import Path
from urllib.parse import parse_qs, urlsplit
from uuid import UUID

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import india_code as ic


class DirectoryTests(unittest.TestCase):
    def setUp(self):
        self.community = str(UUID(int=1))
        self.collection = str(UUID(int=2))
        self.ids = [str(UUID(int=i)) for i in (3, 4)]

    def fetch(self, url):
        parts = urlsplit(url)
        params = parse_qs(parts.query)
        size = int(params["size"][0])
        page = int(params["page"][0])
        if parts.path.endswith("/top"):
            key, rows = "communities", [dict(uuid=self.community, name="CENTRAL", handle="10/1")]
        elif parts.path.endswith("/collections"):
            key, rows = "collections", [dict(uuid=self.collection, name="Acts")]
        else:
            key = "items"
            rows = [dict(uuid=uid, name="Act", handle=f"10/{i}", metadata={}) for i, uid in enumerate(self.ids)]
            self.assertEqual(params["scope"], [self.collection])
        return dict(_embedded={key: rows[page * size:(page + 1) * size]}, page=dict(number=page,
                     totalElements=len(rows), totalPages=(len(rows) + size - 1) // size))

    def test_catalogue_scope_pagination_checkpoint(self):
        with tempfile.TemporaryDirectory() as workspace:
            base = Path(workspace)
            ic.collect(base / "full", "all", size=1, fetch=self.fetch, checkpoint=base / "cache")
            rows = [json.loads(line) for line in (base / "full/central_acts.jsonl").read_text().splitlines()]
            self.assertEqual([r["id"] for r in rows], self.ids)
            self.assertIsNone(rows[0]["act_year"])
            self.assertEqual((base / "full/state_acts.jsonl").read_bytes(), b"")
            ic.collect(base / "resume", "all", size=1, fetch=self.fetch, checkpoint=base / "cache")
            self.assertEqual((base / "full/central_acts.jsonl").read_bytes(),
                             (base / "resume/central_acts.jsonl").read_bytes())

    def test_repeated_id_rejects_whole_snapshot(self):
        self.ids[1] = self.ids[0]
        with tempfile.TemporaryDirectory() as workspace:
            output = Path(workspace) / "capture"
            with self.assertRaisesRegex(ValueError, "duplicate"):
                ic.collect(output, "central", size=1, fetch=self.fetch)
            self.assertFalse(output.exists())

    def test_sample_keeps_source_denominator(self):
        def search(url):
            params = parse_qs(urlsplit(url).query)
            self.assertEqual(params["sort"], ["dc.date.issued,DESC"])
            self.assertEqual(params["scope"], [self.collection])
            row = dict(uuid=self.ids[0], name="Act", handle="10/4", metadata={})
            return {"_embedded": {"searchResult": {"page": {"totalElements": 900},
                    "_embedded": {"objects": [{"_embedded": {"indexableObject": row}}]}}}}
        rows, total = ic.sample_rows(self.collection, "Example State", 1, search)
        self.assertEqual(total, 900)
        self.assertEqual(rows[0]["jurisdiction"], "Example State")


if __name__ == "__main__":
    unittest.main()
