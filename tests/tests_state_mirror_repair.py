import hashlib
import io
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from scripts import state_mirror_repair as repair


class StateMirrorTests(unittest.TestCase):
    def test_skips_previously_verified_and_requires_exact_official_bytes(self):
        uid = "aaaaaaaa-bbbb-cccc-dddd-eeeeeeeeeeee"
        old = "https://indiacode.gov.in/server/api/core/bitstreams/bbbbbbbb-bbbb-cccc-dddd-eeeeeeeeeeee/content"
        url = f"https://indiacode.gov.in/server/api/core/bitstreams/{uid}/content"
        item = dict(id=uid, title="Act", jurisdiction="West Bengal")
        prior = dict(pdf_status="partial", pdfs=[{"original_url": old,"sha256":"0"*64,"text_available":True}])
        b=b"%PDF-1.4\nexample\n%%EOF"
        sha=hashlib.sha256(b).hexdigest()
        asset={"filename":"official.pdf","bytes":len(b),"checksum":{"checkSumAlgorithm":"MD5","value":hashlib.md5(b).hexdigest()}}
        with tempfile.TemporaryDirectory() as temp, patch.object(repair,"dspace_attachments",return_value={old:asset,url:asset}):
            dest=Path(temp)
            def extractor(cache, source_hash, program):
                path=cache/"text";path.mkdir(exist_ok=True)
                (path/(source_hash+".json")).write_text(json.dumps({"text_sha256":"1"*64}))
            indexes={"West Bengal":{len(b):[("state/english/West_Bengal/2015/renamed.pdf","lfs_sha256",sha)]}}
            with patch.object(repair,"extract_pdf_text", side_effect=extractor):
                row=repair.recover(item,prior,dest,indexes,None,lambda _:io.BytesIO(b),"pdftotext")
            self.assertEqual(len(row["members"]),1)
            self.assertEqual(row["members"][0]["status"],"publisher_original_verified")
            self.assertEqual(row["members"][0]["sha256"],sha)
            for key, candidate, expected in (("tampered","state/english/West_Bengal/2015/renamed.pdf", b[:-1]+b"x"),
                                            ("misfiled","state/english/Bihar/2015/renamed.pdf", b)):
                with self.subTest(case=key):
                    index={"West Bengal":{len(b):[(candidate,"lfs_sha256",sha)]}}
                    bad=repair.recover(item,prior,dest/key,index,None,lambda _:io.BytesIO(expected),"pdftotext")
                    self.assertEqual(bad["members"][0]["status"],"no_candidate_passed_verification")
        with patch.object(repair,"dspace_attachments",side_effect=AssertionError("unnecessary request")):
            out=repair.recover(item,{**prior,"pdf_status":"downloaded"},Path("."),{},None,None,None)
            self.assertEqual(out["repair_status"],"already_retrieved")

    def test_join_counts_unique_bytes_and_preserves_review_gap(self):
        a={"jurisdiction":"Bihar","prior_pdfs":[{"sha256":"x","text_available":True}],"members":[]}
        b={"jurisdiction":"Assam","prior_pdfs":[],"members":[{"status":"publisher_original_verified","sha256":"x","text_sha256":"t"}]}
        c={"jurisdiction":"Goa","prior_pdfs":[],"members":[{"status":"no_candidate_passed_verification"}]}
        summary=repair.summaries([a,b,c])
        self.assertEqual(summary["distinct_verified_pdf_objects"],1)
        self.assertEqual(summary["previously_uncovered_acts_recovered"],1)
        self.assertEqual(summary["acts_still_without_verified_pdf"],1)
        self.assertEqual(summary["exact_original_objects_already_in_direct_capture"],1)
