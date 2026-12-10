import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from act_ocr import extract_scan


class ActOCRTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.pdf = Path(temp.name) / "source.pdf"
        self.pdf.write_bytes(b"%PDF-test")
        self.output = self.pdf.with_suffix(".txt")
        self.output.write_bytes(b"previous result")
        self.pages = ["Evidence\n", "", "दस्तावेज़\fsection 2\n"]
        self.fail_page = None
        self.languages = "eng+hin"
        mocked = patch("act_ocr.subprocess.run", side_effect=self.tools)
        self.commands = mocked.start()
        self.addCleanup(mocked.stop)

    def tools(self, command, **options):
        self.assertGreater(options["timeout"], 0)
        self.assertEqual(options["env"]["OMP_THREAD_LIMIT"], "1")
        if command == ["tesseract", "--version"]:
            content = "tesseract 5.fixture\n"
        elif command == ["tesseract", "--list-langs"]:
            content = "Available models (3):\neng\nhin\nscript/Devanagari\n"
        elif command[0] == "pdfinfo":
            content = f"Pages: {len(self.pages)}\n"
        elif command[0] == "pdftoppm":
            image = Path(command[-1]).with_suffix(".pgm")
            self.assertFalse(image.exists(), "Only the current raster should be retained")
            page = command[command.index("-f") + 1]
            self.assertEqual(command[command.index("-l") + 1], page)
            image.write_text(page)
            content = ""
        else:
            self.assertEqual(command[0], "tesseract")
            self.assertEqual(command[-1], self.languages)
            page = int(Path(command[1]).read_text())
            if page == self.fail_page:
                return subprocess.CompletedProcess(command, 2, b"", b"damaged raster")
            content = self.pages[page - 1]
        return subprocess.CompletedProcess(command, 0, content.encode(), b"")

    def test_page_boundaries_and_engine_receipt(self):
        for lang in ("eng+hin", "script/Devanagari"):
            self.languages = lang
            result = extract_scan(self.pdf, self.output, lang)
            self.assertEqual(self.output.read_text(), "Evidence\f\fदस्तावेज़\nsection 2\f")
            self.assertEqual(result, {"pages": 3, "source_pages": 3, "first_page": 1,
                                      "engine": "tesseract", "version": "tesseract 5.fixture",
                                      "languages": lang, "blank_pages": [2]})
            self.assertEqual(self.pdf.read_bytes(), b"%PDF-test")

    def test_bounded_title_review_retains_physical_page_numbers(self):
        result = extract_scan(self.pdf, self.output, self.languages, first_page=2, last_page=9)
        self.assertEqual((result["first_page"], result["pages"], result["source_pages"]), (2, 2, 3))
        self.assertEqual(result["blank_pages"], [2])
        self.assertEqual(self.output.read_text(), "\fदस्तावेज़\nsection 2\f")

    def test_later_page_failure_keeps_previous_text(self):
        self.fail_page = 3
        with self.assertRaisesRegex(ValueError, "page 3/3.*tesseract.*damaged raster"):
            extract_scan(self.pdf, self.output, self.languages)
        self.assertEqual(self.output.read_bytes(), b"previous result")
        self.assertFalse(list(self.output.parent.glob(".act-ocr-*")))

    def test_missing_language_cannot_fall_back_silently(self):
        with self.assertRaisesRegex(ValueError, "Missing Tesseract language data: ben"):
            extract_scan(self.pdf, self.output, "eng+ben")
        self.assertEqual(self.commands.call_count, 2)
        self.assertEqual(self.output.read_bytes(), b"previous result")

    def test_empty_result_keeps_previous_text(self):
        self.pages = ["", "---"]
        with self.assertRaisesRegex(ValueError, "no alphanumeric text on any of 2 pages"):
            extract_scan(self.pdf, self.output, self.languages)
        self.assertEqual(self.output.read_bytes(), b"previous result")

    def test_refuses_to_overwrite_source(self):
        with self.assertRaisesRegex(ValueError, "separate from its source"):
            extract_scan(self.pdf, self.pdf, "eng")
        self.commands.assert_not_called()


if __name__ == "__main__":
    unittest.main()
