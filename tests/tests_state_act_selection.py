import hashlib
import json
from datetime import date
from pathlib import Path
import tempfile
import unittest

from scripts import state_act_selection as mod


class StateSelectionTests(unittest.TestCase):
    def test_dates_and_other_instrument_titles(self):
        cutoff = date(2026, 12, 10)
        for value, expected in ((None, "undated"), ("20260101", "invalid_date"), ("2025-02-29", "invalid_date"),
                                ("2026-12-11", "future_date"), ("2026-12-10", "eligible")):
            self.assertEqual(mod.date_status(value, cutoff), expected)
        self.assertEqual(mod.explicit_title_type("Export Promotion Policy, 2024"), "policy")
        self.assertEqual(mod.explicit_title_type("An Act, 2024 (draft stage of translated version)"), "draft")
        self.assertIsNone(mod.explicit_title_type("The Emergency Ordinance Repeal Act, 2024"))

    def test_snapshot_and_complete_single_collection(self):
        frozen = mod.selection(mod.SOURCE)
        for name, data in frozen.items():
            self.assertEqual(data, (mod.FROZEN / name).read_bytes())
        report = json.loads(frozen["coverage.json"])
        scopes = {row["jurisdiction"]: row for row in report["jurisdictions"]}
        self.assertEqual(report["selected_records"], sum(s["selected_for_download"] for s in scopes.values()))
        self.assertEqual(report["inventory_records"], sum(s["collection_records"] for s in scopes.values()))
        for scope in scopes.values():
            selected = [r for r in map(json.loads, frozen["selection.jsonl"].splitlines())
                        if r["jurisdiction"] == scope["jurisdiction"]]
            self.assertEqual([r["id"] for r in selected], scope["latest_candidate_ids"])
            self.assertTrue(all(r["enactment_date_as_catalogued"] == scope["latest_candidate_date"] for r in selected))
        full = mod.selection(mod.SOURCE, "  assam ")
        members = list(map(json.loads, full["selection.jsonl"].splitlines()))
        self.assertEqual({r["jurisdiction"] for r in members}, {"Assam"})
        self.assertEqual(len(members), scopes["Assam"]["collection_records"])
        with self.assertRaisesRegex(ValueError, "Choose an exact"):
            mod.selection(mod.SOURCE, "all")

    def test_tied_winners_are_deterministic(self):
        a = dict(id="a", enactment_date_as_catalogued="2026-01-01")
        b = dict(id="b", enactment_date_as_catalogued="2026-01-01")
        c = dict(id="c", enactment_date_as_catalogued="2025-12-31")
        self.assertEqual(mod.newest([b, c, a]), [a, b])
        self.assertEqual(mod.newest([]), [])

    def test_reconcile_empty_listing_or_reject_silent_omission(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            item = dict(id="one", title="Example Act", jurisdiction="Sample", url="https://indiacode.gov.in/items/one",
                        enactment_date_as_catalogued="2000-01-01")
            inventory = root / "inventory.jsonl"
            inventory.write_bytes(mod.jsonl([item]))
            summary = dict(part="1/1", attempted_records=1, inventory_sha256=hashlib.sha256(inventory.read_bytes()).hexdigest(),
                           unique_pdfs_in_cache=0, texts_in_cache=0, pdf_failures=1, text_failures=0,
                           partially_downloaded_records=0, records_with_empty_source_listing=1)
            (root / "summary.json").write_text(json.dumps(summary))
            with self.assertRaisesRegex(ValueError, "missing or unexpected"):
                mod.audit_capture(root, inventory, "1/1")
            (root / "failures").mkdir()
            path = root / "failures" / (hashlib.sha256(b"one").hexdigest() + ".json")
            path.write_text(json.dumps(dict(source=item, error="No original", stage="pdf", category="empty_source_listing")))
            mod.audit_capture(root, inventory, "1/1")
            outcome = json.loads((root / "outcomes.jsonl").read_bytes())
            self.assertEqual(outcome["pdf_status"], "empty_source_listing")
            self.assertEqual(outcome["pdfs"], [])

    def test_reconcile_documents_rejects_changed_pdf(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            item = dict(id="one", title="Example Act", jurisdiction="Sample", url="https://indiacode.gov.in/items/one",
                        enactment_date_as_catalogued="2000-01-01")
            inventory = root / "inventory.jsonl"
            inventory.write_bytes(mod.jsonl([item]))
            url = "https://indiacode.gov.in/server/api/core/bitstreams/example/content"
            url_key = hashlib.sha256(url.encode()).hexdigest()
            pdf, text = b"%PDF-1.4\nExample Act\n%%EOF\n", b"Example Act"
            digest = hashlib.sha256(pdf).hexdigest()
            receipt = dict(url=url, bytes=len(pdf), sha256=digest, verification="publisher_checksum")
            outputs = {
                f"editions/{url_key}/{digest}.json": receipt,
                "records/" + hashlib.sha256(b"one").hexdigest() + ".json":
                    dict(source=item, status="downloaded", attachments=[{**receipt, "original_url": url}]),
                f"text/{digest}.json": dict(pdf_sha256=digest, text_sha256=hashlib.sha256(text).hexdigest()),
                "summary.json": dict(part="1/1", attempted_records=1, inventory_sha256=hashlib.sha256(inventory.read_bytes()).hexdigest(),
                                     unique_pdfs_in_cache=1, texts_in_cache=1, pdf_failures=0, text_failures=0,
                                     partially_downloaded_records=0, records_with_empty_source_listing=0),
            }
            for name, data in outputs.items():
                file = root / name
                file.parent.mkdir(parents=True, exist_ok=True)
                file.write_text(json.dumps(data))
            (root / "pdf").mkdir()
            pdf_path = root / "pdf" / (digest + ".pdf")
            pdf_path.write_bytes(pdf)
            (root / "text" / (digest + ".txt")).write_bytes(text)
            mod.audit_capture(root, inventory, "1/1")
            self.assertEqual(json.loads((root / "outcomes.jsonl").read_bytes())["pdfs"][0]["original_url"], url)
            pdf_path.write_bytes(pdf[:-1] + b"x")
            with self.assertRaisesRegex(ValueError, "incorrect PDF"):
                mod.audit_capture(root, inventory, "1/1")
