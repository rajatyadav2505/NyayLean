# Which Acts were repealed, and why?

[Search the repeal register](statute_examples_repeals.tsv). Each row gives the former Act's title, its printed year and number, and the instrument the Legislative Department identifies as repealing it. For an individual case, read the repeal clause, its commencement instrument, the savings and any applicable judgments. A repeal event can coexist with continuing legal effects.

## Coverage

| Material | Coverage in this repository | Evidential value |
|---|---:|---|
| Legislative Department directory, June 2014 to 2025 | All 1,724 printed entries | The department identifies the repealing instrument. The date in its short title can differ from the effective date. |
| Repealing and Amending Act, 2023 | All 35 First Schedule and 41 Second Schedule entries | Section 2 expressly repeals all 76. Section 4 protects specified matters. The Third Schedule amends the Factoring Regulation Act. |
| Repealing and Amending Act, 2025 | All 71 First Schedule entries | Section 2 expressly repeals all 71. Section 4 contains savings. The Second Schedule amends four surviving Acts. |
| Six replacement statutes | Six repeal clauses and their effective dates | The table below identifies the precise legal event and the continuing effect modeled. |

The 147 schedule entries and five of the six individually modeled former Acts appear in the directory. Count them once. The directory covers a bounded period and its serial numbers run from 1 to 1,725 with a printed jump from 1,711 to 1,713 on PDF page 156. We preserved the gap. Three early entries use regnal citations and leave the year column empty. Four entries give state Act numbers. Some titles use a different year from the Act number. Use the printed serial to reconcile a row with the source. [Legislative Department directory](https://www.legislative.gov.in/static/uploads/2026/03/91680c7f82e4613a3ff0426aaab15d9b.pdf)

**Three repealer citations conflict.** Directory serials 672, 733 and 834 cite Act 23 of 2023 for the Coal Mines (Conservation and Development) Act, the Metal Corporation (Nationalisation and Miscellaneous Provisions) Act and the Andhra Scientific Company Limited (Acquisition and Transfer of Undertakings) Act. Their Act identifiers appear in the enacted First Schedule of **Act 37 of 2023**. The TSV preserves the three directory readings and the Lean schedule follows the enactment. The audit identifies these cases explicitly. [First Schedule, printed page 3](https://www.indiacode.nic.in/bitstream/123456789/19719/1/A202337.pdf#page=3)

## Why an Act appears

For every directory entry, the final column records the legal basis the department gives for its inclusion. For the 147 scheduled Acts, the two enacted lists support the repeal directly. The 2023 Second Schedule consists of appropriation legislation for specific financial periods. The 2025 Act's Statement of Objects and Reasons describes a periodic review of spent, obsolete or unnecessary legislation. The statement gives collective reasons. An individual policy motive needs additional evidence. [2023 Act, §§2–4 and Schedules I–III](https://www.indiacode.nic.in/bitstream/123456789/19719/1/A202337.pdf) · [2025 Act, §§2–4, Schedules I–II and Statement of Objects and Reasons](https://www.indiacode.nic.in/bitstream/123456789/22046/1/A2025-37.pdf) · [Government backgrounder](https://www.pib.gov.in/FactsheetDetails.aspx?ModuleId=16&NoteId=150601&id=150601&lang=1&reg=46)

An amending Act may have already changed the parent Act's text. For example, the 2025 First Schedule names the Banking Regulation (Amendment) Act, 2020. The General Clauses Act §6A generally preserves an operative express insertion, substitution or omission in a Central Act or Regulation when its amending enactment is repealed by a qualifying instrument, unless a different legislative intention appears. The Lean model exposes each condition. [General Clauses Act, 1897, §§5–6A](https://www.indiacode.nic.in/bitstream/123456789/2328/1/189710.pdf#page=9)

## Replacement and savings examples

| Former Act | Repeal date | Repealing provision | Question answered in Lean |
|---|---|---|---|
| Indian Post Office Act, 1898 | 18 June 2024 | Post Office Act, 2023 §16 | Does a prior rule, order or notification remain in force to the relevant extent? The answer depends on the subject, consistency and supersession. [Act](https://www.indiacode.nic.in/bitstream/123456789/20064/1/A2023-43.pdf#page=6) · [S.O. 2352(E)](https://egazette.gov.in/WriteReadData/2024/254753.pdf) |
| Indian Penal Code, 1860 | 1 July 2024 | Bharatiya Nyaya Sanhita §358 | Can a proceeding for a penalty incurred under the old Code still be instituted? The selected saving allows this even where there was no pending application at commencement. [§358(2)(c), (e)](https://www.indiacode.nic.in/bitstream/123456789/20062/1/a2023-45.pdf#page=108) · [S.O. 850(E)](https://www.mha.gov.in/files/whats_new_documents/BhartiyaNyayaSanhita_24022024.pdf) |
| Code of Criminal Procedure, 1973 (Act 2 of 1974) | 1 July 2024 | Bharatiya Nagarik Suraksha Sanhita §531 | Was the same appeal, application, trial, inquiry or investigation pending immediately before commencement? That finding triggers the modeled saving in §531(2)(a). [§531](https://www.indiacode.nic.in/bitstream/123456789/21920/1/the_bharatiya_nagarik_suraksha_sanhita%2C_2023.pdf#page=172) · [S.O. 848(E)](https://www.mha.gov.in/sites/default/files/BharatiyaNagarikSurakshaSanhita_24022024.pdf) |
| Indian Evidence Act, 1872 | 1 July 2024 | Bharatiya Sakshya Adhiniyam §170 | The evidence saving expressly includes a pending proceeding as well as the narrower named categories. Unknown pendency yields an unresolved answer. [§170](https://www.indiacode.nic.in/indiacode/bitstream/123456789/20063/1/aa202347.pdf#page=51) · [S.O. 849(E)](https://www.mha.gov.in/sites/default/files/BharatiyaSakshyaAdhiniyam_24022024.pdf) |
| Income-tax Act, 1961 | 1 April 2026 | Income-tax Act, 2025 §536 | For the modeled transition in §536(2)(h), a past benefit can become income of a subsequent year under its former head where the repealed Act would require inclusion. Finance Act, 2026 §122 substituted the clause. The example uses ordinary April-start tax years. [Original Act](https://egazette.gov.in/WriteReadData/2025/265620.pdf#page=491) · [2026 amendment, pp. 65–66](https://egazette.gov.in/WriteReadData/2026/271439.pdf#page=65) |
| Bankers' Books Evidence Act, 1891 | 1 October 2026 | Bankers' Books Evidence Act, 2026 §16 | The Act modernises evidentiary rules for digital banking. A paper printout from a digitally maintained book calls for the Second Schedule certificate. The 1891 Act has separate savings for prior certificates and proceedings. This repeal postdates the directory's coverage. [Act, §§2–3, 16](https://financialservices.gov.in/sites/default/files/Act-Policies/2026-11/Bankers-Books-Evidence-Act--2026.pdf) · [Commencement](https://www.pib.gov.in/Pressreleaseshare.aspx?PRID=2309122&lang=2&reg=48) |

The July 2024 notifications excepted BNS §106(2) and its corresponding BNSS First Schedule entry. The function `commencedByJulyNotifications` answers what those instruments commenced. A determination for another date requires checking subsequent notifications.

The register records statutory repeal. It does not exhaust expiry, partial repeal, territorial variation, judicial invalidation or recommendations for reform. The selected rules operate on supplied legal and factual premises. Territorial extent, later changes, other savings and judicial interpretation require separate examination.

## Territorial repeal and commencement evidence

| Former Act | Source finding | Savings or evidence still needed |
|---|---|---|
| Bengal Indigo Contracts Act, 1836, Act 10 | Uttar Pradesh Revenue Code, 2006 (U.P. Act 8 of 2012), §230(1) and First Schedule, List A, entry 5, repealed the Act in Uttar Pradesh. Section 230 came into force on 11 February 2016 under the notification recorded at §1. | Section 230(2)(a) leaves continuance in Uttarakhand unaffected by this repeal. Section 230(2)(c)–(e) saves specified effects, including accrued rights and remedies. [Extent and commencement note, p. 1](https://indiacode.gov.in/server/api/core/bitstreams/f50138e5-b801-4ade-b326-73043132a9e5/content#page=1) · [§230, p. 90](https://indiacode.gov.in/server/api/core/bitstreams/f50138e5-b801-4ade-b326-73043132a9e5/content#page=90) · [Schedule, p. 94](https://indiacode.gov.in/server/api/core/bitstreams/f50138e5-b801-4ade-b326-73043132a9e5/content#page=94) |
| City of Bombay Municipal (Supplementary) Act, 1888, Act 12 | Maharashtra Repealing Act, 2016 (Mah. Act XXXI), §2 and Schedule entry 3 name this enactment. The Governor's English translation appeared in the Maharashtra Gazette on 24 August 2016. | Section 3 saves specified accrued rights, liabilities, related remedies and other enactments incorporating the repealed Act. It also bars revival of a matter already out of force. This evidence addresses Maharashtra. [Gazette, §§2–3 and Schedule, pp. 1–3](https://cdnbbsr.s3waas.gov.in/s36a4cbdaedcbda0fa8ddc7ea32073c475/uploads/2025/02/20250211472989.pdf) |
| Indian Telegraph Act, 1885 and Indian Wireless Telegraphy Act, 1933, directory serials 37 and 92 | Telecommunications Act, 2023 §60(1) names both Acts. Under §1(3) the Government can set different commencement dates for individual provisions. The Ministry's Rajya Sabha answer of 6 August 2026 lists three tranches and omits §60. The later 21 August Gazette commences §3(7) alone. | A search reviewed on 10 December 2026 found no verified Gazette notice commencing §60. Its effective date remains unresolved in this register. Section 60(3), when operative, specifically addresses transmission lines under Electricity Act §164 and Telegraph Act Part III. [Telecommunications Act, §§1 and 60](https://www.indiacode.nic.in/bitstream/123456789/20101/1/a2023-44.pdf#page=24) · [Rajya Sabha answer 2090](https://sansad.in/getFile/annex/271/AU2090_GeW0T8.pdf?source=pqars) |

The four Gazette notices cover specified whole sections and subprovisions. None furnishes an effective date for §60. [S.O. 2408(E), effective 26 June 2024](https://egazette.gov.in/WriteReadData/2024/254854.pdf) · [S.O. 2623(E), effective 5 July 2024](https://egazette.gov.in/WriteReadData/2024/255172.pdf) · [S.O. 3368(E), effective 23 June 2026](https://egazette.gov.in/WriteReadData/2026/273762.pdf#page=2) · [S.O. 4616(E), effective 21 August 2026](https://egazette.gov.in/WriteReadData/2026/275656.pdf#page=2)

## Run or inspect

The TSV is UTF-8 with tab-separated columns. From a Lean file importing `NyayLean.Statutes`, run the examples below. The verification command checks every printed serial and each schedule's year, number and repealer against the directory.

```lean
import NyayLean.Statutes
open NyayLean.Statutes

#eval (lookupRepeals "1974" "2").map (fun entry => entry.repealedBy)
#eval scheduledRepeal 1886 11
#eval crpcSaving .inquiry none
#eval evidenceActSaving .otherProceeding (some true)
```

```sh
python3 data/statute_examples_verify.py
```

The statutory module also models RTI Act §6(3). A request that belongs with another authority can meet the five-day outer limit and still fail the separate requirement to inform the applicant immediately. [Right to Information Act, 2005 §6(3)](https://www.indiacode.nic.in/bitstream/123456789/2065/5/a2005-22.pdf#page=7)
