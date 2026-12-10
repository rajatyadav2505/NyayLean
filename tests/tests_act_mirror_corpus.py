import io
import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import act_mirror_corpus as corpus


class Page(io.BytesIO):
    def __init__(self, entries, next_page=None):
        super().__init__(json.dumps(entries).encode())
        self.headers = {"Link": f'<{next_page}>; rel="next"'} if next_page else {}


class CorpusOriginals(unittest.TestCase):
    def test_pinned_tree_pagination_and_unique_objects(self):
        path = "central/hindi/1882/05_Easements/H1882-05.pdf"
        doc = {"path": path, "type": "file", "size": 100, "lfs": {"size": 100, "oid": "b"*64}}
        second = corpus.TREE + "?recursive=true&cursor=abc"
        def fetch(url):
            regular = {"type": "file", "path": "central/english/small.pdf", "size": 500, "oid": "a"*40}
            return Page([doc, regular]) if url == second else Page([{"type": "directory", "path": "central/hindi"}], second)
        index, skipped = corpus.mirror_index(fetch)
        self.assertEqual(index[("h1882-05.pdf", 100)], [(path, "lfs_sha256", "b"*64)])
        self.assertEqual(index[("small.pdf", 500)][0][1], "git_blob_sha1")
        self.assertEqual(skipped, 1)
        with self.assertRaisesRegex(ValueError, "unexpected URL"):
            corpus.mirror_index(lambda u: Page([], "https://example.com/unrelated"))

    def test_missing_candidate_is_separate_from_network_failure(self):
        item = {"title": "Sample Act", "id": "aaaaaaaa-bbbb-cccc-dddd-eeeeeeeeeeee"}
        url = "https://indiacode.gov.in/server/api/core/bitstreams/aaaaaaaa-bbbb-cccc-dddd-eeeeeeeeeeee/content"
        asset = {"filename": "H.PDF", "bytes": 100, "checksum": {"checkSumAlgorithm": "MD5", "value": "f"*32}}
        with tempfile.TemporaryDirectory() as dst, patch.object(corpus, "dspace_attachments", return_value={url: asset}):
            result = corpus.check_act(item, Path(dst), {}, None, None, None)
            self.assertEqual(result["listed"][0]["status"], "no_mirror_candidate")
            self.assertIsNone(result["source_error"])
        with patch.object(corpus, "dspace_attachments", side_effect=OSError("connection failed")):
            result = corpus.check_act(item, None, {}, None, None, None)
            self.assertEqual(result["source_error"], "connection failed")
