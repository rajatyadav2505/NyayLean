"use strict";
(() => {
  const el = id => document.getElementById(id);
  const modelPath = "../NyayLean/Interpretation.lean";
  let reviews = [];
  let audit = null;
  let current = null;
  let maxwell = null;
  let maxwellError = false;

  function make(tag, text, className) {
    const node = document.createElement(tag);
    if (text !== undefined) node.textContent = text;
    if (className) node.className = className;
    return node;
  }
  function link(label, href) {
    const url = new URL(href, location.href);
    if (!["http:", "https:"].includes(url.protocol)) return make("span", label);
    const node = make("a", label);
    node.href = url.href;
    return node;
  }
  function prose(text, fallback) {
    if (typeof text === "string" && text) return make("p", text);
    if (!Array.isArray(text) || !text.length) return make("p", fallback);
    const list = make("ul");
    for (const value of text) list.append(make("li", value));
    return list;
  }
  function citation(source) {
    return [source.title, source.citation, source.pinpoint].filter(Boolean).join(" · ");
  }
  function caseName(record) {
    return record.authorities.find(a => a.url.split("#")[0] === record.source.split("#")[0])?.title || record.title;
  }
  function populateCases() {
    const control = el("review-case");
    const groups = [];
    for (const [label, choices] of [
      ["Competing interpretations", reviews.map(r => new Option(caseName(r), r.id))],
      ["Reasoning by proposition", (audit?.cases || []).map(r => new Option(r.title, "audit/" + r.id))]
    ]) {
      if (!choices.length) continue;
      const group = make("optgroup");
      group.label = label;
      group.append(...choices);
      groups.push(group);
    }
    control.replaceChildren(...groups);
    control.disabled = !groups.length;
  }
  function pages(first, last) {
    return first === last || !last ? "p. " + first : "pp. " + first + "–" + last;
  }
  function canonCard(canon) {
    const card = make("article", undefined, "canon-card");
    card.append(make("h4", canon.title), make("p", canon.rule));
    if (canon.qualification) card.append(make("p", canon.qualification));
    const refs = make("p", undefined, "canon-refs");
    refs.append(link("Printed " + pages(canon.printed_page, canon.printed_end) + " · scan ↗", canon.url));
    refs.append(link("PDF " + pages(canon.pdf_page, canon.pdf_end) + " ↗",
                     maxwell.edition.pdf_url.split("#")[0] + "#page=" + canon.pdf_page));
    card.append(refs);
    if (canon.indian_authorities?.length) {
      const uses = make("details");
      uses.append(make("summary", "Applications in Indian decisions"));
      for (const use of canon.indian_authorities) {
        const authority = maxwell.indian_cases.find(item => item.id === use.case_id);
        if (!authority) continue;
        uses.append(make("p", use.application), link(citation(authority) + " ↗", authority.url));
      }
      card.append(uses);
    }
    return card;
  }
  function showCanons() {
    if (!current) return;
    const section = el("review-canons");
    section.replaceChildren();
    el("canon-register").hidden = !maxwell;
    if (!maxwell) {
      section.append(make("p", maxwellError ? "The Maxwell source register could not be loaded." : "Loading the source register…"));
      return;
    }
    const book = maxwell.edition;
    const edition = el("maxwell-edition");
    edition.replaceChildren(link([book.title, book.edition, book.year].filter(Boolean).join(" · ") + " ↗", book.url));
    if (book.authority_status) edition.append(document.createTextNode(" · " + book.authority_status));
    for (const id of current.canons) {
      const canon = maxwell.canons.find(item => item.id === id);
      section.append(canon ? canonCard(canon) : make("p", "Source entry unavailable for " + id));
    }
    if (!current.canons.length) section.append(make("p", "This review cites no Maxwell passage."));
  }
  function selectCase(record) {
    current = record;
    el("review-case").value = record.id;
    el("review-title").textContent = caseName(record);
    el("review-citation").textContent = record.citation;
    const primary = link("Read the decision · " + record.sourcePinpoint + " ↗", record.source);
    el("review-primary").replaceChildren(primary);
    el("review-reading").replaceChildren(make("h4", record.title), prose(record.interpretation));
    el("review-merits").replaceChildren(prose(record.merits));
    el("review-limits").replaceChildren(prose(record.limitations));
    el("review-errors").replaceChildren(prose(record.errors, "This review identifies no specific error."));
    el("review-open").replaceChildren(prose(record.openIssues, "This review records no further open issue."));
    el("review-counter").replaceChildren(prose(record.countermodel));
    const authorities = record.authorities.map(authority => {
      const li = make("li");
      li.append(link(citation(authority) + " ↗", authority.url));
      return li;
    });
    el("review-sources").replaceChildren(...authorities);
    el("review-scenario").replaceChildren(...record.scenarios.map(s => new Option(s.title, s.id)));
    const theorem = link("Read the Lean model ↗", modelPath);
    el("review-theorem").replaceChildren(theorem, make("br"), make("code", record.lean));
    showCanons();
  }
  const categories = {merit: "Merit", error: "Identified error", issue: "Open issue"};
  const proofLabels = {counterexample: "Counterexample found", supportedInScope: "Supported in the supplied scenarios",
    insufficientPremises: "Missing or disputed premise", outsideProofBoundary: "Requires judicial assessment", notRun: "Model has not run"};
  function auditRoute(caseId, findingId) {
    if (!audit) return;
    const record = audit.cases.find(c => c.id === caseId) || audit.cases[0];
    const finding = record.findings.find(f => f.id === findingId) || record.findings[0];
    el("review-notice").textContent = caseId !== record.id || (findingId && findingId !== finding.id) ?
      "That selection is unavailable. Showing " + record.title + "." : "Reasoning by proposition";
    el("review-case").value = "audit/" + record.id;
    el("audit-citation").textContent = record.citation;
    el("audit-title").textContent = record.title;
    el("audit-summary").textContent = record.summary;
    el("audit-source").replaceChildren(link("Read the judgment ↗", record.url));
    const select = el("audit-finding");
    select.replaceChildren(...record.findings.map(f => new Option(categories[f.category] + " · " + f.title, f.id)));
    select.value = finding.id;
    select.onchange = () => { location.hash = "audit/" + encodeURIComponent(record.id) + "/" + encodeURIComponent(select.value); };
    const body = el("audit-analysis");
    const proof = finding.proof;
    body.replaceChildren(make("h3", finding.title), make("p", finding.proposition),
      make("h4", "Whose reasoning is under review?"), make("p", finding.attribution),
      make("p", finding.explanation), link(finding.pinpoint + " ↗", finding.sourceUrl),
      make("h4", "Scope and limits"), make("p", finding.limits),
      make("h4", "Lean assessment"), make("p", proofLabels[proof.status]), make("p", proof.reason || "Awaiting a checked export."));
    for (const [name, ids] of [["Counterexamples", proof.witnesses], ["Supporting scenarios", proof.supporting]]) {
      if (!ids.length) continue;
      body.append(make("h4", name));
      for (const id of ids) {
        const scenario = finding.scenarios.find(s => s.id === id);
        const details = make("details");
        details.append(make("summary", scenario.label));
        for (const [label, keys] of [["Established", scenario.established], ["Denied", scenario.denied], ["Disputed", scenario.disputed]]) {
          if (keys.length) details.append(make("strong", label), prose(keys.map(key => audit.factLabels[key])));
        }
        body.append(details);
      }
    }
    if (proof.missing.length) {
      body.append(make("h4", "Unresolved premises"));
      body.append(prose(proof.missing.map(m => finding.scenarios.find(s => s.id === m.scenario).label +
        " · " + audit.factLabels[m.premise] + " (" + m.state + ")")));
    }
    body.append(link("Read the Lean assessment model ↗", "../NyayLean/JudgmentAudit.lean"), make("h4", "Maxwell sources"));
    for (const id of finding.principleIds) {
      const p = audit.principles.find(principle => principle.id === id);
      const ref = make("details");
      ref.append(make("summary", p.title), make("p", p.test), make("p", p.boundary),
        link("Printed pp. " + p.printedPages.join(", ") + " · PDF pp. " + p.pdfPages.join(", ") + " ↗", p.sourceUrl));
      for (const example of p.examples) {
        const item = make("details");
        item.append(make("summary", example.label), prose(example.inputs), make("strong", example.result), make("p", example.explanation));
        ref.append(item);
      }
      body.append(ref);
    }
    document.title = record.title + " · Judgment review · NyayLean";
  }
  function showRoute() {
    let route = [];
    try { route = location.hash.slice(1).split("/").map(decodeURIComponent); } catch { route = ["?"]; }
    const [caseId, scenarioId] = route;
    const isAudit = caseId === "audit";
    el("audit-casefile").hidden = !isAudit || !audit;
    if (isAudit) {
      el("review-casefile").hidden = true;
      auditRoute(scenarioId, route[2]);
      return;
    }
    if (!reviews.length) return;
    const record = reviews.find(row => row.id === caseId) || reviews[0];
    const scenario = record.scenarios.find(row => row.id === scenarioId) || record.scenarios[0];
    const invalid = (caseId && caseId !== record.id) || (scenarioId && scenarioId !== scenario.id);
    el("review-notice").textContent = invalid ? "That selection is unavailable. Showing " + record.title + "." :
      reviews.length + " judgments in the review collection";
    if (current !== record) selectCase(record);
    el("review-case").value = record.id;
    el("review-scenario").value = scenario.id;
    el("review-outcome").replaceChildren(make("h4", "Assumptions"), prose(scenario.assumptions),
      make("h4", "Lean result"), make("p", scenario.result, "scenario-result"), make("p", scenario.reason));
    el("review-casefile").hidden = false;
    document.title = record.title + " · Judgment review · NyayLean";
  }
  function choose(caseId, scenarioId) {
    location.hash = [caseId, scenarioId].filter(Boolean).map(encodeURIComponent).join("/");
  }
  el("review-case").addEventListener("change", e => {
    const id = e.target.value;
    if (id.startsWith("audit/")) location.hash = "audit/" + encodeURIComponent(id.slice(6));
    else choose(id);
  });
  el("review-scenario").addEventListener("change", e => choose(current.id, e.target.value));
  window.addEventListener("hashchange", showRoute);

  async function json(path) {
    const response = await fetch(path);
    if (!response.ok) throw new Error("Source unavailable");
    return response.json();
  }
  json("./reviews.json").then(data => {
    if (!data.reviews?.length || data.reviews.some(rec => !rec.scenarios?.length)) throw new Error("Missing reviews");
    reviews = data.reviews;
    populateCases();
    showRoute();
  }).catch(() => { el("review-notice").textContent = "The Lean review collection could not be loaded. Refresh the page to try again."; });
  json("./judgment-reviews.json").then(data => {
    audit = data;
    populateCases();
    showRoute();
  }).catch(() => {
    if (location.hash.startsWith("#audit/")) el("review-notice").textContent = "The judgment findings could not be loaded.";
  });
  json("../data/interpretation/maxwell.json").then(data => {
    maxwell = data;
    const canons = el("all-canons");
    canons.append(...data.canons.map(canonCard));
    const contents = make("details");
    contents.append(make("summary", "Chapters in this edition"));
    const list = make("ol");
    for (const chapter of data.chapters) {
      const row = make("li");
      row.append(link(chapter.title + " · printed " + pages(chapter.printed_page) + " ↗", chapter.url));
      list.append(row);
    }
    contents.append(list);
    canons.append(contents);
    showCanons();
  }).catch(() => { maxwell = null; maxwellError = true; showCanons(); });
})();
