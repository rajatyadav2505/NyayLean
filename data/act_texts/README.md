# Official Act texts

Download PDFs to a directory of your choice. Running without a record filter attempts every row of the acquired central inventory.

```sh
python3 scripts/act_texts.py ~/NyayLean-data/acts
python3 scripts/act_texts.py ~/NyayLean-data/acts --inventory data/act_texts/selected_editions.jsonl
```

The second command selects the official India Code items for BNSS (Act 46 of 2023), BSA (Act 47 of 2023) and Carriage of Goods by Sea (Act 19 of 2025). For modern India Code item UUIDs, the downloader enumerates every page of the official DSpace ORIGINAL bundles and PDF bitstreams, and verifies the source-reported length and checksum before accepting a file. For legacy Act handles it follows PDF links to the same India Code handle in the Act page HTML. An Act can have several attachments, including different languages. Check the title page, edition, amendments, commencement notifications and savings before using a downloaded text as a formalization source.

`pdf/` holds objects named by SHA-256. `records/` records each Act and its associated files. `urls/` holds the most recent successful retrieval for each URL and `editions/` retains a receipt for each distinct file observed there. `failures/` identifies inaccessible records and pages without resolvable PDFs. A failure leaves any earlier successful edition available. Re-run to resume with digest verification, or pass `--refresh` to check the live source again. Each run reports Act records downloaded, previously cached and failed. A partial run exits with an error status.

For DSpace records, the downloader checks bundle and bitstream UUIDs against the totals reported by the API. It rejects duplicate items, changing totals and incomplete page sequences before recording a successful retrieval. The first run against an older cache rechecks the online attachment lists and reuses PDFs whose source metadata and local digest still match.

With Poppler installed, add `--extract-text` for searchable UTF-8 derivatives in `text/`. Form feeds retain page breaks and each text receipt records the original PDF and derived text hashes. Image-only scans are reported for separate OCR review.

The three official item links are recorded in [selected_editions.jsonl](selected_editions.jsonl). For section-level research retain the PDF hash and the printed section and page in the corresponding Lean model.
