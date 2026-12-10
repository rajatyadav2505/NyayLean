"use strict";

(() => {
  const el = id => document.getElementById(id);
  const categories = {merit: "Strength of reasoning", error: "Rejected interpretation", issue: "Open application"};
  const verdicts = {
    supportedInScope: "Supported in the supplied scenarios",
    counterexample: "Counterexample found",
    insufficientPremises: "Insufficient premises",
    outsideProofBoundary: "Outside the model’s scope",
    notRun: "Lean check unavailable in this build"
  };
  let data;
  let principles;

  function node(tag, text, className) {
    const item = document.createElement(tag);
    if (text !== undefined) item.textContent = text;
    if (className) item.className = className;
    return item;
  }

  function link(text, target) {
    const a = node("a", text);
    const url = new URL(target, document.baseURI);
    if (["http:", "https:"].includes(url.protocol)) a.href = url.href;
    return a;
  }

  function routeLink(record, finding) {
    return "#" + [record.id, finding.id].map(encodeURIComponent).join("/");
  }

  function factList(title, values) {
    const section = node("div");
    if (!values.length) return section;
    section.append(node("strong", title));
    const list = node("ul");
    for (const value of values) list.append(node("li", value));
    section.append(list);
    return section;
  }

  function canon(principle) {
    const card = node("details", undefined, "audit-principle");
    card.append(node("summary", principle.title), node("p", principle.test), node("p", principle.boundary));
    const citations = node("div", undefined, "audit-page-links");
    principle.pdfPages.forEach((page, index) => {
      const url = new URL(principle.sourceUrl);
      url.hash = "page=" + page;
      citations.append(link("Printed p. " + principle.printedPages[index] + " · PDF p. " + page, url.href));
    });
    card.append(citations);
    if (principle.examples.length) {
      const block = node("details");
      block.append(node("summary", "Compare modeled examples (" + principle.examples.length + ")"));
      for (const example of principle.examples) {
        const row = node("section", undefined, "audit-scenario");
        row.append(node("h5", example.label), factList("Inputs", example.inputs),
                   node("p", example.result), node("p", example.explanation));
        block.append(row);
      }
      card.append(block);
    }
    return card;
  }

  function scenarioCard(scenario, finding) {
    const proof = finding.proof;
    const card = node("section", undefined, "audit-scenario");
    const witness = proof.witnesses.includes(scenario.id);
    const supporting = proof.supporting.includes(scenario.id);
    card.append(node("h5", scenario.label));
    if (witness || supporting) card.append(node("p", witness ? "Counterexample scenario" : "Supporting scenario"));
    const factLabels = ids => ids.map(id => data.factLabels[id]);
    card.append(factList("Established in this scenario", factLabels(scenario.established)),
                factList("Denied in this scenario", factLabels(scenario.denied)),
                factList("Disputed in this scenario", factLabels(scenario.disputed)));
    const missing = proof.missing.filter(m => m.scenario === scenario.id);
    if (missing.length) {
      card.append(factList("Facts left open by the check", missing.map(m =>
        data.factLabels[m.premise] + " (" + m.state + ")")));
    }
    return card;
  }

  function showFinding(record, finding) {
    const box = el("audit-finding");
    const title = node("h3", finding.title);
    title.id = "audit-finding-title";
    const proposition = node("div", undefined, "audit-quote");
    proposition.append(node("strong", "Proposition under examination"), node("p", finding.proposition),
                       node("span", finding.attribution));
    const proof = node("section", undefined, "audit-model");
    proof.append(node("h4", "Lean check"), node("strong", verdicts[finding.proof.status] || "Unrecognized result"));
    if (finding.proof.reason) proof.append(node("p", finding.proof.reason));
    proof.append(factList("Required premises", finding.requires.map(id => data.factLabels[id])),
                 node("strong", "Conclusion tested"), node("p", data.factLabels[finding.conclusion]));
    const scenarios = node("section");
    scenarios.append(node("h4", "Modeled scenarios"));
    scenarios.append(...finding.scenarios.map(s => scenarioCard(s, finding)));
    const book = node("section");
    book.append(node("h4", "Maxwell passages used in this assessment"),
                ...finding.principleIds.map(id => canon(principles.get(id))));
    const source = link("Read the cited passage in the judgment ↗", finding.sourceUrl || record.url);
    box.replaceChildren(node("p", categories[finding.category], "audit-category"), title, proposition,
      node("p", finding.explanation), source, node("p", finding.pinpoint), node("h4", "Limits of this assessment"),
      node("p", finding.limits), proof, scenarios, book);
  }

  function showRoute() {
    if (!data) return;
    let parts;
    try { parts = location.hash.slice(1).split("/").map(decodeURIComponent); }
    catch { parts = ["?"]; }
    const [caseId, findingId] = parts;
    const record = data.cases.find(c => c.id === caseId) || data.cases[0];
    const finding = record.findings.find(f => f.id === findingId) || record.findings[0];
    const invalid = parts.length > 2 || (caseId && record.id !== caseId) || (findingId && finding.id !== findingId);
    el("audit-notice").textContent = invalid ? "That selection is unavailable. Showing " + finding.title + "." : "";
    el("audit-case").value = record.id;
    el("audit-case-title").textContent = record.title;
    el("audit-citation").textContent = record.citation;
    el("audit-summary").textContent = record.summary;
    el("audit-source").replaceChildren(link("Read the full judgment ↗", record.url));
    const list = el("audit-findings");
    list.replaceChildren();
    for (const f of record.findings) {
      const a = link("", routeLink(record, f));
      a.append(node("small", categories[f.category], "audit-category"), node("span", f.title));
      if (f === finding) a.setAttribute("aria-current", "true");
      list.append(a);
    }
    showFinding(record, finding);
    el("audit-workspace").hidden = false;
    document.title = finding.title + " · Judgment argument audit · NyayLean";
  }

  el("audit-case").addEventListener("change", event => {
    const record = data.cases.find(c => c.id === event.target.value);
    location.hash = routeLink(record, record.findings[0]);
  });
  window.addEventListener("hashchange", showRoute);

  fetch("./judgment-reviews.json").then(response => {
    if (!response.ok) throw new Error("Missing audit register");
    return response.json();
  }).then(register => {
    if (!register.cases.length || register.cases.some(c => !c.findings.length)) throw new Error("Missing findings");
    data = register;
    principles = new Map(data.principles.map(p => [p.id, p]));
    el("audit-case").replaceChildren(...data.cases.map(c => new Option(c.title, c.id)));
    el("audit-case").disabled = false;
    el("audit-edition").replaceChildren(link([data.book.title, data.book.edition, data.book.year].join(" · "), data.book.archiveUrl));
    el("audit-principles").replaceChildren(...data.principles.map(canon));
    showRoute();
  }).catch(() => {
    data = null;
    el("audit-workspace").hidden = true;
    el("audit-case").disabled = true;
    el("audit-notice").textContent = "The judgment audit could not be loaded. Refresh the page to try again.";
  });
})();
