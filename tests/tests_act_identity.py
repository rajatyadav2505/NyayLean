import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from act_identity import match_pages


class EnactmentIdentity(unittest.TestCase):
    def test_up_gazette_abbreviation_and_rajasthan_catalogue_year(self):
        # English ORIGINAL dd002fd7-c1ed-4ad7-b5ba-0621c0af2738, page 1.
        up = {"title": "The Uttar Pradesh Forestry and Horticulture University Act, 2026",
              "jurisdiction": "Uttar Pradesh", "act_number": "25", "year": "2026"}
        opening = up["title"].upper() + "\n(U.P. ACT NO. 25 OF 2026)\n[As passed by the Uttar Pradesh Legislature]"
        self.assertEqual(match_pages(opening, up)["evidence"]["printed_identifier"], "u p act no 25 of 2026")
        self.assertEqual(match_pages(opening.replace("\n", " "), up)["matched_page"], 1)
        for wrong in ({**up, "jurisdiction": "Uttarakhand"}, {**up, "act_number": "24"},
                      {**up, "year": "2025"}, {**up, "title": up["title"].replace(" and Horticulture", "")}):
            with self.subTest(wrong=wrong), self.assertRaises(ValueError):
                match_pages(opening, wrong)
        # English ORIGINAL 608387a4-9a2f-412a-84be-dd456eb537af, page 1.
        rajasthan = {"title": "The Rajasthan Jan Vishwas (Amendment of Provisions) Act, 2026",
                     "jurisdiction": "Rajasthan", "act_number": "4", "year": "2025"}
        printed = rajasthan["title"].upper() + "\n(Act No. 4 of 2026)"
        with self.assertRaises(ValueError):
            match_pages(printed, rajasthan)
        self.assertEqual(match_pages(printed, {**rajasthan, "year": "2026"})["matched_page"], 1)

    def test_state_gazette_headings_preserve_jurisdiction_and_amendments(self):
        # Opening sheets of these India Code ORIGINAL bitstreams, retrieved 2026-12-10.
        cases = [
            ("5d365e4d-1c7f-41ef-8c99-1e15c95eeef4", "West Bengal", "West Bengal Act XXV of 2022",
             "THE WEST BENGAL LAND REFORMS AND TENANCY\nTRIBUNAL (AMENDMENT) ACT, 2022.", 25, 2022),
            ("1dfcb3fe-ca6a-4a57-a6c4-271a4d9515bb", "West Bengal", "West Bengal Act XI of 2021",
             "THE HOWRAH MUNICIPAL CORPORATION (AMENDMENT) ACT, 2021.", 11, 2021),
            ("abedc356-134f-45f0-96fc-86e8832d7d43", "Tripura", "THE TRIPURA ACT No. 04 of 2023.",
             "THE TECHNO INDIA UNIVERSITY, TRIPURA ACT, 2023.", 4, 2023),
            ("143d91a9-ead4-4713-a87a-2cd55b0347da", "Haryana", "HARYANA ACT NO. 17 OF 2025",
             "THE HARYANA HORTICULTURE NURSERIES ACT, 2025", 17, 2025),
        ]
        for uuid, state, signature, title, number, year in cases:
            with self.subTest(bitstream=uuid):
                identity = {"title": title.replace("\n", " "), "act_number": number, "year": year,
                            "jurisdiction": state}
                printed = signature + "\n" + title
                self.assertEqual(match_pages(printed, identity)["evidence"]["printed_identifier"],
                                 signature.lower().replace(".", ""))
                for wrong in ({**identity, "jurisdiction": "Punjab"}, {**identity, "year": year - 1},
                              {**identity, "act_number": number + 1},
                              {**identity, "title": title.replace("(AMENDMENT)", "(SECOND AMENDMENT)")
                               if "(AMENDMENT)" in title else title.replace("ACT", "(AMENDMENT) ACT")}):
                    with self.assertRaises(ValueError):
                        match_pages(printed, wrong)
                with self.assertRaises(ValueError):
                    match_pages(signature + "\nfurther amends\n" + title, identity)

    def test_assent_lines_can_intervene_between_state_number_and_heading(self):
        # a7b03e04-9787-492f-b7cc-a0530e99dad4 and dd95df65-d709-4bb2-ab05-68973cf10727.
        assam = {"title": "The Swami Vivekanand University Act, 2025", "act_number": 19, "year": 2025,
                 "jurisdiction": "Assam", "enactment_date": "2025-06-02"}
        heading = ("ASSAM ACT NO. XIX OF 2025\n(Received the assent of the Hon'ble Governor of Assam "
                   "on 29th May, 2025)\nTHE SWAMI VIVEKANAND UNIVERSITY ACT, 2025")
        self.assertIn("assam act no xix", match_pages(heading, assam)["evidence"]["printed_identifier"])
        with self.assertRaises(ValueError):
            match_pages(heading.replace("Governor of Assam", "Governor of Tripura"), assam)
        title = "Meghalaya Private Colleges (Promotion and Regulation) Act, 2025"
        meghalaya = {"title": title + " (Act No. 20 of 2025)", "jurisdiction": "Meghalaya",
                     "act_number": 20, "year": 2025}
        page = ("MEGHALAYA ACT NO. 20 OF 2025\n(As passed by the Meghalaya Legislative Assembly)\n"
                "Received the assent of the Governor on the 28 th October, 2025.\n"
                "Published in the Gazette of Meghalaya Extra-Ordinary issue dated 31 st October, 2025.\n" + title)
        self.assertEqual(match_pages(page, meghalaya)["matched_page"], 1)
        with self.assertRaises(ValueError):
            match_pages(page, {**meghalaya, "title": title + " (Act No. 18 of 2025)"})

    def test_gujarat_short_title_on_following_gazette_sheet(self):
        # India Code Act 9 of 2025, bitstream d041f361-1284-4ac1-9f9a-eaab304309b2, pp. 1–2.
        title = "Gujarat Bovine Breeding (Regulation) Act, 2025"
        identity = {"title": title, "act_number": 9, "year": 2025, "jurisdiction": "Gujarat"}
        number_page = ("The Gujarat Government Gazette\nGUJARAT ACT NO. 9 OF 2025.\nAN ACT\n"
                       "It is hereby enacted in the Seventy-sixth Year of the Republic of India as follows: -")
        title_page = ("GUJARAT GOVERNMENT GAZETTE, EX. 09-04-2025\nCHAPTER I\nPRELIMINARY\n"
                      "Short title, extent,\n1. (1) This Act may be called the " + title +
                      ".\n(2) It extends to the whole of the State of Gujarat.")
        result = match_pages(number_page + "\f" + title_page, identity)
        self.assertEqual(result["evidence"]["short_title_location"], "immediately following PDF page")
        for wrong in (title_page, number_page, number_page + "\fAppendix\f" + title_page,
                      number_page + "\nGUJARAT ACT NO. 10 OF 2025\f" + title_page,
                      number_page + "\f" + title_page.replace("GUJARAT GOVERNMENT", "GOA GOVERNMENT"),
                      number_page + "\f" + title_page.replace("This Act may be called", "the Act cited is"),
                      number_page + "\f" + title_page.replace("(Regulation)", "(Amendment)"),
                      number_page.replace("is hereby enacted", "was discussed") + "\f" + title_page):
            with self.subTest(wrong=wrong), self.assertRaises(ValueError):
                match_pages(wrong, identity)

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
