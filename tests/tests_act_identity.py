import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from act_identity import match_pages


class EnactmentIdentity(unittest.TestCase):
    def test_roman_is_exact_and_title_must_be_a_heading(self):
        identity = {"title": "The Boundary-Marks, Bombay 1846", "act_number": "3", "year": "1846"}
        source = "THE BOUNDARY-MARKS, BOMBAY 1846\nACT NO. III OF 1846"
        self.assertEqual(match_pages(source, identity)["evidence"]["language"], "en")
        for wrong in (source.replace("III", "IIII"), source.replace("III", "II"),
                      source.replace("1846\n", "1847\n"), "Report citing " + source,
                      source.replace("BOMBAY", "BENGAL"), source.replace("\n", "\f")):
            with self.subTest(wrong=wrong), self.assertRaises(ValueError):
                match_pages(wrong, identity)

    def test_publisher_spelling_exception_is_specific_to_documented_act(self):
        identity = {"title": "The Bombay Rent-free Estates Act, 1851", "act_number": "11",
                    "year": "1852", "enactment_date": "1852-02-13"}
        source = "THE BENGAL RENT-FREE ESTATES ACT, 1852\nACT NO. XI OF 1852\n13th February, 1852"
        with self.assertRaises(ValueError):
            match_pages(source, identity)

    def test_catalogue_title_year_and_enactment_year_can_differ(self):
        identity = {"title": "The National Commission for Minority Educational Institutes Act, 2004",
                    "act_number": "2", "year": "2005", "enactment_date": "2005-01-06"}
        printed = ("THE NATIONAL COMMISSION FOR MINORITY EDUCATIONAL\nINSTITUTIONS ACT, 2004\n"
                   "ACT NO. 2 OF 2005\n[6th January, 2005.]")
        evidence = match_pages(printed, identity)["evidence"]
        self.assertIn("A2005-2.pdf#page=3", evidence["title_source"])
        with self.assertRaises(ValueError):
            match_pages(printed.replace("2 OF 2005", "2 OF 2004"), identity)

    def test_hindi_requires_complete_title_from_record_or_verified_filename(self):
        identity = {"title": "The Sample Act, 1897", "act_number": "10", "year": "1897"}
        source = "नमूना अधिनियम, १८९७\n(१८९७ का अधिनियम संख्यांक १०)"
        for name in (None, "Hindi.pdf", "H1897-10.pdf", "अन्य अधिनियम.pdf"):
            with self.subTest(filename=name), self.assertRaises(ValueError):
                match_pages(source, identity, official_filename=name)
        match = match_pages(source, identity, official_filename="नमूना_अधिनियम_1897.pdf")
        self.assertEqual(match["evidence"]["title_source"], "official ORIGINAL attachment filename")
        with self.assertRaises(ValueError):
            match_pages("अन्य " + source, identity, official_filename="नमूना अधिनियम.pdf")

    def test_india_code_general_clauses_hindi_title_is_recoverable(self):
        identity = {"title": "The General Clauses Act, 1897", "act_number": "10", "year": "1897",
                    "enactment_date": "1897-03-11"}
        source = "साधारण खण्‍ड अधिनियम, 1897\n(1897 का अधिनियम संख्यांक 10)\n[11 मार्च, 1897]"
        result = match_pages(source, identity)
        self.assertEqual(result["evidence"]["language"], "hi")
        self.assertTrue(result["evidence"]["title_source"].endswith("/2328"))
        with self.assertRaises(ValueError):
            match_pages(source, {**identity, "jurisdiction": "Karnataka"})
        translated = {**identity, "jurisdiction": "Karnataka", "hindi_title": "साधारण खण्ड अधिनियम"}
        self.assertEqual(match_pages(source, translated)["evidence"]["language"], "hi")
        with self.assertRaises(ValueError):
            match_pages(source.replace("साधारण खण्‍ड", "अन्य"), identity)

    def test_hindi_heading_and_enactment_date_are_independently_required(self):
        identity = {"title": "The Indian Easements Act, 1882", "act_number": "5", "year": "1882",
                    "enactment_date": "1882-02-17", "hindi_title": "भारतीय सुखाचार अधिनियम"}
        sheet = "भारतीय सुखाचार अधिनियम, १८८२\n(१८८२ का अधिनियम संख्‍यांक ५)\n[१७ फ़रवरी, १८८२]"
        result = match_pages("अनुक्रम\f" + sheet, identity)
        self.assertEqual(result["matched_page"], 2)
        self.assertEqual(result["evidence"]["language"], "hi")
        for key, value in (("act_number", "6"), ("year", "1982"), ("enactment_date", "1882-02-18"),
                           ("hindi_title", "असंबंधित कानून"), ("language", "en")):
            with self.subTest(key=key), self.assertRaises(ValueError):
                match_pages(sheet, {**identity, key: value})

    def test_number_date_and_heading_must_share_a_page(self):
        identity = {"title": "The Sample Act", "act_number": "5", "year": "1882",
                    "enactment_date": "1882-02-17"}
        with self.assertRaises(ValueError):
            match_pages("एक अधिनियम (1882 का अधिनियम संख्यांक 5)\f[17 फरवरी, 1882]", identity)

    def test_colonial_roman_number_and_printed_spelling(self):
        identity = {"title": "The Bombay Rent-free Estates Act, 1851", "act_number": "11",
                    "year": "1852", "enactment_date": "1852-02-13"}
        text = "THE BOMABY RENT-FREE ESTATES ACT, 1852\nACT NO. XI OF 1852\nPassed on the 13th February, 1852."
        self.assertEqual(match_pages(text, identity)["evidence"]["language"], "en")
        with self.assertRaises(ValueError):
            match_pages(text, {**identity, "jurisdiction": "Maharashtra"})
        for key, value in (("act_number", "10"), ("year", "1851"), ("enactment_date", "1852-02-12"),
                           ("title", "The Unrelated Indian Tolls Act")):
            with self.subTest(key=key), self.assertRaises(ValueError):
                match_pages(text, {**identity, key: value})

    def test_footnote_attached_to_year_requires_enactment_date(self):
        identity = {"title": "The Indian Easements Act, 1882", "act_number": "5", "year": "1882",
                    "enactment_date": "1882-02-17"}
        text = "THE INDIAN EASEMENTS ACT, 1882 ACT NO. 5 OF 18821 [17th February, 1882.]"
        self.assertEqual(match_pages(text, identity)["evidence"]["enactment_date"], "1882-02-17")
        with self.assertRaises(ValueError):
            match_pages(text.replace("17th", "18th"), identity)
