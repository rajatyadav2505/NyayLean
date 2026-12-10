import importlib.util
import sys
import unittest
from pathlib import Path


SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"
sys.path.insert(0, str(SCRIPTS))
# The generator shares its filename with Python's built-in site module.
spec = importlib.util.spec_from_file_location("explorer_site", SCRIPTS / "site.py")
explorer = importlib.util.module_from_spec(spec)
spec.loader.exec_module(explorer)


class SourceRegisterTests(unittest.TestCase):
    def test_bihar_gazette_citations_link_only_the_reviewed_inventory_items(self):
        from status_register import status_register
        expected = {
            "329f31d3-f0a5-49f1-8d59-8f34c94c06d2": ("259", "12", 10),
            "7433fe6a-3091-4c24-b77c-8480deb6c6ff": ("29", "04", 5),
            "75de09aa-f0e4-45ea-9849-295b8c50a8df": ("1989", "06", 3),
        }
        inventory = {item["id"]: item for item in explorer.read_jsonl("data/india_code/state_acts.jsonl")
                     if item["jurisdiction"] == "Bihar" and item["id"] in expected}
        findings = [entry for entry in status_register([])["entries"] if entry.get("sourceRecordId") in expected]
        self.assertEqual({entry["sourceRecordId"] for entry in findings}, set(expected))
        links = {}
        for entry in findings:
            item = inventory[entry["sourceRecordId"]]
            listed, printed, page = expected[item["id"]]
            self.assertEqual((item["act_year"], item["act_number"], entry["jurisdiction"]), ("2024", listed, "Bihar"))
            self.assertEqual((entry["category"], entry["kind"]), ("conflict", "Conflicting source citations"))
            self.assertIn(f"field reads {listed}.", entry["summary"])
            self.assertIn(f"Bihar Act {printed} of 2024", entry["summary"])
            self.assertEqual(entry["sources"][0]["url"], item["url"])
            self.assertTrue(entry["sources"][1]["url"].endswith(f"#page={page}"))
            links[item["url"]] = [[entry["id"], entry["kind"], entry["provision"]]]
        rows = explorer.register(status_entries=findings)["records"]
        self.assertEqual({row[3]: row[6] for row in rows if len(row) > 6 and row[6]}, links)

    def test_sci_listings_open_the_exact_verified_original(self):
        receipts = {row["id"]: row for row in explorer.read_jsonl("data/sci/receipts/documents.jsonl")}
        rows = explorer.register()["records"]
        for name in ("landmarks", "latest_judgments", "latest_orders"):
            listings = list(explorer.read_jsonl(f"data/sci/{name}.jsonl"))
            detail = "sci " + name.replace("_", " ") + " · "
            links = [(row[1], row[3]) for row in rows if row[2].startswith(detail)]
            expected = [(item["title"], receipts.pop(item["id"])["url"]) for item in listings]
            self.assertEqual(links, expected)
        self.assertFalse(receipts)

    def test_same_finding_on_exact_central_act_records(self):
        entries = [{"id": "repeal-119", "kind": "Partial repeal", "provision": "CGST section 174"}]
        rows = explorer.register(status_entries=entries)["records"]
        tagged = [row for row in rows if len(row) > 6 and row[6]]
        self.assertGreaterEqual(len(tagged), 3)
        self.assertTrue(all("central excise act" in row[1].lower() for row in tagged))
        self.assertTrue(all(row[6] == [["repeal-119", "Partial repeal", "CGST section 174"]] for row in tagged))
        self.assertTrue(any("india code central acts" in row[2] for row in tagged))
        self.assertTrue(any("central directory" in row[2] for row in tagged))

    def test_index_scopes_and_act_records(self):
        rows = explorer.register()["records"]
        acts = [row for row in rows if row[0] == "Act"]
        self.assertFalse(any("/collections/" in row[3] or "/communities/" in row[3] for row in acts))
        for name, inventory in (("central", "central_acts"), ("state", "state_acts")):
            items = list(explorer.read_jsonl("data/india_code/" + inventory + ".jsonl"))
            captured = {row[3]: row for row in acts if row[2].startswith("india code " + name + " acts")}
            self.assertEqual(set(captured), {item["url"] for item in items})
            for item in items:
                detail = captured[item["url"]][2]
                self.assertIn(item["jurisdiction"], detail)
                if item.get("enactment_date_as_catalogued"):
                    self.assertIn(item["enactment_date_as_catalogued"], detail)
