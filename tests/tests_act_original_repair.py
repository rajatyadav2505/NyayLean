import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from act_original_repair import select_gaps


class BoundedOriginalRepair(unittest.TestCase):
    def test_only_transient_unlisted_items_can_trigger_another_request(self):
        timeout = {"item": "a", "source_error": "The handshake operation timed out", "listed": []}
        rows = [timeout, {"item":"b","source_error": "invalid metadata", "listed":[]},
                {"item":"c","source_error": None, "listed":[{"status":"no_mirror_candidate"}]}]
        self.assertEqual(select_gaps(rows), [timeout])
        with self.assertRaisesRegex(ValueError, "20"):
            select_gaps([timeout]*21)
        with self.assertRaisesRegex(ValueError, "contains attachments"):
            select_gaps([{**timeout, "listed":[{"status":"publisher_original_verified"}]}])
