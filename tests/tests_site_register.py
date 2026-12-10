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
