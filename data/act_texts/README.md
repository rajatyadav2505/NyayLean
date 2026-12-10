# Official Act texts

Download PDFs to a directory of your choice. Running without a record filter attempts every row of the acquired central inventory.

```sh
python3 scripts/act_texts.py ~/NyayLean-data/acts
python3 scripts/act_texts.py ~/NyayLean-data/acts --inventory data/act_texts/selected_editions.jsonl
```

The second command selects two specific India Code editions, BNSS (Act 46 of 2023) and BSA (Act 47 of 2023). The BSA PDF identifies its consolidation date as 6 October 2025. For other records the downloader follows PDF links to the same India Code handle that are visible in the Act page HTML. An Act can have several attachments, including different languages. Check the title page, edition, amendments, commencement notifications and savings before using a downloaded text as a formalization source.

`pdf/` holds objects named by SHA-256. `records/` records each Act and its associated files. `urls/` holds the most recent successful retrieval for each URL and `editions/` retains a receipt for each distinct file observed there. `failures/` identifies inaccessible records and pages without resolvable PDFs. A failure leaves any earlier successful edition available. Re-run to resume with digest verification, or pass `--refresh` to check the live source again. Each run reports Act records downloaded, previously cached and failed. A partial run exits with an error status.

Original PDF links are recorded in [selected_editions.jsonl](selected_editions.jsonl). For section-level research retain the PDF hash and the printed section and page in the corresponding Lean model.
