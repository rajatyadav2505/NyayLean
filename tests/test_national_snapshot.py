import hashlib
import json
from pathlib import Path
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import national_snapshot as snapshot


class PublicationTests(unittest.TestCase):
    def test_partial_and_complete_publication(self):
        state = dict(id="0a4f8d5b-2be5-4d28-a688-3cba03e1b08a", title="Example", url="https://indiacode.gov.in/communities/example")
        central = dict(id="fdc16230-eaee-47f3-8511-9aa790a41dc9", title="Central", url="https://indiacode.gov.in/communities/central")
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            work = root / "work"
            snapshot.save(work / "jurisdictions.json", [central, state])
            def checkpoint(community, prefix, items):
                digest = hashlib.sha256(json.dumps(items, ensure_ascii=False).encode()).hexdigest()
                cid = f"fdf1fe52-c03c-4ed6-90ad-{prefix:012d}"
                snapshot.save(work / "checkpoints" / f"{cid}.json", dict(
                    id=cid, observed_utc="2026-12-10", records_sha256=digest, records=items))
                snapshot.save(work / "results" / f"{community['id']}.json", dict(
                    status="complete", collection_id=cid, count=len(items)))
            checkpoint(state, 1, [dict(id="a", jurisdiction="Example", title="Example Act")])
            partial = snapshot.publish(work, root / "partial", "1-1", "owner/repo")
            self.assertEqual(partial["state_ut_membership_records"], 1)
            self.assertFalse(partial["complete"])
            self.assertFalse((root / "partial/india-code/latest-complete.json").exists())
            self.assertIn("/runs/1-1/state_acts.jsonl", partial["urls"]["state_acts.jsonl"])
            checkpoint(central, 2, [])
            full = snapshot.publish(work, root / "full", "1-2", "owner/repo")
            self.assertTrue(full["complete"])
            self.assertTrue((root / "full/india-code/latest-complete.json").is_file())
            saved = next((work / "checkpoints").glob("*000000000001.json"))
            damaged = json.loads(saved.read_text())
            damaged["records"] = []
            snapshot.save(saved, damaged)
            with self.assertRaises(ValueError):
                snapshot.publish(work, root / "tampered", "1-3", "owner/repo")
