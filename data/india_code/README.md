# India Code catalogue

The source is the Legislative Department’s current India Code portal at <https://indiacode.gov.in/>. The Central and State/UT directories use its public DSpace API. Each item’s UUID identifies its portal record. Its handle is retained as reported. Several dates and titles on the portal differ from the corresponding Gazette. For example, the Central entry for the Carriage of Goods by Sea Act, 2025 records 15 February as its enactment date while the preamble attached to the same entry gives 8 August. Dates in these files preserve the portal metadata for later reconciliation with the enacted text.

On 10 December 2026 the portal’s 37 *Acts* collections contained 848 Central and 10,615 State/UT records. The checked-in snapshot includes all 11,463 item UUIDs. Each of the 36 State/UT counts reconciles with its collection receipt, and the Central file is identical to the published aggregate. Collection observation times range from 08:36 to 08:41 UTC. [Capture report](https://raw.githubusercontent.com/rajatyadav2505/NyayLean/source-snapshots/india-code/runs/48506179783-1/coverage.json) · [Per-collection receipts](https://raw.githubusercontent.com/rajatyadav2505/NyayLean/source-snapshots/india-code/runs/48506179783-1/collections.jsonl)

| File | Contents |
| --- | --- |
| `jurisdictions.jsonl` | All top-level communities discovered via the official API, including the Central community |
| `collections.jsonl` | The collection named *Acts* under each community, its source endpoint and reported membership count |
| `central_acts.jsonl` | Retrieved records for the Central *Acts* collection |
| `state_acts.jsonl` | Retrieved State and Union Territory *Acts* records |
| `coverage.json` | Exact snapshot denominators, records acquired, dates and exclusions |

The catalogue records a portal’s contents. Applicability requires the enacted provision, amendments, commencement instruments, territorial and temporal scope, savings and relevant judgments. Separate collections such as *Act Amendments*, *Acts Not Enforced*, *Repeal Acts*, *Notification* and *Central Ordinance* require their own scopes. Bills, rules and individual sections are outside this inventory. The Legislative Department’s chronological list has its own coverage and serial numbers in `data/legislative_directory`. Counts across those sources can overlap.

## Rebuild a full snapshot

From the project root, run:

```sh
python3 scripts/india_code.py --scope all --checkpoint /tmp/nyaylean-india-cache --output /tmp/nyaylean-india-snapshot
```

The output path must be new. Complete per-jurisdiction checkpoints can be reused after an interruption. The collector checks each cached collection’s reported count and retains the original retrieval timestamp. To observe changes where an authority edited a record without changing the count, start with a fresh checkpoint directory. Use `--scope central` for the Central collection. The new snapshot is published after every requested collection has passed pagination and unique-item checks. Source changes during enumeration may require a fresh run.

Browse the [jurisdiction API](https://indiacode.gov.in/server/api/core/communities/search/top?size=100) and [Central Acts collection](https://indiacode.gov.in/collections/69a0c1fb-7b22-4481-b16a-1dc59b5d02e6).

## Reconciling the Central Acts and repeal directories

Six Central Acts records also match the Legislative Department’s repeal directory by enactment year, number and title. The directory names the following repealing instruments. The Central Excise entry includes a material exception.

| Central Acts item | Repeal directory serial | Instrument identified by the directory |
| --- | ---: | --- |
| [The Legal Practitioners Act, 1879](https://indiacode.gov.in/items/7e927455-5933-4f0d-bbdb-db687dc3e130) | 30 | The Advocates (Amendment) Act, 2023 (33 of 2023) |
| [The Indian Telegraph Act, 1885](https://indiacode.gov.in/items/36ef073c-9520-42af-8142-96c3920ee2ba) | 37 | The Telecommunications Act, 2023 (44 of 2023) |
| [The Indian Wireless Telegraphy Act, 1933](https://indiacode.gov.in/items/5f44aaa7-1726-49cd-85fb-da27b78eb27c) | 92 | The Telecommunications Act, 2023 (44 of 2023) |
| [The Central Excise Act, 1944 (1 of 1944) (except as respects goods included in entry 84 of the Union List of the Seventh Schedule to the Constitution)](https://indiacode.gov.in/items/b7de3500-7d8b-4954-b89e-d97687c868ad) | 119 | The Central Goods and Services Tax Act, 2017 (12 of 2017) |
| [The Forward Contracts (Regulation) Act, 1952](https://indiacode.gov.in/items/d02c8fb1-0ef3-4aba-8771-3bb93c98988c) | 198 | The Finance Act, 2015 (20 of 2015) |
| [The State-Associated Banks (Miscellaneous Provisions) Act, 1962](https://indiacode.gov.in/items/c1b65e5a-e0a8-46cc-921a-7ac64f0d1f0d) | 417 | The Repealing and Amending Act, 2016 (No. 23 of 2016) |

The 2023 Telecommunications Act places the repeal and savings in section 60. The Ministry’s parliamentary answer dated 6 August 2026 identifies commencements through that date and omits section 60. A later Gazette notification must be checked before assigning an operative date to either telegraph entry. [Official Act](https://www.indiacode.nic.in/bitstream/123456789/20101/1/a2023-44.pdf) · [Parliamentary answer](https://sansad.in/getFile/annex/271/AU2090_GeW0T8.pdf?source=pqars) · [Official repeal directory](https://www.legislative.gov.in/static/uploads/2026/03/91680c7f82e4613a3ff0426aaab15d9b.pdf)

The Central collection also retains the Illegal Migrants (Determination by Tribunals) Act 1983, National Tax Tribunal Act 2005 and National Judicial Appointments Commission Act 2014. The Legislative Department’s chronological directory annotates judicial invalidation at serials 502, 670 and 751 respectively. The Narcotic Drugs and Psychotropic Substances Act 1985 has a provision-specific footnote at serial 519. [Official chronological directory](https://www.legislative.gov.in/static/uploads/2025/06/2a31f28fa8868c99c1f27cf7cb570547.pdf)
