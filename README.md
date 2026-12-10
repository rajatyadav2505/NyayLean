# NyayLean

Explore Indian law through reproducible source registers, conditional legal models and proofs checked by Lean 4.19.0. The explorer runs entirely in the browser. Research selections stay on the device.

[Open the explorer](https://raw.githack.com/rajatyadav2505/NyayLean/gh-pages/web/index.html) · [Builds and downloadable site](https://github.com/rajatyadav2505/NyayLean/actions/workflows/check.yml)

## What you can do

- **Explore sources.** Search Act titles, landmark cases, orders, repeal records and archived Supreme Court Reports PDF filenames. Open the issuing authority's text, inspect a scoped Lean declaration where available, and see what the register establishes.
- **Check legal status.** Filter the [legal status register](https://raw.githack.com/rajatyadav2505/NyayLean/gh-pages/web/status.html) for outdated law, grey areas or conflicts. Each finding identifies the affected provision, authority, reasons and limits. Browse the questions a bench referred or left open, or inspect which parts of a repealed Act may still apply.
- **Test arguments.** Select a topic and mark each fact yes, no or unknown. The engine enumerates alternative proof paths, missing premises and contrary facts. Combine supported grounds to generate submissions beyond the prewritten examples. Open each path for authority, evidence to establish and the opposing argument.
- **Check constitutional conflicts.** Browse the official Constitution, follow article references, and compare pairs of modeled legal propositions. The checker looks for the same issue, subject, factual setting and overlapping dates, then supplies a witness when the two answers differ. Judicial invalidation and express overruling require a separate, cited decision.
- **Review a judgment.** The [judgment review](https://raw.githack.com/rajatyadav2505/NyayLean/gh-pages/web/review.html) ties each finding to the judgment, a stated interpretation and an explicit set of premises. Change the assumptions to see which conclusions survive. In the [Harsora argument audit](https://raw.githack.com/rajatyadav2505/NyayLean/gh-pages/web/judgments.html#harsora/harsora-male-joinder), inspect the lower court’s proposition, the counterexample, the Supreme Court passage and the cited Maxwell pages. The companion [logic checker](https://raw.githack.com/rajatyadav2505/NyayLean/gh-pages/web/logic.html) accepts your own premises and conclusion. It returns a counterexample when one exists or identifies inconsistent premises.
- **Read legal maxims.** Browse Broom’s 1874 American edition, its chapter discussions and alphabetical register. Four Indian Supreme Court applications connect historical maxims with current questions about hearing, causation, statutory context and adverse inference.
- **Compare other countries.** The International view explains how Catala models French benefits and selected US tax provisions, and how New Zealand’s Better Rules team worked with policymakers to express legislation in code. It identifies the method used in each example.

## Use NyayLean with an AI agent

Claude, Codex, Grok and other agents can use the same versioned JSON interface through a local shell. MCP clients can launch `python3 /absolute/path/to/NyayLean/scripts/mcp_server.py` and call `nyaylean_discover` and `nyaylean_query`. The engine processes case details on the machine running it.

An assistant with web access can also read the exported paths for one topic and work through them in chat. Give it this prompt.

> Open https://github.com/rajatyadav2505/NyayLean/blob/main/docs/agent-interface.md and follow the guide. Discover the closest modeled topic and ask for the forum, stage, relief, dates and each side’s evidence. With a shell or MCP connection, run the evaluation and report its mode. With web access only, read the topic index and relevant pack, inspect all alternative paths for each candidate under the same assumptions, and label the result “review of exported Lean paths.” Show the authority, counterargument and missing evidence for each request. Keep case facts out of public URLs. Without web or execution access, prepare an intake JSON for me to run.

Read-only discovery uses two public files and needs no account. Open the index, then the relevant topic. For each joint route, check every constituent ground. List the unresolved facts on each surviving alternative. [Public topic index](https://raw.githubusercontent.com/rajatyadav2505/NyayLean/gh-pages/web/agent-topics/index.json) · [How to read an exported route](docs/agent-interface.md#review-exported-paths-in-chat)

From the repository root, discover the modeled topics and try the fictional case with Python alone.

```sh
echo '{"schemaVersion":"1.0","operation":"discover"}' | python3 scripts/agent_protocol.py -
python3 scripts/agent_protocol.py --engine snapshot examples/agent-intake.json
```

To recompute the same case in Lean, install Elan and run both commands below.

```sh
lake build
python3 scripts/agent_protocol.py --engine live examples/agent-intake.json
```

An intake supplies registered fact IDs with `true`, `false` or `null` and optional evidence references. The worked case records each side’s account of an earlier maintenance award. The model supports requesting disclosure. Adjustment depends on the missing order and what it covers. Keep case files and identity keys in a private directory outside this repository. [Agent guide](docs/agent-interface.md) · [Fictional intake](examples/agent-intake.json) · [Request schema](schemas/agent-request.schema.json) · [Response schema](schemas/agent-response.schema.json)

To test an argument that the register does not already encode, use `checkInference`. Give the agent each proposed legal premise with its citation and pinpoint, the facts with their evidence, and the conclusion. Lean can produce a counterexample, identify inconsistent premises, or confirm that the conclusion follows within the stated model. The [worked inference](examples/agents/check-inference.request.json) starts with a disputed premise so you can see which evidence would change the result. [Agent instructions for new arguments](docs/check-inference.md) · [Search for prior use in the court PDFs](docs/private-sci-search.md)

## Coverage

| Collection | What is included |
| --- | --- |
| Constitution of India | The complete official edition dated 10 September 2026, accessible at source. The local index contains 506 printed article headings, including omitted entries, and all twelve Schedules. The published build extracts literal article references with PDF locations. Selected constitutional rules and cases have substantive Lean models. |
| India Code | Central Acts catalogue and all State/UT Act collection locators. The [source snapshot](data/india_code/coverage.json) states individual records captured and published denominators. The checked-in snapshot includes all 848 Central and 10,615 State/UT Act records across the 37 Acts collections. The [national catalogue](https://raw.githack.com/rajatyadav2505/NyayLean/gh-pages/web/national.html) supports per-jurisdiction search. |
| Enactment and repeal | 860 chronological Central Act entries through the directory’s 2025 cutoff, 21 individually sourced assents for 2026 and 1,724 entries in the official 2014–2025 repeal directory. There are 147 enacted schedule entries, six replacement examples and selected savings and commencement rules. Collections overlap. |
| SCI landmark and recent material | 126 entries across the official landmark series for 2017–2026, plus snapshots of 25 latest judgments and 25 latest orders. The public homepage panels rotate. Dates, document locators, acquisition scope and exclusions are recorded in [the SCI register](data/sci/coverage.json). |
| Vanga / Dattam Labs | 43,590 English PDF member appearances in 77 annual partitions, 1950–2026. There are 38,410 distinct filenames. Archive membership alone does not establish case identity or a holding. [Attribution and snapshot](data/vanga/README.md) |
| Maxwell | The uploaded sixth edition (1920), with its 13 chapters, 20 page-linked interpretive principles and 12 Indian Supreme Court authorities. The register distinguishes Maxwell’s historical account from the Indian court’s use of a principle. [Interpretation register](data/interpretation/maxwell.json) |
| Broom | 105 principal chapter headwords and 618 entries from the separate alphabetical OCR register. The registers overlap. Each entry points back to the public scan. [Edition and Indian authorities](data/maxims/README.md) |

The [Central Act verification register](data/act_texts/runs/joined-coverage.json) reports combined coverage across government and publisher-matched editions. The [per-Act table](data/act_texts/runs/joined-acts.tsv) shows where every attachment listed by India Code was verified and where only some editions could be retrieved. For the 49 latest State and Union Territory candidates, the direct-and-mirror acquisition verified 37 PDFs covering 34 Acts. [State and Union Territory results by Act](https://github.com/rajatyadav2505/NyayLean/tree/source-snapshots/state-act-texts/repairs/48511682377-1/48514856969-2)

The project contains selected substantive formalizations. Most national records supply metadata and links. Entry in a register alone does not determine current force, legal validity or the result of a dispute. For example, the official chronological directory and an enacted repeal schedule can disagree about the repealing Act. The [repeal audit](data/statute_examples_repeals.md) preserves three such citation differences. The [India Code reconciliation](data/india_code/README.md) identifies Acts the portal still lists after judicial invalidation.

## Build and run

Install a Lean toolchain manager such as Elan, Python 3.10+ and Node.js. Lake selects the pinned Lean release.

```sh
git clone git@github.com:rajatyadav2505/NyayLean.git
cd NyayLean
lake build
python3 scripts/check.py
python3 scripts/site.py
python3 -m http.server 8000 --directory dist
```

Open [the local explorer](http://localhost:8000/web/). For the extended cross-reference view, install Poppler and run the following. The extractor validates the official PDF’s SHA-256, distinguishes body pages from contents pages, and emits an audit of unmatched headings and located references.

```sh
python3 scripts/constitutional_references.py --output /tmp/nyaylean-constitutional-refs.json
python3 scripts/site.py --references /tmp/nyaylean-constitutional-refs.json
```

## What Lean establishes

The argument engine checks every branch of a finite rule expression under the specified premises. A proof of completeness establishes that every supported path in that language is enumerable. The conjunction theorem applies to any finite list of selected grounds. The source rule, its legal interpretation and the truth of litigant-supplied facts all have to be examined separately. The [prior-use view](https://raw.githack.com/rajatyadav2505/NyayLean/gh-pages/web/prior-use.html) searches attributed submissions and links to the relevant paragraphs. It distinguishes the advocate’s submission, the opposing response and the court’s treatment. The only way to establish prior use is historical research, and an incomplete reporting corpus limits that inquiry.

An example is *Rajnesh v Neha*. The earlier proceeding and the later proceeding support an application for disclosure. A relevant prior award adds a ground for considering adjustment. A dispute about an identifiable affidavit entry with relevant documents supplies a separate ground for seeking production. The tool can combine these requests and trace the evidence required for each. The court retains its discretion over the requests and the quantum.

[Engine and completeness proof](NyayLean/Arguments.lean) · [Conjunctions](NyayLean/Combinations.lean) · [Rule register](data/arguments/rules.json) · [Judgments](NyayLean/Judgments.lean) · [Conflict checker](NyayLean/Conflicts.lean) · [Constitution](NyayLean/Constitution.lean) · [Statutes](NyayLean/Statutes.lean)

## Reproduce or extend the sources

Follow the individual collection instructions, or run the [national snapshot workflow](.github/workflows/national-snapshot.yml). Source retrieval records hashes and failures where available. Some government endpoints impose access limits. A date on a retrieval receipt is distinct from a decision date, assent, commencement, amendment or effective repeal.

```sh
python3 scripts/india_code.py --scope all --checkpoint /tmp/nyaylean-scope-cache --output /tmp/nyaylean-national
python3 scripts/act_texts.py /tmp/nyaylean-bare-acts --inventory /tmp/nyaylean-national/central_acts.jsonl
python3 scripts/sci.py index --out /tmp/nyaylean-sci-index
python3 scripts/sci.py download --collection all --source data/sci --out /tmp/nyaylean-decisions
python3 scripts/vanga.py check
```

To formalize another provision or holding, identify the operative clause or judicial proposition, record its primary text and pinpoint, and specify the affected parties, period, exceptions and unresolved findings. Encode the rule in a Lean module and test a boundary case. To expose it in the argument builder, add premises, authority, counterargument and evidence to the rule register, then run `python3 scripts/engine.py --write` and `python3 scripts/combinations.py --write`. Regenerate source fingerprints with `python3 scripts/catalogue.py --write` after reviewing a source change. The build checks the Lean outputs against the browser’s outputs.
