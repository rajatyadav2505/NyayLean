import hashlib
import io
import json
import sys
import tempfile
import unittest
from email.message import Message
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import act_texts


PAGE = "https://www.indiacode.nic.in/handle/123456789/123"
PDF = "https://www.indiacode.nic.in/bitstream/123456789/123/1/act.pdf"
HINDI = "https://www.indiacode.nic.in/bitstream/123456789/123/2/hindi.pdf"
ROW = {"id": "123456789/123", "title": "Sample Act", "url": PAGE}
LINKS = f"""<a href="{PDF}">Act</a><button onclick="window.open('{HINDI}')">Hindi</button>
<a href="/bitstream/123456789/444/1/other.pdf">Other Act</a>
<a href="https://example.org/bitstream/123456789/123/1/other.pdf">Unrelated</a>""".encode()


class Response(io.BytesIO):
    def __init__(self, data, url):
        super().__init__(data)
        self.url = url
        self.headers = Message()
        self.headers["Content-Length"] = str(len(data))

    def geturl(self):
        return self.url


class ActTextsTest(unittest.TestCase):
    def test_resume_after_partial_failure_and_refresh(self):
        payload = b"%PDF-1.5\nfixture\n%%EOF"
        docs = {PAGE: LINKS, PDF: payload, HINDI: b"<html>error</html>"}
        requests = []

        def fetch(url):
            requests.append(url)
            return Response(docs[url], url)

        with tempfile.TemporaryDirectory() as tmp:
            dest = Path(tmp)
            with self.assertRaisesRegex(ValueError, "did not return a PDF"):
                act_texts.collect(ROW, dest, fetch, False)
            self.assertFalse((dest / "records").exists())
            self.assertEqual(len(list((dest / "urls").glob("*.json"))), 1)
            docs[HINDI] = payload
            requests.clear()
            self.assertEqual(act_texts.collect(ROW, dest, fetch, False), "downloaded")
            self.assertEqual(requests, [PAGE, HINDI])
            requests.clear()
            self.assertEqual(act_texts.collect(ROW, dest, fetch, False), "cached")
            self.assertEqual(requests, [])
            next((dest / "pdf").glob("*.pdf")).write_bytes(b"tampered")
            self.assertEqual(act_texts.collect(ROW, dest, fetch, False), "downloaded")
            docs[PDF] = b"%PDF-1.5\nnew edition\n%%EOF"
            self.assertEqual(act_texts.collect(ROW, dest, fetch, True), "downloaded")
            self.assertEqual(len(list((dest / "pdf").glob("*.pdf"))), 2)
            versions = list((dest / "editions" / act_texts.key_for(PDF)).glob("*.json"))
            self.assertEqual(len(versions), 2)
            record = json.loads(next((dest / "records").glob("*.json")).read_text())
            self.assertEqual({item['url'] for item in record['attachments']}, {PDF, HINDI})

    def test_dspace_original_paginated_and_source_checksum(self):
        item = "1160b94f-e0b1-43a8-bdef-09578ac7b54d"
        bundle = "db70ff24-1ca2-483a-8ac7-80f69d9ba412"
        thumbnail = "0c0cbe30-970a-4152-9f57-1cf0917ca61a"
        asset = "1de388a0-2d01-4bd4-bb84-0de40714f5dc"
        api = "https://indiacode.gov.in/server/api/core"
        url = f"{api}/bitstreams/{asset}/content"
        pdf = b"%PDF-1.5\nfixture\n%%EOF"
        file = {"uuid": asset, "name": "a2025-19.pdf", "bundleName": "ORIGINAL",
                "sizeBytes": len(pdf), "_links": {"content": {"href": url}},
                "checkSum": {"checkSumAlgorithm": "MD5", "value": "0" * 32}}
        endpoints = {
            f"{api}/items/{item}/bundles?size=100&page=0": {
                "page": {"number": 0, "totalPages": 2, "totalElements": 2},
                "_embedded": {"bundles": [{"name": "THUMBNAIL", "uuid": thumbnail}]}},
            f"{api}/items/{item}/bundles?size=100&page=1": {
                "page": {"number": 1, "totalPages": 2, "totalElements": 2},
                "_embedded": {"bundles": [{"name": "ORIGINAL", "uuid": bundle}]}},
            f"{api}/bundles/{bundle}/bitstreams?size=100&page=0": {
                "page": {"number": 0, "totalPages": 1, "totalElements": 1},
                "_embedded": {"bitstreams": [file]}},
        }
        row = {"id": item, "title": "Test", "url": f"https://indiacode.gov.in/items/{item}"}
        requests = []

        def fetch(request):
            requests.append(request)
            return Response(pdf if request == url else json.dumps(endpoints[request]).encode(), request)

        with tempfile.TemporaryDirectory() as tmp:
            dest = Path(tmp)
            with self.assertRaisesRegex(ValueError, "checksum mismatch"):
                act_texts.collect(row, dest, fetch, False)
            self.assertFalse(list((dest / "pdf").glob("*.pdf")))
            file["checkSum"]["value"] = hashlib.md5(pdf).hexdigest()
            self.assertEqual(act_texts.collect(row, dest, fetch, False), "downloaded")
            self.assertEqual(act_texts.collect(row, dest, None, False), "cached")

            # Revisit old receipts once to verify their attachment lists. Keep local PDF objects.
            receipt_path = next((dest / "records").glob("*.json"))
            prior = act_texts.read_json(receipt_path)
            del prior["verified_pagination"]
            act_texts.save_json(receipt_path, prior)
            requests.clear()
            self.assertEqual(act_texts.collect(row, dest, fetch, False), "downloaded")
            self.assertCountEqual(requests, endpoints.keys())
            self.assertEqual(act_texts.collect(row, dest, None, False), "cached")

            verified = receipt_path.read_bytes()
            endpoint = f"{api}/bundles/{bundle}/bitstreams?size=100&page=0"
            endpoints[endpoint]["page"]["totalElements"] = 2
            with self.assertRaisesRegex(ValueError, "observed 1 of 2"):
                act_texts.collect(row, dest, fetch, True)
            self.assertEqual(receipt_path.read_bytes(), verified)
            endpoints[endpoint]["_embedded"]["bitstreams"].append(file)
            with self.assertRaisesRegex(ValueError, "duplicate bitstreams ID"):
                act_texts.collect(row, dest, fetch, True)
            self.assertEqual(receipt_path.read_bytes(), verified)

    def test_wrong_handle_pdf_cannot_satisfy_a_record(self):
        with tempfile.TemporaryDirectory() as tmp, self.assertRaisesRegex(ValueError, "does not match"):
            act_texts.collect({**ROW, "pdf_url": PDF.replace("/123/1", "/999/1")},
                              Path(tmp), None, False)

    def test_only_the_reviewed_dspace_edition_satisfies_a_selection(self):
        item = "1160b94f-e0b1-43a8-bdef-09578ac7b54d"
        url = "https://indiacode.gov.in/server/api/core/bitstreams/1de388a0-2d01-4bd4-bb84-0de40714f5dc/content"
        pdf = b"%PDF-1.5\nreviewed English edition\n%%EOF"
        metadata = {"bytes": len(pdf), "checksum": {"checkSumAlgorithm": "MD5", "value": hashlib.md5(pdf).hexdigest()}}
        row = {"id": item, "url": f"https://indiacode.gov.in/items/{item}",
               "reviewed_edition": {"pdf_url": url, **metadata}}
        editions = {url: {**metadata, "filename": "english.pdf"}, HINDI: {"filename": "hindi.pdf"}}
        calls = []

        def fetch(request):
            calls.append(request)
            return Response(pdf, request)

        with tempfile.TemporaryDirectory() as tmp, patch.object(act_texts, "dspace_attachments", return_value=editions):
            dest = Path(tmp)
            self.assertEqual(act_texts.collect(row, dest, fetch, False), "downloaded")
            self.assertEqual(calls, [url])
            record_path = next((dest / "records").glob("*.json"))
            verified = record_path.read_bytes()
            self.assertEqual([a["url"] for a in json.loads(verified)["attachments"]], [url])
            editions[url]["checksum"] = {"checkSumAlgorithm": "MD5", "value": "0" * 32}
            with self.assertRaisesRegex(ValueError, "differs from the reviewed edition"):
                act_texts.collect(row, dest, fetch, True)
            del editions[url]
            with self.assertRaisesRegex(ValueError, "missing from the Act"):
                act_texts.collect(row, dest, fetch, True)
            self.assertEqual(calls, [url])
            self.assertEqual(record_path.read_bytes(), verified)


if __name__ == "__main__":
    unittest.main()
