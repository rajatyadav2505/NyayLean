# Supreme Court Reports archive

Indian Supreme Court Judgments, managed by Dattam Labs, was accessed on 10 December 2026. The AWS Registry lists the data under Creative Commons Attribution 4.0. NyayLean extracted and sorted an English archive-member catalogue and calculated per-partition digests. [Dataset](https://registry.opendata.aws/indian-supreme-court-judgments/) · [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) · [Upstream revision](https://github.com/vanga/indian-supreme-court-judgments/tree/8288a29e57de4586d78610da85f1681b471e7b52)

| File | Contents |
| --- | --- |
| `dataset_sizes.csv` | Verbatim size report from the pinned Git commit of 14 October 2026. The upstream calculation divides bytes by 1024³ and labels the result GB. Its 69.34 GiB total includes English, regional and metadata archive sizes. |
| `years.csv` | The 77 annual partitions in that report, from 1950 through 2026, with paths to the English index and annual metadata Parquet. |
| `english_indexes.csv` | For each separately retrieved S3 index, the source update timestamp, file count, SHA-256 of its canonical JSON and SHA-256 of the sorted archive and filename pairs. |
| `english_members.csv` | All 43,590 member appearances in the 77 retrieved English indexes. Rows identify the year partition, archive part and PDF filename. |

The archive contains 38,410 distinct filenames. A filename can recur in another year partition. A legal case can have multiple documents and a document can report multiple matters. Article-level holdings and case counts require separate identification. The latest timestamp in the retrieved indexes is 29 November 2026. The Git commit identifies the layout and size report. S3 objects have independent update histories.

Verify the checked-in catalogue without network access:

```sh
python3 scripts/vanga.py check
```

To inspect changes to this snapshot, fetch the current English indexes for those same years into a new directory and compare their checksums. A new reporting year requires reviewing and pinning a later upstream size report.

```sh
python3 scripts/vanga.py build /tmp/nyaylean-vanga-refresh
diff data/vanga/english_indexes.csv /tmp/nyaylean-vanga-refresh/english_indexes.csv
```

To download PDFs outside the repository, fetch only the required annual tar files or omit the year selector for the whole English inventory. A retry reuses existing archives after checking their member names. If S3 membership has changed, generate a new snapshot and pass its directory using `--snapshot`. Upstream does not supply a digest per PDF in these indexes.

```sh
python3 scripts/vanga.py fetch-pdfs /tmp/nyaylean-judgments --year 1950
```

The repository contains this searchable inventory. Regional translations, document bodies, complete judgment-level metadata and daily orders are outside this inventory. For a single PDF, the published S3 key is `data/pdf/year=YYYY/english/FILENAME`. Find official legal authority in the signed judgment or case record.
