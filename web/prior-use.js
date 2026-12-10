(() => {
  const field = document.getElementById("prior-rule");
  const terms = document.getElementById("prior-terms");
  const result = document.getElementById("prior-results");
  const words = value => (value.toLowerCase().match(/[a-z0-9]+/g) || []);
  const element = (name, value) => {
    const e = document.createElement(name);
    e.textContent = value;
    return e;
  };
  const link = (text, url) => {
    const a = element("a", text + " ↗");
    a.href = url;
    return a;
  };
  async function getJson(path) {
    const response = await fetch(path);
    if (!response.ok) throw Error("Source unavailable.");
    return response.json();
  }

  function card(record, source) {
    const article = document.createElement("article");
    article.className = "conflict-entry";
    const labels = {
      supports: "Submission supporting the mapped argument",
      opposes: "Submission opposing the mapped argument",
      "issue only": "Submission on an additional issue",
      "court only": "Court’s direction"
    };
    article.append(element("small", labels[record.position]), element("h3", source.case),
      element("p", source.citation + " · " + source.date),
      element("strong", record.side + " · " + record.pinpoint),
      element("p", record.text), element("strong", "Court’s treatment · " + record.treatmentPinpoint),
      element("p", record.treatment), link("Read the decision", source.url));
    return article;
  }

  async function start() {
    const [data, argumentsData] = await Promise.all([
      getJson("../data/prior_use/passages.json"), getJson("../data/arguments/rules.json")
    ]);
    const params = new URLSearchParams(location.search);
    const requested = params.get("rule");
    field.add(new Option("All arguments and issues", ""));
    for (const [id, rule] of Object.entries(argumentsData.rules)) field.add(new Option(rule.title, id));
    if (requested && !Object.hasOwn(argumentsData.rules, requested)) {
      result.textContent = "This argument ID is outside the current rule register.";
      return;
    }
    field.value = requested || (params.has("terms") ? "" : "adjust");
    terms.value = params.get("terms") || "";
    field.disabled = terms.disabled = false;
    document.getElementById("prior-scope").textContent =
      "Search covers " + data.records.length + " selected passage records from " + Object.keys(data.cases).length +
      " Supreme Court decisions and orders, reviewed through " + data.asOf +
      ". The summaries paraphrase attributed arguments. A missing match leaves earlier use elsewhere unknown.";
    const bibliography = document.getElementById("prior-sources");
    for (const source of Object.values(data.cases)) {
      const item = document.createElement("li");
      item.append(link(source.case, source.url), document.createTextNode(" · " + source.reviewed));
      bibliography.append(item);
    }
    function show() {
      const required = words(terms.value);
      const hits = data.records.filter(row => {
        const source = data.cases[row.caseId];
        if (field.value && !row.rules.includes(field.value)) return false;
        const tokens = new Set(words([source.case, source.citation, row.side, row.text, row.terms].join(" ")));
        return required.every(term => tokens.has(term));
      });
      const attributed = hits.filter(row => row.kind === "submission");
      const directions = hits.filter(row => row.kind === "holding");
      const children = [element("h2", attributed.length ? "Attributed submissions (" + attributed.length + ")" :
        "No attributed match in this sample")];
      if (field.value && attributed.length && !attributed.some(row => row.position === "supports")) {
        children.push(element("p", "Only opposing submissions matched the selected argument."));
      }
      for (const row of attributed) children.push(card(row, data.cases[row.caseId]));
      if (directions.length) {
        children.push(element("h2", "Related judicial directions"));
        for (const row of directions) children.push(card(row, data.cases[row.caseId]));
      }
      result.replaceChildren(...children);
    }
    field.addEventListener("change", show);
    terms.addEventListener("input", show);
    show();
  }
  start().catch(() => { result.textContent = "The prior-use register could not be loaded."; });
})();
