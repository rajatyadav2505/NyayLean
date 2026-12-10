import unittest
import hashlib
import json
from io import BytesIO
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from scripts import sci


class Response(BytesIO):
    def __init__(self, url, body):
        super().__init__(body)
        self.url = url


class SciDocumentResolution(unittest.TestCase):
    viewer = sci.HOME + "view-pdf/?diary_no=12025&order_date=2025-01-02&type=j"

    def test_live_blank_prefix_and_all_pdf_whitespace(self):
        body = b"%PDF-1.5\n2 0 obj\nendobj\n%%EOF\n"
        for prefix in (b"\n" * 24, b"\x00\t\n\f\r ", b" " * 1023):
            with self.subTest(prefix_length=len(prefix)):
                self.assertTrue(sci.pdf_bytes(prefix + body))
        for invalid in (b" " * 1024 + body, b"<html>" + body, b"\xef\xbb\xbf" + body,
                        b"\v" + body, b"\n%PDF-test\n%%EOF", b"\n%PDF-1.5\n",
                        b"\n%%EOF\n%PDF-1.5\nbody", body + b"<html>"):
            with self.subTest(invalid=invalid[:24]):
                self.assertFalse(sci.pdf_bytes(invalid))

    def test_download_receipt_and_file_preserve_publisher_prefix(self):
        row = {"id": "case", "url": self.viewer}
        body = b"\n" * 24 + b"%PDF-1.5\n%\xc3\xa4\xc3\xbc\xc3\xb6\xc3\x9f\n2 0 obj\nendobj\n%%EOF\n"
        digest = hashlib.sha256(body).hexdigest()
        with TemporaryDirectory() as tmp:
            source = Path(tmp)
            (source / "landmarks.jsonl").write_text(json.dumps(row) + "\n")
            output = source / "download"
            with patch.object(sci, "read_url", return_value=(sci.embedded_pdf_url(self.viewer), body)), \
                    patch.object(sci.time, "sleep"):
                self.assertEqual(sci.download(source, output, {}), 0)
            receipt = json.loads((output / "downloads.jsonl").read_text())
            self.assertEqual(receipt["sha256"], digest)
            self.assertEqual(receipt["bytes"], len(body))
            self.assertEqual((output / receipt["file"]).read_bytes(), body)

    def test_embedded_document_is_requested_once_with_its_case_viewer(self):
        endpoint = sci.embedded_pdf_url(self.viewer)
        row = {"id": "one", "url": self.viewer, "direct_pdf_url": endpoint}
        data = b"%PDF-1.6\n%%EOF\n"
        def serve(request, timeout):
            self.assertEqual(request.full_url, endpoint)
            self.assertEqual(request.get_header("Referer"), self.viewer)
            return Response(endpoint, data)
        with patch.object(sci, "urlopen", side_effect=serve) as fetch:
            self.assertEqual(sci.document_pdf(row, {}, {}, None), (self.viewer, endpoint, data))
        fetch.assert_called_once()

    def test_non_pdf_endpoint_is_not_retried_as_its_own_viewer_link(self):
        endpoint = sci.embedded_pdf_url(self.viewer)
        hits = []
        def serve(request, timeout):
            hits.append(request.full_url)
            body = ("Loading..." if request.full_url == endpoint else
                    f'<iframe src="{endpoint.replace("&", "&amp;")}"></iframe>')
            return Response(request.full_url, body.encode())
        with patch.object(sci, "urlopen", side_effect=serve), self.assertRaisesRegex(
                ValueError, "Embedded endpoint returned a non-PDF.*Viewer returned HTML"):
            sci.document_pdf({"id": "one", "url": self.viewer, "direct_pdf_url": endpoint}, {}, {}, None)
        self.assertEqual(hits, [endpoint, self.viewer])

    def test_reportable_order_and_proceedings_have_independent_official_urls(self):
        judgment_id = "sci-judgment-604872026-2026-12-02"
        order_id = judgment_id.replace("judgment", "order")
        sources = json.loads((sci.DATA / "latest_judgment_api_fallbacks.json").read_text())
        def listed(filename, identifier):
            return next(row for row in map(json.loads, (sci.DATA / filename).read_text().splitlines())
                        if row["id"] == identifier)
        judgment = listed("latest_judgments.jsonl", judgment_id)
        order = listed("latest_orders.jsonl", order_id)
        corrected = sources[judgment_id]
        self.assertNotIn(order_id, sources)
        self.assertTrue(sci.matching_embedded_document(corrected, judgment["url"]))
        for wrong in (order["direct_pdf_url"], corrected.replace("604872026", "12342026"),
                      corrected.replace("2026-12-02", "2026-12-03")):
            self.assertFalse(sci.matching_embedded_document(wrong, judgment["url"]))
        proceedings = corrected.replace("type=j", "type=o")
        refs = {endpoint: endpoint.replace("/sci-get-pdf/", "/view-pdf/")
                for endpoint in (corrected, proceedings)}
        def serve(url, limit, *, referer):
            self.assertEqual(referer, refs[url])
            return url, b"%PDF-1.7\n" + url.encode() + b"\n%%EOF"
        with patch.object(sci, "read_url", side_effect=serve) as fetch:
            self.assertEqual(sci.document_pdf(judgment, sources, {}, None)[1], corrected)
            self.assertEqual(sci.document_pdf(order, {order_id: corrected}, {}, None)[1],
                             proceedings)
        self.assertEqual(fetch.call_count, 2)

    def test_same_case_proceedings_are_rejected_on_redirect_and_in_viewer(self):
        endpoint = sci.embedded_pdf_url(self.viewer)
        wrong = endpoint.replace("type=j", "type=o")
        def serve(url, limit, **kwargs):
            if url == endpoint:
                return wrong, b"%PDF-1.7\n%%EOF"
            self.assertEqual(url, self.viewer)
            return url, f'<iframe src="{wrong}"></iframe>'.encode()
        with patch.object(sci, "read_url", side_effect=serve), self.assertRaises(ValueError):
            sci.static_pdf(self.viewer, self.viewer)

    def test_a_failed_viewer_link_does_not_hide_a_second_official_pdf(self):
        endpoint = sci.embedded_pdf_url(self.viewer)
        first = sci.HOME + "missing.pdf"
        second = sci.HOME + "document.pdf"
        data = b"%PDF-1.6\n%%EOF\n"
        html = f'<iframe src="{first}"></iframe><a href="{second}">Download PDF</a>'.encode()
        bodies = {endpoint: b"Loading", self.viewer: html, second: data}
        def serve(url, limit, **kwargs):
            if url == first:
                raise FileNotFoundError(first)
            return url, bodies[url]
        with patch.object(sci, "read_url", side_effect=serve):
            self.assertEqual(sci.static_pdf(self.viewer, self.viewer), (second, data))
