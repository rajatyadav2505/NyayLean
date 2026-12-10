# Official Act texts

The default command retrieves every PDF in the official India Code ORIGINAL bundles for the acquired Central items. It validates the pages of the attachment listing, checks the source-reported length and checksum when supplied, and independently computes SHA-256 over the received bytes.

```sh
python3 scripts/act_texts.py ~/NyayLean-data/acts
python3 scripts/act_texts.py ~/NyayLean-data/selected --inventory data/act_texts/selected_editions.jsonl --allow-official-renditions --extract-text
python3 scripts/act_texts.py ~/NyayLean-data/central-part-01 --part 1/12 --allow-official-renditions --extract-text
```

The selection contains the English BNSS (Act 46 of 2023), BSA (Act 47 of 2023) and Carriage of Goods by Sea Act (Act 19 of 2025). It records the published bitstream URL, byte count and MD5 for each. The selected BNSS and BSA consolidations show 6 October 2025 on the title page. For a bulk run, the ordinary inventory can yield multiple language attachments for an Act. The three selected Acts also have separately sourced Gazette editions. [Selection and official links](selected_editions.jsonl)

## What the receipts establish

| Verification value | Meaning |
| --- | --- |
| `publisher_checksum` | The downloaded bytes matched the byte count and checksum published for the source bitstream. |
| `official_rendition_title_checked` | The official PDF differs from portal size/checksum metadata. Its own opening pages supply identifying evidence. English editions use the title and numbered enactment. Historical printed variants also require the full enactment date. Hindi headings use the numbered enactment, full date and any available Hindi title. Receipts preserve the matched page and method. Pinned English consolidations also require their specified version date. |
| `official_gazette_title_checked` | The alternative original enactment was read from an identified Gazette or ministry URL and its Act title, number and year were confirmed. The receipt carries the edition label and unsuccessful routes. |
| `pdf_structure` | A PDF passed basic structure and transport checks at a source which supplied no checksum. |

`--allow-official-renditions` enables the last-stage identity checks and alternate edition routes. Without it, a publisher size/checksum mismatch fails the retrieval. For a specific provision, cite the retained PDF hash, printed page and section. Check amendments, commencement and savings for the period in question.

The output holds content-addressed PDFs in `pdf/`, Act-to-attachment receipts in `records/`, URL and revision histories in `urls/` and `editions/`, and per-record errors in `failures/`. A successful fallback receipt retains the attempted origins and any unresolved original. Previously validated objects are reusable across retries. Use `--refresh` to check live sources again. `summary.json` records the source inventory hash, attempted/downloaded/partial/failed Act counts, document verification categories and total bytes in the cache.

If an official attachment with a complete PDF transport and end marker fails the identity check, its observed bytes and receipt are available for human inspection under `review/`. Verified attachment and text totals exclude these objects. The summary counts listings that returned no original PDF after successful pagination. Strict mode returns a nonzero status for these gaps. Only `--allow-source-gaps` permits a confirmed empty listing in the exit status. Transport errors, missing or unverified attachments and extraction failures continue to fail the run.

Poppler supplies `pdftotext` for identity checks and `--extract-text`. UTF-8 derivatives retain page breaks and have their own digest receipts in `text/`. One image-only language attachment can fail while other attachments for the same Act yield text. A partial retrieval or failed text extraction returns a nonzero exit status and preserves the available files and per-document errors under `text_failures/`.

Install Poppler, Tesseract and its language packs to use `--ocr-languages eng+hin` for English and Hindi. When native opening text cannot establish the identity of a rendered edition, the program checks rasterized pages 1–6. The Hindi check recognises Devanagari numerals. A PDF verified through this path receives a full OCR transcription, as does an image-only verified PDF. Text receipts record the OCR engine, version, languages, physical page count and blank pages. Where Poppler extracts a native text layer from a mixed document, the receipt lists pages lacking extractable text. Compare OCR and any garbled font mappings against the original page before citing them.

To resume from a previous workflow artifact, unpack the shard to its own directory and pass `--prior-cache /path/to/unpacked-shard` with the original inventory and `--part` selection. Use a separate destination for the new run. The collector checks the prior inventory hash and shard, discovers the current attachment metadata, verifies the retained file hash and applies the current content checks to the bytes. It fetches from the publisher if a reusable copy fails these checks. A reused PDF receipt retains the original retrieval time and records its revalidation time.

The GitHub **Acquire official source documents** workflow verifies the selected editions and can process the entire Central collection as twelve reproducible shards. Enable `full` when starting it manually. Each shard uploads its cache and summary as a separate artifact.

The [retained run receipts](runs/) record the inventory denominator, Act-level outcomes, PDF and text totals, source commit, job links, artifact digests and expiry dates. They can be regenerated with `python3 scripts/act_run_receipt.py RUN_ID` using a GitHub CLI session that can read the workflow logs. A partial Act has at least one verified attachment and at least one unresolved attachment. The report keeps Acts without a verified PDF separate from Acts for which the job produced no summary.
