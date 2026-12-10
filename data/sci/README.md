# Supreme Court of India sources

The 10 December 2026 snapshot contains all 126 decisions on the Court’s year-filtered landmark page. Every year from 1950 through 2026 was queried. The Court returned entries for 2017–2026. Each record includes the cause title, case number, decision date, neutral citation and official source. A year with zero entries describes the Court’s curated list for that year. It says nothing about the significance of other decisions.

The judgment and order files capture the two panels on the Court’s homepage. Each panel displayed 25 entries. The date field is the decision date. The uploaded_on field is the separate upload timestamp as displayed by SCI. A ruling can appear in both panels. Each panel has its own record identifiers.

Use the full decision to model a holding. SCI explains that the Centre for Research and Planning prepares summaries for public understanding and that these summaries do not form part of the decision or its reasons. [Court index](https://www.sci.gov.in/landmark-judgment-summaries/) · [Court homepage](https://www.sci.gov.in/)

## Refresh and obtain the documents

Run from the repository root. Choose a new snapshot directory so existing records remain available.

```sh
python3 scripts/sci.py index --out /tmp/sci-snapshot
python3 scripts/sci.py download --source /tmp/sci-snapshot --out /tmp/sci-pdfs --collection all
```

To download the repository’s dated snapshot, omit `--source`. The default collection is `landmark`. The other collection choices are `judgment`, `order` and `all`. Every successfully fetched PDF has a filename based on the SHA-256 digest of its bytes. The download manifest records the actual source URL, size and digest, or the reason a file could not be obtained. A download run with unresolved records returns a nonzero exit status. When a viewer requires JavaScript, the optional `--browser` flag uses an installed Playwright Chromium browser.

The scrape reads advertised year options, checks that decision dates match the requested year, follows pagination, and aborts on unrecognized pages and duplicate IDs. Discovery links in listings and proof that specific bytes were obtained are tracked separately. Recheck the Court for corrections and later case treatment before relying on any modeled proposition.
