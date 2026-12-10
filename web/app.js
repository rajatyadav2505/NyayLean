"use strict";
const $ = (id) => document.getElementById(id);
const state = { records: [], filtered: [], page: 0, selected: null, filter: "", topic: null, facts: new Map(), ruleset: null, paths: null };
const pageSize = 10;
const filterNames = { "": "All sources", Act: "Acts", Judgment: "Judgments", Order: "Orders", Repeal: "Repeals", Archive: "Archive" };
const views = ["explorer", "arguments", "international"];
const reviewedJudgments = [];

function courtDocument(href) {
  if (!href) return "";
  const url = new URL(href, location.href);
  return url.hostname.replace(/^www\./, "") + url.pathname + url.search;
}
function reviewedCase(type, title, url) {
  if (type !== "Judgment" && type !== "Order") return undefined;
  const doc = courtDocument(url);
  return reviewedJudgments.find(review => (doc && courtDocument(review.source) === doc) || review.title === title);
}

function element(tag, text, className) {
  const node = document.createElement(tag);
  if (text !== undefined) node.textContent = text;
  if (className) node.className = className;
  return node;
}
function link(label, href, className) {
  const node = element("a", label, className);
  try {
    const url = new URL(href, location.href);
    if (["http:", "https:"].includes(url.protocol)) node.href = url.href;
  } catch { /* Unusable source locators remain plain text. */ }
  return node;
}
function button(label, fn, className) {
  const node = element("button", label, className);
  node.type = "button";
  node.addEventListener("click", fn);
  return node;
}
function navigate() {
  const request = location.hash.slice(1).split("/");
  const active = views.includes(request[0]) ? request[0] : "explorer";
  for (const name of views) {
    $(name).hidden = name !== active;
    const nav = $("nav-" + name);
    if (name === active) nav.setAttribute("aria-current", "page");
    else nav.removeAttribute("aria-current");
  }
  if (active === "arguments" && state.ruleset && Object.hasOwn(state.ruleset.topics, request[1])) chooseTopic(request[1]);
  document.querySelectorAll(".mobile-nav [data-view]").forEach(node => {
    if (node.dataset.view === active) node.setAttribute("aria-current", "page");
    else node.removeAttribute("aria-current");
  });
  document.title = "NyayLean · " + $("nav-" + active).textContent;
}
async function jsonFile(url) {
  const response = await fetch(url);
  if (!response.ok) throw Error("The server returned " + response.status);
  return response.json();
}
function resetSearch() {
  state.page = 0;
  const words = $("search").value.toLocaleLowerCase().trim().split(/\s+/).filter(Boolean);
  state.filtered = state.records.filter(item => (!state.filter || state.filter === item.row[0]) &&
    words.every(word => item.search.includes(word)));
  state.selected = state.filtered[0]?.index ?? null;
  renderList();
  renderRecord();
}
function renderFilters() {
  const nodes = Object.entries(filterNames).map(([type, title]) => {
    const node = button(title, () => {
      state.filter = type;
      renderFilters();
      resetSearch();
      $("filters").querySelector("[aria-pressed=true]").focus();
    });
    node.setAttribute("aria-pressed", String(state.filter === type));
    return node;
  });
  $("filters").replaceChildren(...nodes);
}
function recordFindings(row) {
  return row[0] !== "Archive" && Array.isArray(row[6]) ? row[6] : [];
}
function renderList() {
  const from = state.page * pageSize;
  const visible = state.filtered.slice(from, from + pageSize);
  const count = state.filtered.length;
  $("record-count").textContent = count ? (from + 1) + "–" + (from + visible.length) + " of " + count.toLocaleString("en-IN") + " records" : "0 records";
  const rows = visible.map(({row, index}, n) => {
    const item = element("li", undefined, "record-item");
    const node = button("", () => {
      state.selected = index;
      renderList();
      renderRecord();
      $("record-detail").focus({preventScroll: true});
      if (matchMedia("(max-width: 640px)").matches) $("record-detail").scrollIntoView({block: "start"});
    }, "record-button");
    node.setAttribute("aria-pressed", String(index === state.selected));
    const body = element("span");
    body.append(element("span", row[1], "record-name"), element("span", row[0] + (row[2] ? " · " + row[2] : ""), "record-sub"));
    const findings = recordFindings(row);
    if (findings.length) {
      const kinds = [...new Set(findings.map(([, kind]) => kind))];
      const label = findings.length === 1 ? "1 finding" : findings.length + " findings";
      body.append(element("span", label + " · " + kinds.join(" · "), "record-sub record-findings"));
    }
    node.append(element("span", (from + n + 1) + ".", "record-number"), body, element("span", "→", "arrow"));
    item.append(node);
    return item;
  });
  $("record-list").replaceChildren(...rows);
  const pager = $("pagination");
  pager.replaceChildren();
  if (count > pageSize) {
    const changePage = (offset) => {
      state.page += offset;
      state.selected = state.filtered[state.page * pageSize].index;
      renderList();
      renderRecord();
      document.querySelector("#record-list button")?.focus();
    };
    const previous = button("← Previous", () => changePage(-1), "page-btn");
    const next = button("Next →", () => changePage(1), "page-btn");
    previous.disabled = state.page === 0;
    next.disabled = from + pageSize >= count;
    pager.append(previous, next);
  }
}
function resourceLinks(sourceURL) {
  const wrap = element("div", undefined, "resources");
  const args = element("div");
  const ruleset = state.ruleset;
  const documentURL = (sourceURL || "").split("#")[0];
  const rule = ruleset && Object.values(ruleset.rules).find(item =>
    ruleset.sources[item.source].url.split("#")[0] === documentURL);
  const topicLink = rule
    ? link(ruleset.topics[rule.topic].title + " →", "#arguments/" + rule.topic)
    : link("Open argument paths →", "#arguments");
  args.append(element("h3", "Argument builder"), element("p", "Explore the premises behind a submission."), topicLink);
  const other = element("div");
  other.append(element("h3", "International comparison"), element("p", "How other jurisdictions encode legal rules."), link("Compare approaches →", "#international"));
  wrap.append(args, other);
  return wrap;
}
const leanCache = new Map();
async function codeSnippet(url) {
  const path = new URL(url, location.href);
  if (path.origin !== location.origin || !path.pathname.endsWith(".lean")) return null;
  const first = Number(path.hash.match(/^#L(\d+)/)?.[1] || 1) - 1;
  path.hash = "";
  if (!leanCache.has(path.href)) {
    const result = fetch(path).then(async r => {
      if (!r.ok) throw Error("Source unavailable");
      return (await r.text()).split("\n");
    }).catch(e => { leanCache.delete(path.href); throw e; });
    leanCache.set(path.href, result);
  }
  const lines = await leanCache.get(path.href);
  if (first < 0 || first >= lines.length) return null;
  return lines.slice(first, first + 7).join("\n").trimEnd();
}
function renderRecord() {
  const detail = $("record-detail");
  detail.replaceChildren();
  const item = state.records[state.selected];
  if (!item) {
    detail.append(element("p", "No matching records. Try another term or source type.", "empty"));
    return;
  }
  const [type, title, metadata, url, scope, model, extra] = item.row;
  const head = element("div", undefined, "record-head");
  const review = reviewedCase(type, title, url);
  const heading = element("h2", title);
  if (review) {
    const reviewLink = link(title, "./review.html#" + review.route);
    reviewLink.setAttribute("aria-label", "Judgment review for " + title);
    heading.replaceChildren(reviewLink);
  }
  head.append(heading);
  if (url) head.append(link(type === "Archive" ? "Archive index ↗" : "Read source ↗", url, "link-button"));
  detail.append(head, element("p", type + (metadata ? " · " + metadata : ""), "record-lede"));
  if (scope) detail.append(element("p", scope, "scope"));
  const findings = recordFindings(item.row);
  if (findings.length) {
    const section = element("section", undefined, "record-status");
    section.append(element("h3", "Legal status findings"));
    const list = element("ul");
    findings.forEach(([id, kind, provision], index) => {
      const label = provision ? kind + " · " + provision :
        (findings.length > 1 ? kind + " · finding " + (index + 1) : kind);
      const entry = element("li");
      entry.append(link(label, "./status.html#entry/" + encodeURIComponent(id)));
      list.append(entry);
    });
    section.append(list);
    detail.append(section);
  }
  if (model) {
    const host = element("div");
    const sourceLink = link("Read Lean source ↗", model, "code-source");
    host.append(sourceLink);
    detail.append(host);
    codeSnippet(model).then(code => {
      if (!host.isConnected || !code) return;
      const card = element("div", undefined, "code-card");
      const top = element("div", undefined, "code-top");
      top.append(element("span", "Code (Lean)", "tag"));
      if (navigator.clipboard) {
        const copy = button("Copy", async () => {
          try { await navigator.clipboard.writeText(code); copy.textContent = "Copied"; }
          catch { copy.textContent = "Select the code to copy"; }
        });
        top.append(copy);
      }
      const pre = element("pre");
      pre.append(element("code", code));
      card.append(top, pre);
      host.prepend(card);
    }).catch(() => {});
  }
  if (type === "Archive") {
    if (typeof extra === "string" && extra) detail.append(link("Open individual PDF ↗", extra, "link-button"));
    const credit = element("p", "Indian Supreme Court Judgments · Dattam Labs · ", "record-lede");
    credit.append(link("CC BY 4.0 ↗", "https://creativecommons.org/licenses/by/4.0/"));
    detail.append(credit);
  }
  detail.append(resourceLinks(url));
}
function factValue(id) {
  return state.facts.get(state.topic + "/" + id) || "unknown";
}
function badge(value) {
  return element("span", value[0].toUpperCase() + value.slice(1), "badge " + value);
}
function chooseTopic(id) {
  const changed = state.topic !== id;
  state.topic = id;
  $("topic-select").value = id;
  renderFacts();
  renderArguments(changed);
}
function renderFacts() {
  const topic = state.ruleset.topics[state.topic];
  const nodes = Object.entries(topic.facts).map(([id, title]) => {
    const set = element("fieldset");
    set.id = "premise-" + id;
    const choices = element("div", undefined, "choices");
    set.append(element("legend", title), choices);
    for (const value of ["yes", "no", "unknown"]) {
      const label = element("label");
      const input = element("input");
      input.type = "radio"; input.name = "fact-" + id; input.value = value;
      input.checked = factValue(id) === value;
      input.addEventListener("change", () => {
        state.facts.set(state.topic + "/" + id, value);
        renderArguments();
      });
      label.append(input, element("span", value[0].toUpperCase() + value.slice(1)));
      choices.append(label);
    }
    return set;
  });
  $("fact-list").replaceChildren(...nodes);
}
function renderMissingFacts(paths, topic) {
  const sets = missingFactSets(paths, factValue);
  const section = element("section", undefined, "missing-facts");
  section.append(element("h4", "Facts still needed"));
  if (!sets.length) {
    section.append(element("p", "Every modeled path conflicts with at least one fact marked No."));
  } else if (!sets[0].length) {
    section.append(element("p", "The selected facts already support a modeled path."));
  } else {
    section.append(element("p", sets.length === 1
      ? "This path needs evidence supporting each fact below."
      : "Establishing every fact in any one of these groups would support a modeled path."));
    sets.forEach((facts, index) => {
      if (sets.length > 1) section.append(element("strong", "Option " + (index + 1)));
      const list = element("ul");
      for (const id of facts) {
        const item = element("li");
        const control = button(topic.facts[id], () => {
          document.getElementById("premise-" + id).querySelector("input:checked").focus();
        }, "fact-jump");
        item.append(control);
        list.append(item);
      }
      section.append(list);
    });
  }
  return section;
}
function renderArguments(changedTopic = false) {
  if (!state.paths) return;
  const oldOpen = changedTopic ? new Set() : new Set(Array.from($("argument-list").querySelectorAll("details[open]"), node => node.id));
  const topic = state.ruleset.topics[state.topic];
  const applicable = Object.entries(state.ruleset.rules).filter(([,rule]) => rule.topic === state.topic);
  let supported = 0;
  const nodes = applicable.map(([id, rule], index) => {
    const paths = state.paths[id] || [];
    const ratings = paths.map(path => pathStatus(path, factValue));
    const result = submissionStatus(ratings);
    if (result === "supported") supported++;
    const card = element("details", undefined, "rule"); card.id = "rule-" + id;
    card.open = oldOpen.has(card.id) || (!oldOpen.size && index === 0);
    const heading = element("summary", rule.title + " ");
    heading.append(badge(result));
    card.append(heading);
    const info = element("dl", undefined, "rule-info");
    const field = (name, content) => {
      const dd = element("dd");
      dd.append(typeof content === "string" ? document.createTextNode(content) : content);
      info.append(element("dt", name), dd);
    };
    const source = state.ruleset.sources[rule.source];
    field("Authority", link(source.title + " · " + rule.pinpoint + " ↗", source.url));
    field("Application", rule.kind);
    field("Evidence to identify", rule.evidence);
    field("Possible counterargument", rule.counter);
    field("Prior use", link("Research this ground", "./prior-use.html?rule=" + encodeURIComponent(id)));
    card.append(info, renderMissingFacts(paths, topic));
    paths.forEach((path, n) => {
      const route = element("div", undefined, "path");
      const title = element("h4", "Path " + (n + 1) + " ");
      title.append(badge(ratings[n]));
      const steps = element("ol");
      for (const step of path) {
        const token = step.slice(2);
        const li = element("li");
        if (step.startsWith("f:")) {
          li.append(document.createTextNode(topic.facts[token] + " "), badge({yes:"supported", no:"contradicted", unknown:"unknown"}[factValue(token)]));
        } else {
          const dependency = state.ruleset.rules[token];
          const authority = state.ruleset.sources[dependency.source];
          li.append(document.createTextNode(dependency.title + " "), link(dependency.pinpoint + " ↗", authority.url));
        }
        steps.append(li);
      }
      route.append(title, steps);
      card.append(route);
    });
    return card;
  });
  $("argument-list").replaceChildren(...nodes);
  $("argument-summary").textContent = supported + " of " + applicable.length + " submissions have a supported path under the selected facts.";
  window.dispatchEvent(new Event("arguments-rendered"));
}

$("search").addEventListener("input", resetSearch);
$("topic-select").addEventListener("change", event => {
  const id = event.target.value;
  chooseTopic(id);
  history.replaceState(null, "", "#arguments/" + id);
});
$("clear-facts").addEventListener("click", () => {
  if (!state.topic) return;
  for (const id of Object.keys(state.ruleset.topics[state.topic].facts)) state.facts.delete(state.topic + "/" + id);
  chooseTopic(state.topic);
});
document.querySelector(".mobile-nav").addEventListener("click", event => {
  if (event.target.closest("a")) document.querySelector(".mobile-nav").open = false;
});
document.querySelector(".skip").addEventListener("click", event => {
  event.preventDefault();
  $("main").focus();
});
window.addEventListener("hashchange", navigate);
document.addEventListener("keydown", event => {
  if ((event.metaKey || event.ctrlKey) && event.key.toLowerCase() === "k") {
    event.preventDefault();
    location.hash = "explorer";
    navigate();
    $("search").focus();
  }
});
if (!navigator.platform.toLowerCase().includes("mac")) $("shortcut").textContent = "Ctrl K";
renderFilters();
navigate();
for (const [file, group] of [["./reviews.json", "reviews"], ["./judgment-reviews.json", "cases"]]) {
  jsonFile(file).then(data => {
    for (const item of data[group]) {
      const route = (group === "cases" ? "audit/" : "") + encodeURIComponent(item.id);
      const source = item.source || item.url;
      const title = item.authorities?.find(a => courtDocument(a.url) === courtDocument(source))?.title || item.title;
      reviewedJudgments.push({title, source, route});
    }
    if (state.selected !== null) renderRecord();
  }).catch(() => {});
}
jsonFile("./records.json").then(catalogue => {
  const records = catalogue.records;
  for (const [year, archive, indexUrl, members] of catalogue.archives) {
    for (const filename of members) {
      const pdf = new URL("/data/pdf/year=" + year + "/english/" + encodeURIComponent(filename), indexUrl);
      records.push(["Archive", filename, year + " · " + archive, indexUrl,
        "English PDF listed in the annual archive. The individual document supplies the case caption and court’s reasons.", "", pdf.href]);
    }
  }
  state.records = records.map((row, index) => {
    const terms = [row[0], row[1], row[2], row[4]];
    for (const [, kind, provision] of recordFindings(row)) terms.push(kind, provision);
    return {row, index, search: terms.join(" ").toLocaleLowerCase()};
  });
  resetSearch();
}).catch(() => {
  $("record-detail").replaceChildren(element("p", "The source catalogue could not be loaded. Refresh the page to try again.", "empty"));
});
Promise.all([jsonFile("../data/arguments/rules.json"), jsonFile("./paths.json")]).then(([ruleset, paths]) => {
  state.ruleset = ruleset; state.paths = paths;
  for (const [id, topic] of Object.entries(ruleset.topics)) {
    const node = element("option", topic.title); node.value = id; $("topic-select").append(node);
  }
  chooseTopic(Object.keys(ruleset.topics)[0]);
  if (state.selected !== null) renderRecord();
  navigate();
}).catch(() => {
  $("argument-summary").textContent = "The legal rules or their exported paths could not be loaded. Refresh the page to try again.";
});
