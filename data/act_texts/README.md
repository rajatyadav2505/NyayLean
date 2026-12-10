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
| `official_rendition_title_checked` | A named official source served a structurally valid PDF with different bytes from the published metadata. Poppler found the expected Act title and number/year together on the opening pages. A pinned consolidation date must also appear when specified. Differences are recorded. |
| `official_gazette_title_checked` | The alternative original enactment was read from an identified Gazette or ministry URL and its Act title, number and year were confirmed. The receipt carries the edition label and unsuccessful routes. |
| `pdf_structure` | A PDF passed basic structure and transport checks at a source which supplied no checksum. |

`--allow-official-renditions` enables the last-stage identity checks and alternate edition routes. Without it, a publisher size/checksum mismatch fails the retrieval. For a specific provision, cite the retained PDF hash, printed page and section. Check amendments, commencement and savings for the period in question.

The output holds content-addressed PDFs in `pdf/`, Act-to-attachment receipts in `records/`, URL and revision histories in `urls/` and `editions/`, and per-record errors in `failures/`. A successful fallback receipt retains the attempted origins and any unresolved original. Previously validated objects are reusable across retries. Use `--refresh` to check live sources again. `summary.json` records the source inventory hash, attempted/downloaded/partial/failed Act counts, document verification categories and total bytes in the cache.

Poppler supplies `pdftotext` for identity checks and `--extract-text`. UTF-8 derivatives retain page breaks and have their own digest receipts in `text/`. Image-only scans are reported for OCR review. A partial retrieval or failed text extraction exits nonzero with its available files preserved.

The GitHub **Acquire official source documents** workflow verifies the selected editions and can process the entire Central collection as twelve reproducible shards. Enable `full` when starting it manually. Each shard uploads its cache and summary as a separate artifact.
