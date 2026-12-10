"use strict";

/* The browser selects from the same conjunctions exported by Lean in CI. */
(() => {
  const host = document.getElementById("combinations");
  const customChoices = new Map();
  let catalogue;
  let fetchFailed = false;

  function canonicalMembers(ids) {
    return [...ids].sort().join("|");
  }

  function explicitConjunction(ids, topic) {
    const key = canonicalMembers(ids);
    return Object.values(state.ruleset.rules).find(rule =>
      rule.topic === topic && rule.kind === "Combined submission" &&
      Array.isArray(rule.expr.all) && rule.expr.all.every(term => typeof term.use === "string") &&
      canonicalMembers(rule.expr.all.map(term => term.use)) === key);
  }

  function groundCitation(id) {
    const rule = state.ruleset.rules[id];
    const source = state.ruleset.sources[rule.source];
    return link(source.title + " · " + rule.pinpoint + " ↗", source.url);
  }

  function renderRoute(route, group, n) {
    const path = element("details", undefined, "path joint-route");
    const title = element("summary", "Joint path " + (n + 1) + " ");
    title.append(badge(pathStatus(route.flat(), factValue)));
    path.append(title);
    route.forEach((component, i) => {
      const id = group.grounds[i];
      path.append(element("h4", state.ruleset.rules[id].title));
      const steps = element("ol");
      for (const step of component) {
        const token = step.slice(2);
        const item = element("li");
        if (step.startsWith("f:")) {
          const value = factValue(token);
          const status = { yes: "supported", no: "contradicted", unknown: "unknown" }[value];
          item.append(document.createTextNode(state.ruleset.topics[state.topic].facts[token] + " "), badge(status));
        } else {
          item.append(document.createTextNode(state.ruleset.rules[token].title + " "), groundCitation(token));
        }
        steps.append(item);
      }
      path.append(steps);
    });
    return path;
  }

  function renderSelection(target, ids, available) {
    target.replaceChildren();
    if (ids.length < 2) {
      target.append(element("p", "Select at least two supported grounds to see their joint paths.", "aside-intro"));
      return;
    }
    const key = canonicalMembers(ids);
    const group = available.find(row => canonicalMembers(row.grounds) === key);
    if (!group) {
      target.append(element("p", "This selection is absent from the exported catalogue.", "empty"));
      return;
    }
    const supportedRoutes = group.routes.filter(route => pathStatus(route.flat(), factValue) === "supported").length;
    target.append(element("h3", "Selected conjunction"));
    target.append(element("p", group.grounds.length + " grounds · " + supportedRoutes + " of " +
      group.routes.length + " joint paths supported by these facts.", "aside-intro"));
    const authored = explicitConjunction(group.grounds, state.topic);
    const context = authored
      ? "The register also contains an authored submission with these grounds: " + authored.title + "."
      : "This conjunction is generated from the selected grounds. Its originality in legal practice requires separate research.";
    target.append(element("p", context, "rule-info"));
    for (const id of group.grounds) {
      const prerequisites = group.grounds.filter(other => other !== id &&
        state.paths[id].every(path => path.includes("r:" + other)));
      if (prerequisites.length) {
        target.append(element("p", "Shared reasoning. Every route to “" + state.ruleset.rules[id].title +
          "” already uses " + prerequisites.map(other => "“" + state.ruleset.rules[other].title + "”").join(" and ") + ".", "aside-intro"));
      }
    }
    const grounds = element("dl", undefined, "rule-info");
    for (const id of group.grounds) {
      const rule = state.ruleset.rules[id];
      grounds.append(element("dt", rule.title));
      const details = element("dd");
      details.append(groundCitation(id), element("p", "Evidence. " + rule.evidence),
        element("p", "Counterargument. " + rule.counter));
      grounds.append(details);
    }
    target.append(grounds);
    group.routes.forEach((route, i) => target.append(renderRoute(route, group, i)));
  }

  function render() {
    if (!state.ruleset || !state.topic) return;
    const wasOpen = host.querySelector("#combine-grounds")?.open ?? false;
    const panel = element("details", undefined, "rule combined-panel");
    panel.id = "combine-grounds";
    panel.open = wasOpen;
    const title = element("summary", "Combine grounds");
    panel.append(title);
    if (!catalogue) {
      panel.append(element("p", fetchFailed ? "The conjunction catalogue could not be loaded." : "Loading joint paths…", "aside-intro"));
      host.replaceChildren(panel);
      return;
    }
    const direct = Object.entries(state.ruleset.rules).filter(([id, rule]) =>
      rule.topic === state.topic && rule.kind === "Direct application" &&
      state.paths[id].some(path => pathStatus(path, factValue) === "supported"));
    const supported = new Set(direct.map(([id]) => id));
    const available = (catalogue[state.topic] || []).filter(group => group.grounds.every(id => supported.has(id)));
    title.append(element("span", String(available.length), "badge"));
    if (!available.length) {
      panel.append(element("p", "A conjunction needs two supported direct grounds in the same topic. The selected facts currently support " +
        direct.length + ".", "aside-intro"));
      host.replaceChildren(panel);
      return;
    }
    panel.append(element("p", "Select grounds that address the same factual scenario. Each joint path contains a proof path for every ground. Whether the reliefs may be joined depends on the applicable procedure.", "aside-intro"));
    const picks = new Set((customChoices.get(state.topic) || [...supported]).filter(id => supported.has(id)));
    const choices = element("fieldset", undefined, "joint-choices");
    choices.append(element("legend", "Supported direct grounds"));
    const result = element("div");
    result.id = "joint-result";
    for (const [id, rule] of direct) {
      const label = element("label");
      const input = element("input");
      input.type = "checkbox";
      input.value = id;
      input.checked = picks.has(id);
      input.addEventListener("change", () => {
        if (input.checked) picks.add(id);
        else picks.delete(id);
        customChoices.set(state.topic, [...picks]);
        renderSelection(result, [...picks], available);
      });
      label.append(input, document.createTextNode(" " + rule.title));
      choices.append(label);
    }
    panel.append(choices, result);
    renderSelection(result, [...picks], available);
    host.replaceChildren(panel);
  }

  window.addEventListener("arguments-rendered", render);
  jsonFile("./combinations.json").then(rows => {
    catalogue = rows;
    render();
  }).catch(() => {
    fetchFailed = true;
    render();
  });
})();
