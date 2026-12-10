import hashlib
from io import BytesIO
import json
import sys
import unittest
from pathlib import Path
from unittest.mock import patch
from zipfile import ZipFile

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from act_original_repair import archived_shards, select_gaps


class BoundedOriginalRepair(unittest.TestCase):
    def test_original_archive_authenticates_a_failed_shards_gap_and_both_hashes(self):
        row = {"item": "a", "source_error": "connection timed out", "listed": []}
        ledger = (json.dumps(row) + "\n").encode()
        source = {"id": 42, "head_sha": "a" * 40}
        job = {"name": "Verify shard 5 of 12", "status": "completed", "conclusion": "failure"}
        for damaged in (None, "archive", "ledger"):
            with self.subTest(damaged=damaged):
                summary = {"part": "5/12", "ledger_sha256": hashlib.sha256(ledger).hexdigest()}
                buffer = BytesIO()
                with ZipFile(buffer, "w") as archive:
                    archive.writestr("summary.json", json.dumps(summary))
                    archive.writestr("originals.jsonl", ledger + (b" " if damaged == "ledger" else b""))
                body = buffer.getvalue()
                digest = "0" * 64 if damaged == "archive" else hashlib.sha256(body).hexdigest()
                artifact = {"name": "verified-originals-shard-5", "id": 100, "workflow_run": source,
                            "digest": "sha256:" + digest, "expired": False}

                def download(command, *, stdout, check):
                    self.assertEqual(command[-1], "repos/rajatyadav2505/NyayLean/actions/artifacts/100/zip")
                    stdout.write(body)

                with patch("state_act_receipts.subprocess.run", side_effect=download):
                    if damaged:
                        with self.assertRaisesRegex(ValueError, "digest mismatch|SHA-256 mismatch"):
                            archived_shards(source, [job], [artifact])
                    else:
                        result, = archived_shards(source, [job], [artifact])
                        self.assertEqual(result["conclusion"], "failure")
                        self.assertEqual(select_gaps(result["rows"]), [row])

    def test_only_transient_unlisted_items_can_trigger_another_request(self):
        timeout = {"item": "a", "source_error": "The handshake operation timed out", "listed": []}
        rows = [timeout, {"item":"b","source_error": "invalid metadata", "listed":[]},
                {"item":"c","source_error": None, "listed":[{"status":"no_mirror_candidate"}]}]
        self.assertEqual(select_gaps(rows), [timeout])
        with self.assertRaisesRegex(ValueError, "20"):
            select_gaps([timeout]*21)
        with self.assertRaisesRegex(ValueError, "contains attachments"):
            select_gaps([{**timeout, "listed":[{"status":"publisher_original_verified"}]}])
