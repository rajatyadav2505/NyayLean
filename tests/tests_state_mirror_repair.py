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

    def test_pagination_accepts_equivalent_pinned_scope(self):
        prefix=("state","english","West_Bengal")
        endpoint=repair.TREE+"/state/english/West_Bengal"
        for url in (endpoint+"?cursor=x",repair.TREE+"/state%2Fenglish%2FWest_Bengal?cursor=x",
                    repair.TREE+"?path=state%2Fenglish%2FWest_Bengal&cursor=x"):
            self.assertTrue(repair.valid_tree_page(url, endpoint, prefix),url)
        self.assertFalse(repair.valid_tree_page(repair.TREE+"?path=state/english/Bihar",endpoint,prefix))
        self.assertFalse(repair.valid_tree_page(endpoint.replace("huggingface.co","example.com"),endpoint,prefix))
        for other in (
            endpoint + "?path=state%2Fenglish%2FBihar&cursor=x",
            repair.TREE + "?path=state%2Fenglish%2FWest_Bengal&path=state%2Fenglish%2FBihar",
            endpoint.replace(repair.MIRROR_REVISION, "main") + "?cursor=x",
            endpoint.replace(repair.MIRROR_REPO, "different/repo") + "?cursor=x",
        ):
            with self.subTest(url=other):
                self.assertFalse(repair.valid_tree_page(other, endpoint, prefix))

    def test_index_follows_encoded_next_link_and_rejects_repeated_cursor_under_an_alias(self):
        scope = "state/english/West_Bengal"
        subpath = "state%2Fenglish%2FWest_Bengal"
        initial = f"{repair.TREE}/{scope}?recursive=true&limit=1000"
        next_page = f"{repair.TREE}/{subpath}?cursor=abc%3D&recursive=true"
        alias = f"{repair.TREE}?recursive=true&path={subpath}&cursor=abc%3d"
        hindi = initial.replace("/english/", "/hindi/")

        def page(rows, link=None):
            response = io.BytesIO(json.dumps(rows).encode())
            response.headers = {"Link": f'<{link}>; rel="next"'} if link else {}
            return response

        pdf = {"type": "file", "path": scope + "/2022/act.pdf", "size": 123, "oid": "a" * 40}
        feeds = {initial: page([], next_page), next_page: page([pdf]), hindi: page([])}
        index = repair.index_state("West Bengal", feeds.__getitem__)
        self.assertEqual(index[123], [(pdf["path"], "git_blob_sha1", pdf["oid"])])
        feeds = {initial: page([], next_page), next_page: page([], alias)}
        with self.assertRaisesRegex(ValueError, "repeated pinned mirror pagination"):
            repair.index_state("West Bengal", feeds.__getitem__)

    def test_retry_recovers_from_catalogued_year_even_if_wide_tree_unavailable(self):
        uid="bbbbbbbb-cccc-dddd-eeee-ffffffffffff"
        url=f"https://indiacode.gov.in/server/api/core/bitstreams/{uid}/content"
        data=b"%PDF-1.4\nsource\n%%EOF"
        sha=hashlib.sha256(data).hexdigest()
        md5=hashlib.md5(data).hexdigest()
        src=dict(id=uid,title="West Bengal Act 2022",act_year="2022",jurisdiction="West Bengal",enactment_date_as_catalogued="2025-04-30")
        assets={url:dict(filename="example.pdf",bytes=len(data),checksum=dict(checkSumAlgorithm="MD5",value=md5))}
        def index_call(jurisd, fetch, year=None):
            if year=="2022":
                return {len(data):[("state/english/West_Bengal/2022/old.pdf","lfs_sha256",sha)]}
            if not year: raise AssertionError("wide listing was unnecessary")
            return {}
        with tempfile.TemporaryDirectory() as tmp, patch.object(repair,"dspace_attachments",return_value=assets), patch.object(repair,"index_state",side_effect=index_call), patch.object(repair,"extract_pdf_text",side_effect=OSError("unavailable in test")):
            out=repair.recover(src,dict(pdf_status="retrieval_or_verification_failed",pdfs=[]),Path(tmp),{},None,lambda _:io.BytesIO(data),None,date_scoped=True)
        self.assertEqual(out["mirror_years_checked"],["2022","2025"])
        self.assertEqual(out["members"][0]["status"],"publisher_original_verified")

    def test_python_native_extraction_preserves_page_breaks_hash_and_blank_list(self):
        import sys
        from types import SimpleNamespace
        fake=SimpleNamespace(__version__="fixture",PdfReader=lambda _:SimpleNamespace(
            pages=[SimpleNamespace(extract_text=lambda:"Act"),SimpleNamespace(extract_text=lambda:"")]))
        with tempfile.TemporaryDirectory() as tmp, patch.dict(sys.modules, {"pypdf":fake}):
            folder=Path(tmp); sha="a"*64
            repair.extract_native(folder,sha,None)
            text=(folder/'text'/(sha+'.txt')).read_bytes()
            info=json.loads((folder/'text'/(sha+'.json')).read_bytes())
            self.assertEqual(text,b"Act\f\f")
            self.assertEqual(info["text_sha256"],hashlib.sha256(text).hexdigest())
            self.assertEqual(info["pages_without_text"],[2])
