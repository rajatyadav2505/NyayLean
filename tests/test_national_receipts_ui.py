import subprocess
import unittest
from pathlib import Path


class NationalReceiptUI(unittest.TestCase):
    def test_national_receipts(self):
        root = Path(__file__).resolve().parents[1]
        subprocess.run(["node", "tests/national-receipts.cjs"], cwd=root, check=True)
