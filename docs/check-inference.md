# Test an argument you supply

Use `checkInference` for an inference that has never been added to the topic register. Describe up to ten propositions, translate your cited legal premises into expressions, and state your proposed conclusion. The engine checks every Boolean assignment in the declared vocabulary. You may use this operation through local standard input or the existing MCP tool `nyaylean_query`. The input stays in the local checkout.

```sh
python3 scripts/agent_protocol.py --engine snapshot examples/agents/check-inference.request.json
```

With a built Lean project, omit `--engine snapshot` for a live Lean replay. Both modes use the certified finite reasoning model. A CLI error has `ok:false`, with a code and message, and exits with status 2. A counterexample is a successful analysis with `ok:true`.

## Read the example

A fictional advocate invokes Article 141 and asks whether a court is bound on an identified point. The intake records that the forum is an Indian court and leaves open whether the cited proposition is governing law declared by the Supreme Court. The engine can make the forum proposition true, the governing-law proposition false and the proposed conclusion false. This assignment satisfies the submitted premises. It identifies the gap an advocate would have to address. [Example JSON](../examples/agents/check-inference.request.json) · [Government edition of the Constitution](https://www.legislative.gov.in/static/uploads/2025/08/b9a933fb88c0a5afba254256bc55a3f0.pdf)

To test the alternative, change `governingLaw` to `{"value":true,"evidence":["Fictional authority comparison F-2, paras 3–7"]}`. The result is `valid` under that additional assumption. Adding a cited premise that denies `boundOnPoint` as well produces `inconsistentPremises`. That status calls for resolving the conflicting inputs before advancing the conclusion.

| Input | What to supply |
| --- | --- |
| `atoms` | Map 1–10 distinct IDs to plain-language descriptions, up to 512 characters each. IDs must start with an ASCII letter and contain at most 48 ASCII letters, digits or underscores. |
| `legalPremises` | Array of 1–16 entries, each with `expression`, `source` and `pinpoint`. State any interpretation or exception that affects the inference explicitly. A source can be a citation or URL of at most 512 characters and a pinpoint can be up to 256 characters. |
| `facts` | Assign any declared atom `true`, `false` or `null`. Each known fact needs 1–8 unique evidence references of at most 512 characters. Omitted or null assignments remain open. Use redacted local references. |
| `conclusion` | A single expression. Each expression is one of `{"atom":"id"}`, `{"not":X}`, `{"and":[X,Y]}`, `{"or":[X,Y]}` or `{"implies":[X,Y]}`. The combined premises and conclusion permit up to 256 nodes and depth 24. |

The response preserves the propositions, citations, evidence references and conclusion for replay. A `counterexample` contains values for every declared atom. A `valid` result means the conclusion holds in every assignment satisfying the inputs, with at least one such assignment. If no assignment satisfies the inputs, the engine returns `inconsistentPremises`.

Court acceptance, citation accuracy, fit to the facts and historical use need independent review. A missing exception can make an artificial inference valid. Use the source itself to check scope, dates, exceptions, jurisdiction and treatment. Use the prior-use register and page-search index to investigate earlier arguments and read the relevant paragraphs. [Private PDF searches](private-sci-search.md) · [Modeled-topic agent interface](agent-interface.md)
