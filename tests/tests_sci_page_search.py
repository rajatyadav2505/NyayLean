"""Cross-client tests with a two-document positional index assembled entirely offline."""
import base64
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import search_sci_pages as search


def pack(positions):
    raw = bytearray()
    prior = 0
    for position in positions:
        delta = position - prior
        prior = position
        while delta >= 128:
            raw.append((delta % 128) | 128)
            delta //= 128
        raw.append(delta)
    return base64.b64encode(raw).decode()


def fixture(directory):
    (directory / "shards").mkdir()
    meta = {"format_version": 1, "source_manifest_sha256": search.MANIFEST, "documents": [], "shards": {}}
    positions = {}
    offset = 0
    for identifier, pages in [("a", ["RIGHT—To Privacy. right to privacy", "", "first page end"]),
                              ("b", ["start. " + "x " * 145 + "ﬁnal, भारतीय कानून", ""]) ]:
        doc = {"id": identifier, "title": identifier, "kind": "landmark", "date": "2000-01-01",
               "case_number": "A", "sha256": "1" * 64, "url": "https://api.sci.gov.in/example.pdf",
               "start": offset, "page_tokens": [], "status": "indexed", "physical_pages_known": True}
        for page in pages:
            keys = search.token_keys(page)
            doc["page_tokens"].append(len(keys))
            for key in keys:
                positions.setdefault(key, []).append(offset)
                offset += 1
        meta["documents"].append(doc)
    for prefix in search.SHARDS:
        mapping = {key[2:]: pack(values) for key, values in positions.items() if key.startswith(prefix)}
        data = json.dumps(mapping).encode()
        (directory / "shards" / (prefix + ".json")).write_bytes(data)
        meta["shards"][prefix] = {"sha256": hashlib.sha256(data).hexdigest(), "bytes": len(data)}
    meta.update(documents_total=2, documents_with_text=2, pages_total=5, pages_with_text=3, tokens_total=offset)
    (directory / "coverage.json").write_text(json.dumps(meta))


class PrivateSearchTests(unittest.TestCase):
    def setUp(self):
        self.tmp = TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.directory = Path(self.tmp.name)
        fixture(self.directory)

    def test_local_query_and_no_cross_boundary_match(self):
        with patch("socket.socket", side_effect=AssertionError("Offline lookup attempted network access")):
            hits = search.search(self.directory, "RIGHT to privacy")
            self.assertEqual((hits["matchedPages"], hits["occurrences"], hits["pagesWithoutTokens"]), (1, 2, 2))
            self.assertEqual(hits["results"][0]["url"], "https://api.sci.gov.in/example.pdf#page=1")
            for phrase in ("privacy first", "end start", "absent words"):
                self.assertEqual(search.search(self.directory, phrase)["matchedPages"], 0)
            self.assertEqual(search.search(self.directory, "final भारतीय कानून")["occurrences"], 1)
            self.assertEqual(search.search(self.directory, "right to privacy", "b")["occurrences"], 0)

    def test_corrupt_shard_is_an_error(self):
        prefix = search.token_keys("privacy")[0][:2]
        (self.directory / "shards" / (prefix + ".json")).write_bytes(b"{}")
        with self.assertRaisesRegex(ValueError, "SHA-256"):
            search.search(self.directory, "privacy")

    @unittest.skipUnless(shutil.which("node"), "browser parity test requires Node")
    def test_browser_download_is_query_independent(self):
        script = r"""
const fs = require('node:fs'), assert = require('node:assert/strict');
const engine = require(process.env.SEARCH_JS);
global.crypto = require('node:crypto').webcrypto;
const seen = [];
global.fetch = async (url, opts) => {
  assert.equal(opts.referrerPolicy, 'no-referrer'); assert.equal(opts.credentials, 'omit');
  const suffix = url.split(engine.manifest + '/')[1];
  assert.match(suffix, /^(coverage|shards\/[a-f0-9]{2})\.json$/);
  seen.push(suffix);
  return new Response(fs.readFileSync(process.env.FIXTURE + '/' + suffix));
};
(async () => {
  const index = await engine.fixedDownload(() => {});
  assert.equal(new Set(seen).size, 257);
  const before = seen.length;
  for (const [query,expected] of [['right to privacy',2],['end start',0],['privacy first',0],
                                  ['final भारतीय कानून',1],['ABSENT',0]]) {
    const outcome = await engine.match(index,query,'');
    assert.equal([...outcome.values()].reduce((s,v) => s+v,0),expected);
  }
  assert.equal(seen.length,before);
})().catch(error => { console.error(error); process.exitCode=1; });
"""
        subprocess.run(["node", "-e", script], check=True, env=dict(os.environ, FIXTURE=str(self.directory),
            SEARCH_JS=str(ROOT / "web/sci-page-search.js")))


if __name__ == "__main__":
    unittest.main()
