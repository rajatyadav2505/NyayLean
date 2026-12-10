import hashlib
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from scripts import central_official_editions as alt


class CentralEditionTests(unittest.TestCase):
    def test_requires_title_number_date_and_body_on_same_page(self):
        act = dict(printed_title="The Sample Act, 2017", number_markers=["4 of 2018"], date_markers=["5th January 2018"],
                   clauses=["are hereby repealed"])
        body="THE SAMPLE ACT, 2017\nACT NO. 4 OF 2018. [5th January, 2018.] §2 x are hereby repealed."
        valid=alt.proof(body, {}, act, 3)
        self.assertEqual(valid["page"],3)
        for old,new in [("SAMPLE","OTHER"),("4 OF 2018","2 OF 2018"),("January","June"),("are hereby","were")]:
            self.assertIsNone(alt.proof(body.replace(old,new),{},act,3))
        for url in ["http://indiacode.gov.in/", "https://example.org/x","https://sclsc.gov.in@evil.org/x"]:
            with self.assertRaises(ValueError):
                alt.publisher_url(url)

    def test_registry_and_byte_receipt(self):
        data=json.loads(alt.REGISTER.read_bytes())
        ids={r["id"]:r for r in alt.read_rows(alt.INVENTORY)}
        for row in data["acts"]:
            self.assertEqual(ids[row["item"]]["act_year"],row["enactment_year"])
            for source in row["editions"]: self.assertEqual(alt.publisher_url(source["url"]),source["url"])
        row=data["acts"][0];source=row["editions"][0]
        b=b"%PDF-1.5 fake\n%%EOF"; sha=hashlib.sha256(b).hexdigest()
        page=" ".join([row["printed_title"],row["number_markers"][0],row["date_markers"][0],row["clauses"][0]])
        def mocked(url, dest, *args, **kwargs):
            (dest/"pdf").mkdir();(dest/"pdf"/(sha+".pdf")).write_bytes(b)
            return dict(sha256=sha,bytes=len(b),final_url=url,retrieved_at="2026-12-10")
        with tempfile.TemporaryDirectory() as work, patch.object(alt,"fetch_pdf",side_effect=mocked),patch.object(alt,"read_pdf",return_value=(3,["","",page],"fixture")):
            r=alt.check_source(source,row,Path(work),None)
            self.assertEqual(r["pdf_sha256"],sha)
            self.assertFalse(r["dspace_original_verified"])
            self.assertEqual(r["page_evidence"][0]["page"],3)
            self.assertEqual(Path(work,"text",sha+".txt").read_text(),page)
