import io
import json
import sys
import tempfile
import unittest
from email.message import Message
from pathlib import Path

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

    def test_wrong_handle_pdf_cannot_satisfy_a_record(self):
        with tempfile.TemporaryDirectory() as tmp, self.assertRaisesRegex(ValueError, "does not match"):
            act_texts.collect({**ROW, "pdf_url": PDF.replace("/123/1", "/999/1")},
                              Path(tmp), None, False)


if __name__ == "__main__":
    unittest.main()
