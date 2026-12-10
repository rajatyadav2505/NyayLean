# Use NyayLean from an AI agent

An assistant with web access can inspect the exported argument paths for a topic. A shell or a local MCP connection can evaluate the same paths against a structured intake. In each case the caller chooses the factual assumptions. A litigant can use the same files and commands directly.

## Review exported paths in chat

1. Open the public index and follow `topics[topicId].url` for the closest topic. Use its `facts` dictionary to read each predicate in full. If no topic covers the issue, state the gap. The files are public downloads. Keep case details, document references and intake JSON in your private working notes. The public URLs take no case data. [Topic index](https://raw.githubusercontent.com/rajatyadav2505/NyayLean/gh-pages/web/agent-topics/index.json) · [Maintenance pack](https://raw.githubusercontent.com/rajatyadav2505/NyayLean/gh-pages/web/agent-topics/maintenance.json)
2. Assign each relevant fact `true`, `false` or `null` for one stated scenario. Record who asserts each fact, any contrary account and the passage supporting the assignment. A missing order or a disagreement about its terms usually leaves the corresponding fact unknown. An omitted fact stays unknown.
3. For each rule in `rules`, examine every alternative in `paths`. In one path, `f:prior` requires the fact `prior`. An `r:` token identifies a rule step whose supporting premises are already expanded in that path. Mark a path **contradicted** if any required fact is false, **conditional** if none is false and any is unknown, or **supported** if all are true. Mark the rule **supported** if any path is supported, **conditional** if at least one path remains conditional and none is supported, or **contradicted** if every path is contradicted.
4. For a candidate in `jointArguments`, each `routes` entry contains one path per listed ground. Check all the facts across those constituent paths under the same scenario. One false fact contradicts that joint route. A fully true joint route supports the conjunction. Apply the same rule across alternative joint routes. Check separately whether the court can grant the proposed remedies together.
5. Report the rule or grounds, result, decisive facts, each genuinely open alternative and the document that could resolve its missing premises. Use `sourceId` to look up the authority in `sources`, then open the cited `pinpoint`. Include the rule's `counterargument` and `evidenceNeeded`. Label the method **review of exported Lean paths**. Reserve `live-lean` for a result returned by a live execution.

For example, if `prior` and `later` are true and `award` is unknown, `disclose` is supported and `adjust` is conditional on the earlier order. For `supplement`, either `changed` or `newInfo` can supply a route. If the first is false and the second unknown, the rule remains conditional. A supported rule describes what follows under the stated inputs. The court assesses the evidence and decides relief.

If the assistant cannot open the pack or run a local tool, give it the topic’s fact definitions or the fictional intake below. It can draft a versioned request for local evaluation and identify any missing information. Leave unverified topic or fact IDs for discovery.

## Run a fictional case

From the repository root, use Python 3. The bundled example describes two maintenance proceedings and a disagreement about an earlier award. It contains no personal records.

```sh
printf '%s\n' '{"schemaVersion":"1.0","operation":"discover"}' | python3 scripts/agent_protocol.py -
python3 scripts/agent_protocol.py --engine snapshot examples/agent-intake.json
```

The first command returns the registered topics, their fact IDs and candidate rule IDs. The second evaluates the example against the bundled enumeration. To run against Lean, use the repository's pinned Lean toolchain, build the project and select the live engine.

```sh
lake build
python3 scripts/agent_protocol.py --engine live examples/agent-intake.json
```

Check the response's `engine.mode` before describing how it was evaluated. A caller can submit the same JSON on standard input or pass a local filename. Source documents stay with the caller. Use an opaque local case ID and short locator strings. Keep client materials and generated reports outside the checkout, especially before pushing to a shared repository. A hosted assistant receives any information placed in its chat or tool request. A local adapter can transmit just the fact IDs and values, keeping its evidence key private.

[Worked intake with source-linked statements](../examples/agent-intake.json) · [Shorter request](../examples/agents/maintenance.request.json) · [Request schema](../schemas/agent-request.schema.json) · [Response schema](../schemas/agent-response.schema.json)

## Connect an MCP client

For an assistant that supports the Model Context Protocol over standard input and output, configure a local server. Replace the example absolute path with the path of your checkout and select the local Python executable. A client using the common `mcpServers` configuration can use this entry. Other clients expose the same command and argument fields in their settings.

```json
{
  "mcpServers": {
    "nyaylean": {
      "command": "python3",
      "args": ["/absolute/path/NyayLean/scripts/mcp_server.py", "--engine", "snapshot"]
    }
  }
}
```

This snapshot configuration works with Python alone. To evaluate through the pinned Lean toolchain, run `lake build` and replace `snapshot` with `live`. Call `nyaylean_discover` with `{}`, then call `nyaylean_query` with the example request object itself as its arguments. Read `engine.mode` in the returned JSON. An MCP client can display the structured result or its equivalent text payload.

## Prepare the intake

Keep a separate private case note. Record the following information before deciding which topic and fact IDs fit. If the client cannot provide an item, record what is missing and which conclusion might change.

| Ask the litigant for | Record in the private note | Effect on this version of the engine |
| --- | --- | --- |
| Jurisdiction and forum | Country, state or Union Territory, court or tribunal and territorial connection | Helps the reviewer choose and verify the applicable law. Record them in the optional `caseContext.jurisdiction` and `caseContext.court` fields. |
| Proceeding and stage | Type of case, existing orders, pending applications, appeal or trial stage | Record the posture in `caseContext.stage`. Map it to a fact only if the complete registered proposition fits. |
| Dates | Relevant acts or omissions, filing, effective dates, orders, service and upcoming deadlines | Use optional `caseContext.relevantDates` entries with an event label and a calendar date in YYYY-MM-DD form. A transition topic may ask whether a proceeding was pending on a particular date. The caller determines that predicate from sources. The engine does not compute a deadline from a date. |
| Relief sought | Exact order requested, from which forum and against whom | Record the request in `caseContext.reliefSought` and compare it with the candidate rule. A requested remedy does not establish its prerequisites. |
| Established points | Admitted propositions or findings, with document ID, date and paragraph or page | Submit `true` for a supplied premise. Submit `false` only when asserting its negation. The evaluator accepts the supplied valuation. |
| Disputed or unavailable facts | Each account, what supports it, who holds the missing document and the narrow question that would resolve the dispute | Submit `null`, or omit the fact. Both leave it unknown. A party's denial or a missing file alone does not establish the opposite. |
| Evidence and authorities | An evidence key for case documents, and a separate list of enactments, versions, judgments and pinpoints | A fact’s optional `evidence` strings preserve references for the reviewer. The selected rule supplies the legal citations. References do not change a truth value or cause a file to be read. |
| Opposing account | Strongest contrary reading of the law and strongest contrary account of the facts | Use `caseContext.opposingPosition` for the rival account. Keep contested premises unknown in the baseline. Submit separate, explicitly labelled copies of the request to test each side’s assumptions. |

The strict request accepts the fields in the request schema. The optional `caseContext` travels with the result so a reviewer can read it beside the derivation. Its strings allow up to 2,000 characters each and an event label allows 256. Changing this context alone leaves every derivation unchanged. Keep a fuller chronology and identifying details in the private case note. For an optional structured evidence ledger, use `case.parties`, `case.sources` and `case.assertions`. Each assertion names a topic fact, a statement, a status and an array of source IDs. A party ID is optional. Use `evidenced`, `alleged`, `denied`, `disputed` or `unknown`. An evidenced assertion needs a declared source. Every referenced source and party ID must resolve locally. These records and any resulting `assumptionNotes` annotate the scenario. Only `facts.*.value` drives the rule evaluation.

The optional `caseId` is a label of up to 256 characters. Every submitted fact requires a JSON Boolean or `null` in its `value` field. Optional evidence references are nonempty strings up to 512 characters each, unique within that fact. Empty `facts` is a valid starting point for a known topic. A courtroom finding, an admission and a party’s own assertion can all be mapped to `true`; preserve their different evidential weight in the note. Use discovery to obtain the exact current IDs and full wording, including conjunctive qualifications.

### Attribute the evidence

The worked intake uses the optional `case` object to keep the parties’ accounts together with their sources. Give each party a pseudonymous `id` and `role`. Date the factual snapshot with `case.asOf` in `YYYY-MM-DD` format. The companion `caseContext` supplies the forum, chronology, stage, relief and opposing position described above. Keep the identity key and original documents outside the checkout.

Each `case.sources` entry gives a unique `id`, a document `label` and a page, paragraph or other `locator`. Each `case.assertions` entry names a registered `fact`, describes the `statement`, assigns a `status` and lists `sourceIds`. Use an optional `partyId` to attribute a statement to a declared party.

| Assertion status | How to use it in the fictional file |
| --- | --- |
| `evidenced` | E03 records a later filing. E06 records that B disputed a particular affidavit entry. Each evidenced statement identifies at least one source. |
| `alleged` | B says the earlier court made a maintenance award. E01 records B’s account. |
| `denied` | A denies that the earlier court made the award. The denial alone leaves its existence unresolved. |
| `disputed` | E01 records the disagreement. E04 omits the operative directions needed to resolve it. |
| `unknown` | No material change in finances has been established or ruled out on the available record. |

Only `facts` assigns truth values to the rule premises. For a minimal request with every maintenance fact unknown, use `{"schemaVersion":"1.0","operation":"evaluate","topic":"maintenance","facts":{}}`. Check the full wording before mapping a fact. For instance, `prior` requires the same parties, the same claim and an earlier maintenance proceeding under another statute. A claim number alone leaves that predicate unresolved. If you want to test one party's account, save a copy with a distinct hypothetical `caseId` and document the changed assumption.

## Read the example

The fictional parties agree that a later Maharashtra maintenance application concerns the same parties and claim as an earlier proceeding under another statute. They disagree whether the earlier court made a relevant award. The later prayer seeks disclosure and expressly disclaims variation of the earlier order. One party identifies a disputed affidavit entry and asks for payroll records. The other disputes possessing them. The note makes no finding on the earlier award or possession.

| Fictional reference | What the citation establishes in the example |
| --- | --- |
| E01, joint case note ¶¶2–3 | Identifies both proceedings. Records disagreement over the earlier award. |
| E02, earlier filing receipt p. 1, and E03, later petition caption and ¶6 | Identify the earlier and subsequent proceedings. A filing receipt alone would not prove an award. |
| E04, earlier order-sheet extract p. 2 | Lacks the operative directions. The signed order would help decide whether `award` holds. |
| E05, later prayer p. 4 | Expressly disclaims seeking variation. This supplies a contrary fact for the modeled variation request. |
| E06, objections ¶5, and E07, response ¶3 | Identify the contested entry and disagreement over who holds the payroll records. |

Read the individual rule results. Its structured ledger deliberately records competing assertions about the same `award` fact while its scenario value remains `null`. The example supports `disclose`, leaves `adjust` conditional on `award`, contradicts the factual basis of `variation` and leaves `production` conditional on `material`. The court still decides what to grant. To see the difference an operative order could make, use a separate copy and change only `award.value` to `true`. Mark the new reference or state expressly that this is a hypothetical. A citation for the disclosure and adjustment directions is *Rajnesh v Neha*, 2020 INSC 631, Part B, VI(a)(i)–(iii), p. 55. [Judgment at the Chhattisgarh State Judicial Academy](https://www.csja.gov.in/study/Rajnesh%20Vs.%20Neha.pdf#page=55)

## Test an argument outside the registered topics

Send a `checkInference` request through the same CLI or `nyaylean_query` MCP tool. Translate the proposed reasoning into propositions and identify the source and pinpoint supporting each legal premise. Run competing factual accounts separately. A counterexample identifies a possible combination of assumptions that defeats the inference. The response records legal acceptance and prior use as unresolved. [Inference format and sample](check-inference.md)

## Check whether an argument appears in the court records

Use the [private Supreme Court page search](private-sci-search.md) to look for a distinctive phrase in the verified court PDFs. It returns the case and physical PDF page. Read that page to identify who advanced the point and how the court treated it. Record the query, source edition and pages searched. Different wording, unreported submissions and pages without extractable text can all leave prior use unresolved.

## Interpret a response

| Field or status | How to read it |
| --- | --- |
| `ok`, `error` | A successful response has `ok: true`. Invalid requests and processing failures carry a machine error code and message. An evaluation or input error exits with code 2. Handle `invalid_request`, `input_unavailable`, `engine_unavailable` and `engine_inconsistent`. Default evaluation runs live Lean. To use the bundled route, explicitly request the snapshot engine. |
| `supported` | At least one modeled path has every required premise supplied as true. |
| `conditional` | No supported path exists. At least one path has unknown premises and no contradicted premise. |
| `contradicted` | Every path contains a premise supplied as false. Inspect the individual paths to identify it. |
| `facts`, `basis` | `unknown` means the value is null, even if evidence references document a dispute. An assigned true or false with a reference is `referenced`; without one it is `reported`. Check the explicit `value` to understand the assumption. |
| `paths`, `minimumChanges` | Read the premises and rule steps for each route. A listed change identifies a missing premise or a supplied contrary fact to revisit. It gives no numerical probability and creates no evidence. |
| `analysis` | Gives a summary and counts, names supported requests, lists the minimum missing facts for still-open routes, and identifies contradicted candidates. |
| `rules`, `jointArguments` | Rule candidates are registered legal submissions. A joint argument combines registered grounds. Inspect its `grounds`, citations, evidence needs and opposing arguments. A joint hypothesis still requires checking compatibility of remedies and procedure. |
| `citations`, `sources`, `priorUse` | Resolve each citation’s source ID and pinpoint. Prior-use records separate submitted arguments, opposition and judicial treatment. A match establishes attributed use in the reviewed sample only. A missing match or unverified joint history leaves the wider record open. |
| `engine` | The modes are `registry` for discovery, `live-lean` for evaluation by Lean and `verified-enumeration` for the bundled calculation. Its scope and theorem names identify what the calculation covers. Legal applicability, source currency, actual facts and disputed evidence need independent review. |

## Prompt for a tool-using assistant

Give Claude, Codex, Grok or another assistant the guide URL and the prompt below. An assistant that can only open public URLs can use the topic-pack workflow above.

```text
Open https://github.com/rajatyadav2505/NyayLean/blob/main/docs/agent-interface.md.
Use local discovery or the public topic index and show me the full fact
wording for the closest topic. If the issue is outside every registered
topic, explain the gap. Keep my private documents outside the repository.

Build a private chronology and evidence key. Ask for the forum, stage,
relief, material dates, strongest opposing account and missing evidence
only where they affect the analysis. Distinguish findings, admissions,
allegations and disputed inferences. Put only schema fields in the request.
Keep contested facts null in the baseline. Label any alternative hypothesis.

Run the local CLI or MCP tool if available. With web access only, do a
review of exported Lean paths using the relevant topic pack. With neither
capability, prepare JSON for me to run. Report the method, assumptions,
rule IDs, cited authorities and pinpoints, missing or contrary facts,
credible opposing arguments and what document could resolve each gap.
Open the legal sources before relying on them. For each useful result,
explain the limited order a party could request. Separate attributed prior
use from the court’s ruling. If testing multiple scenarios, change identified
premises and report exactly which conclusions changed. Return the analysis
to me for review; any external filing or communication is a separate action.
```
