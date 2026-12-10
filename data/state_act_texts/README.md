# State and Union Territory Act texts

The checked-in selection contains 49 candidates across all 36 India Code State and Union Territory *Acts* collections, based on 10,615 inventory records observed on 10 December 2026. For each collection it includes every title tied for the latest eligible catalogued enactment date. The date printed on a Gazette text can differ. A territory’s directory may include a Central law extended or applied to that territory. [Official India Code portal](https://indiacode.gov.in/) · [Full source capture](https://github.com/rajatyadav2505/NyayLean/actions/runs/48506179783)

[Selection](selection.jsonl) contains the item IDs, canonical landing pages, titles and source dates. [Coverage](coverage.json) lists each jurisdiction’s totals, raw latest titles, selected IDs and date exclusions. One Kerala entry lacks an enactment date. Two entries carry future source years, 2209 in Odisha and 9668 in Chhattisgarh. Bihar’s raw latest title identifies a policy, Mizoram’s an ordinance and Manipur’s three latest titles draft translations. The selection preserves the latest dated Act candidates behind those entries. The raw source titles and dates remain available for review.

## Verified acquisition

The 10 December 2026 capture and its two bounded recovery attempts produced **37 distinct PDFs with searchable text for 34 of the 49 selected Acts**, across 23 jurisdictions. The direct capture supplied 16 identified government renditions. Another 21 PDFs matched the size and MD5 published for an India Code ORIGINAL and the independently pinned mirror object. Those copies added 18 previously uncovered Acts. Each recovered PDF links to its official bitstream and carries its own SHA-256 receipt. [Direct capture and outcomes](https://github.com/rajatyadav2505/NyayLean/tree/source-snapshots/state-act-texts/runs/48511682377-1) · [Final per-Act results and original-edition receipts](https://github.com/rajatyadav2505/NyayLean/tree/source-snapshots/state-act-texts/repairs/48511682377-1/48514856969-2)

At the end of that recovery, fifteen selected Acts lacked a verified PDF. Chhattisgarh and Lakshadweep had empty official ORIGINAL listings. The remaining 13 had listed originals and no pinned copy passed the acquisition checks. The 17 unresolved listed attachments, the source date and the affected jurisdictions are recorded in the final ledger. [Per-item ledger](https://github.com/rajatyadav2505/NyayLean/blob/source-snapshots/state-act-texts/repairs/48511682377-1/48514856969-2/joined.jsonl)

A later direct capture verified at least one PDF for 35 selected Acts. The publisher-original recovery series covered 34. Joining their item UUIDs gives **44 distinct Acts with at least one verified PDF among the 49 selected**, with 25 Acts present in both series. Five items had no verified PDF in either ledger. A separate official edition can be useful when the listed attachment is unavailable. Its receipt identifies the edition and how it was verified. [Direct capture by item](https://github.com/rajatyadav2505/NyayLean/blob/source-snapshots/state-act-texts/runs/48514075937-1/outcomes.jsonl) · [Publisher-original recovery by item](https://github.com/rajatyadav2505/NyayLean/blob/source-snapshots/state-act-texts/repairs/48511682377-1/48515334505-1/joined.jsonl)

The subsequent direct capture also verified an English rendition of the Uttar Pradesh Forestry and Horticulture University Act. Joining that run to the previous ledgers brings coverage to **45 of 49**. The Ministry of Home Affairs separately supplied a verified edition of the Chandigarh extension, with its modifications and the appended Punjab Act, bringing coverage to **46 of 49 when that alternate edition is included**. [Updated per-item outcomes](https://github.com/rajatyadav2505/NyayLean/blob/source-snapshots/state-act-texts/runs/48516892479-1/outcomes.jsonl) · [Ministry edition verification](https://github.com/rajatyadav2505/NyayLean/actions/runs/48516893059)

## Acquire the documents

The [State and Union Territory Act texts workflow](https://github.com/rajatyadav2505/NyayLean/actions/workflows/state-act-texts.yml) runs on the first publication of this selection and when the selected inventory changes. A manual run with a blank jurisdiction downloads the 49 shortlisted candidates. To download every source item for one jurisdiction, choose **Run workflow** and enter the collection’s exact name, such as **Assam** or **Jammu and Kashmir**. Capitalization is optional. The OCR field accepts installed Tesseract language packs, for example `eng+hin` or `eng+tam`.

The workflow publishes a selection artifact and numbered document artifacts for 90 days. Each document archive contains the verified PDFs, derived texts, original source URL and edition receipts, a per-item `outcomes.jsonl` and an acquisition `summary.json`. A missing original or an unsuccessful verification has its own receipt. The archive can include review-only PDFs that failed identity checks. A source edition is evidence of the retrieved document. Confirm amendments and commencement separately when determining applicable text.

Run from the repository root to check the frozen files, reproduce the complete Assam selection or retrieve the fixed latest selection locally. OCR requires Poppler, Tesseract and the named language packs.

```sh
python3 scripts/state_act_selection.py --check
python3 scripts/state_act_selection.py --jurisdiction Assam --output /tmp/nyaylean-assam-selection
python3 scripts/act_texts.py /tmp/nyaylean-state-latest --inventory data/state_act_texts/selection.jsonl --allow-official-renditions --allow-source-gaps --ocr-languages eng+hin --delay 1
python3 scripts/state_act_selection.py --audit /tmp/nyaylean-state-latest --inventory data/state_act_texts/selection.jsonl --part 1/1
```

For the complete Assam collection, use `/tmp/nyaylean-assam-selection/selection.jsonl` as the collector and auditor inventory and choose a separate cache directory. The workflow works in batches of up to 30 source items, with at most two State/UT acquisition workers running concurrently.

## Official alternate editions

Two catalogued items have separately identified official editions. For Chandigarh, the Ministry of Home Affairs issued S.O. 6090(E) on 6 November 2026. Pages 32–33 extend Punjab Act 9 of 2026 subject to modifications. The appended Punjab text begins on page 34. For Chhattisgarh, a legacy India Code copy reproduces State Act 14 of 2023, including the English enacting text on printed Gazette page 496(24). [Chandigarh extension](https://mha.gov.in/files/notice_document/NotificationPujabPrisonsUT_12112026.pdf#page=32) · [Chhattisgarh State Gazette](https://www.indiacode.nic.in/bitstream/123456789/20130/1/chhattisgarh_protection_of_media_persons_act%2C_2023.pdf)

Run `python3 scripts/state_official_editions.py /tmp/nyaylean-official-editions` to verify each PDF against the item UUID, jurisdiction and printed identifiers in the register. The verifier uses Poppler and, for scanned text, English Tesseract. Each successful receipt records the issuer, edition, exact PDF page and SHA-256 of the downloaded bytes. These receipts form a separate series from the selected DSpace ORIGINAL attachments. [Edition register](official_editions.json) · [Verification workflow](../../.github/workflows/state-official-editions.yml)

Lakshadweep's selection lists the Waqf Act, 1995. An older official Central edition identifies Parliamentary Act 43 of 1995 on page 5. The version intended by the territory's empty attachment listing remains unresolved. [Central Act for comparison](https://www.indiacode.nic.in/bitstream/123456789/8877/1/a1995-43.pdf#page=5)
