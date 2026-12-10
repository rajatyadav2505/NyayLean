import unittest
from pathlib import Path
from shutil import which
from tempfile import TemporaryDirectory

from scripts.constitutional_references import Line, body_lines, extract, key, read_pdf_pages, reference_spans


def row(article, title, omitted=False):
    return {"article": article, "heading": title, "index_status": "omitted" if omitted else "listed"}


def lines(*texts):
    return [Line(s, 40+i*12, 51+i*12) for i, s in enumerate(texts)]


class ConstitutionReferenceTests(unittest.TestCase):
    @unittest.skipUnless(which("pdftotext"), "Poppler is required for the PDF integration fixture")
    def test_actual_pdf_with_smaller_footnote_and_authority_link(self):
        content = (b"BT /F1 12 Tf 50 750 Td (13. Laws inconsistent with fundamental rights.) Tj "
                   b"0 -20 Td (A law made under article 368.) Tj ET\n"
                   b"BT /F1 8 Tf 50 560 Td (1. Subs. by reference to article 14.) Tj ET\n")
        objects = [b"<< /Type /Catalog /Pages 2 0 R >>",
                   b"<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
                   b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Contents 4 0 R "
                   b"/Resources << /Font << /F1 5 0 R >> >> >>",
                   f"<< /Length {len(content)} >>\nstream\n".encode() + content + b"endstream",
                   b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>"]
        pdf = bytearray(b"%PDF-1.4\n")
        offsets = [0]
        for i, obj in enumerate(objects, 1):
            offsets.append(len(pdf))
            pdf.extend(f"{i} 0 obj\n".encode() + obj + b"\nendobj\n")
        xref = len(pdf)
        pdf.extend(b"xref\n0 6\n0000000000 65535 f \n")
        for offset in offsets[1:]:
            pdf.extend(f"{offset:010d} 00000 n \n".encode())
        pdf.extend(f"trailer\n<< /Size 6 /Root 1 0 R >>\nstartxref\n{xref}\n%%EOF\n".encode())
        with TemporaryDirectory() as tmp:
            fixture = Path(tmp) / "test.pdf"
            fixture.write_bytes(pdf)
            pages, height = read_pdf_pages(fixture, 1, 1)
        self.assertGreater(height, 0)
        result = extract(pages, [row("13", "Laws inconsistent with fundamental rights"),
                                 row("14", "Equality"), row("368", "Power")], "https://example.org/pdf")
        self.assertEqual([(e["target"], e["span"]["quote"]) for e in result["edges"]],
                         [("Art 368", "article 368")])

    def test_only_cited_range_endpoints_and_numbers_in_lists(self):
        ids = {key(s): s for s in ["1", "2", "3", "14", "15", "16", "243-I"]}
        text = "articles 14–16; article 243I; articles 1, 2 and 3; article 16 of the Income-tax Act"
        hits = list(reference_spans(text, ids))
        self.assertEqual([t for t, *_ in hits], ["14", "16", "243-I", "1", "2", "3"])
        self.assertEqual([text[c:d] for _, a, b, c, d in hits], ["14", "16", "243I", "1", "2", "3"])

    def test_numbered_heading_must_match_title(self):
        index = [row("1", "Name and territory"), row("2", "Admission of States"),
                 row("2A", "Former provision", True), row("3", "Formation of States")]
        pages = {33: lines("1. Name and territory.—See article", "3 of this Constitution.",
                           "2. Unrelated numbered list", "Under article 1."),
                 34: lines("2. Admission of States.—Under articles 1 and 3.",
                           "1[2A. Former provision.] Omitted. See article 2.",
                           "3. Formation of States.—See article 2.")}
        result = extract(pages, index, "https://example.org/source.pdf")
        edges = result["edges"]
        self.assertEqual([(e["source"], e["target"]) for e in edges],
                         [("Art 1", "Art 3"), ("Art 2", "Art 1"), ("Art 2", "Art 3"), ("Art 3", "Art 2")])
        self.assertEqual(edges[0]["span"]["quote"], "article\n3")
        self.assertEqual((edges[0]["span"]["line_start"], edges[0]["span"]["line_end"]), (1, 2))
        self.assertEqual(edges[0]["url"], "https://example.org/source.pdf#page=33")
        self.assertEqual(result["coverage"]["unresolved_heading_candidates"], [{"candidate": "2", "pdf_page": 33}])

    def test_footnotes_and_repeated_headers(self):
        fragments = [[("THE CONSTITUTION OF INDIA", 20, 10, 150, 22)],
                     [("13.", 20, 40, 40, 52)], [("Laws", 42, 40, 75, 52)],
                     [("article", 20, 55, 60, 67), ("368.", 65, 55, 82, 67)],
                     [("1.", 20, 75, 25, 81), ("article 14", 27, 75, 70, 81)],
                     [("2. Subs. by amendment", 20, 85, 160, 97)],
                     [("article 15.", 20, 100, 100, 112)]]
        self.assertEqual([line.text for line in body_lines(fragments, 12)], ["13. Laws", "article 368."])


if __name__ == "__main__":
    unittest.main()
