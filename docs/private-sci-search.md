# Private phrase searches in Supreme Court PDFs

The prior-use page offers two ways to research an argument. Its attributed register identifies counsel, the recorded submission and the Court’s treatment. Its PDF search locates exact word sequences in a frozen set of 126 landmark judgments, 25 recent judgments and 25 recent orders. A phrase can appear in a party’s argument, a quoted precedent, a dissent or the operative order. Open the page and its surrounding paragraphs before recording who said what. [Open the prior-use page](https://raw.githack.com/rajatyadav2505/NyayLean/gh-pages/web/prior-use.html#phrase-search)

## Run an agent query

Download and verify the public index from the repository root. This step fetches coverage metadata and all 256 shards. No case details or query appear in those requests.

```sh
python3 scripts/search_sci_pages.py download --index-dir ./sci-page-index
```

Run the query from standard input. This operation opens local files only. In an agent, pass the text through a subprocess’s standard input. For sensitive wording, omit private text from shell history and process arguments.

```sh
python3 scripts/search_sci_pages.py query --index-dir ./sci-page-index \
  --document sci-landmark-2017-08-24-w-p-c-no-494-2012 <<'END'
right to privacy
END
```

The example selects *Justice K.S. Puttaswamy (Retd.) v Union of India*, 2017 INSC 801. On this index the query returns 422 occurrences across 228 of the judgment’s 547 pages. The first result has two occurrences in contents headings on physical PDF page 3. That occurrence alone identifies neither a speaker nor a holding. The Court’s operative order appears on physical page 546. PDF page numbers can differ from printed pagination. [Contents, PDF p. 3](https://api.sci.gov.in/supremecourt/2012/35071/35071_2012_Judgement_24-Aug-2017.pdf#page=3) · [Operative order, PDF p. 546](https://api.sci.gov.in/supremecourt/2012/35071/35071_2012_Judgement_24-Aug-2017.pdf#page=546)

Omit `--document` to search the whole indexed corpus. Document IDs are listed in the downloaded `coverage.json`. Each successful command writes one JSON object to standard output. An unavailable or inconsistent index produces a nonzero exit code and an error object on standard error. A search with zero matches succeeds.

| Result field | Meaning |
| --- | --- |
| `documentsTotal`, `documentsWithText`, `knownPages`, `pagesWithText` | Source and searchable denominators, before any document filter |
| `pagesWithoutTokens`, `documentsWithUnknownPageCount`, `extractionErrors` | Observed gaps in page coverage or extraction |
| `documentFilter`, `matchedDocuments`, `matchedPages`, `occurrences` | Filter and total results before output pagination |
| `results[]` | Document ID, title, citation when available, physical page, official URL, PDF SHA-256 and number of occurrences on that page |
| `offset`, `sourceManifestSha256`, `attribution` | Replay information and status of the matches |

The first 50 matching pages are returned by default. Use `--offset 50 --limit 50` for the next group. Persist the query, source-manifest digest, document ID, page and PDF SHA-256 in your private research notes. A separate review of the page should identify the speaker, exact paragraph, position supported and later treatment.

## What the search measures

The index normalizes text with Unicode NFKC and lowercase, then splits it into runs of letters, marks and numbers. It compares the first 96 bits of each word’s SHA-256 against consecutive indexed word positions on a single page. Punctuation and whitespace separate words. Page boundaries are preserved. Different wording, a hyphenated line break, an unindexed scan or an extraction error may hide an earlier use. A negative result leaves historical reuse unknown.

The published coverage records searchable tokens on all 15,228 physical pages across 176 PDFs. A page with some searchable words may still contain an image or a misread line. The index contains hashed word positions and page boundaries. Open the official PDF for quotation and context. The browser retrieves the same complete set of public files before enabling the phrase field, and searches in memory. The coverage file records the underlying document receipts and token counts for each physical page. [Frozen index coverage](https://raw.githubusercontent.com/rajatyadav2505/NyayLean/source-snapshots/sci/search/v1/a9948e8d9442b58528681b5b716d44049725c92ec98ce5e6a7705944105f0625/coverage.json)
