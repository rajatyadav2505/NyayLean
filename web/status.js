"use strict";

const statusPageSize = 12;
const categoryLabels = {
  all: "All findings", outdated: "Outdated law", grey: "Grey areas", conflict: "Conflicts",
  review: "Evidence checks"
};
const descriptions = {
  all: "Each finding identifies the provision or proposition affected and links to its sources.",
  outdated: "Check the extent of a repeal, expiry, omission or change in judicial treatment. Earlier events may still be governed by a saving provision.",
  grey: "These entries identify a specific interpretive or source question and the evidence needed to resolve it.",
  conflict: "Compare the authorities on the point they address, including their scope, dates and any later judicial treatment.",
  review: "Identify a missing case fact or the evidence a proposed reform claim would require."
};
const getStatus = id => document.getElementById(id);
const categoryLinks = [...document.querySelectorAll("#status-categories a")];
const searchInput = getStatus("status-search");
const kindSelect = getStatus("status-kind");
let entries;
const indexedText = new Map();
const counts = new Map();

function make(tag, text, cls) {
  const node = document.createElement(tag);
  if (text !== undefined) node.textContent = text;
  if (cls) node.className = cls;
  return node;
}
function fold(text) {
  return text.normalize("NFKD").replace(/\p{M}/gu, "").toLowerCase().replace(/[^\p{L}\p{N}]+/gu, " ").trim();
}
function localLink(label, href, cls) {
  const link = make("a", label, cls);
  link.href = href;
  return link;
}
function sourceLink(source) {
  const url = new URL(source.url, location.href);
  return ["http:", "https:"].includes(url.protocol)
    ? localLink(source.title + " ↗", url.href) : make("span", source.title);
}
function entryHash(id) {
  return "#entry/" + encodeURIComponent(id);
}
function modelDate(value) {
  return String(value).replace(/^(\d{4})(\d{2})(\d{2})$/, "$1-$2-$3");
}
function readRoute() {
  const [path, query] = location.hash.slice(1).split("?");
  const params = new URLSearchParams(query);
  if (path.startsWith("entry/")) {
    let id;
    try { id = decodeURIComponent(path.slice(6)); } catch { id = ""; }
    return { id, category: "all", q: "", kind: "", page: 1 };
  }
  return {
    category: Object.hasOwn(categoryLabels, path) ? path : "all",
    q: params.get("q") || "", kind: params.get("kind") || "",
    page: Math.max(1, Number.parseInt(params.get("page"), 10) || 1)
  };
}
function filterHash({ category, q, kind, page }) {
  const params = new URLSearchParams();
  if (q) params.set("q", q);
  if (kind) params.set("kind", kind);
  if (page > 1) params.set("page", page);
  return "#" + category + (params.size ? "?" + params : "");
}
function finding(entry, expand) {
  const item = make("details", undefined, "status-finding");
  item.dataset.category = entry.category;
  item.open = expand;
  const summary = make("summary");
  summary.append(
    make("span", categoryLabels[entry.category] + " · " + entry.kind, "status-kind"),
    make("strong", entry.title),
    make("span", entry.provision, "status-provision")
  );
  const body = make("div", undefined, "status-body");
  body.append(make("p", entry.summary), make("h3", "Scope and limits"), make("p", entry.limits));
  const sources = make("ul");
  for (const source of entry.sources) {
    const li = make("li");
    li.append(sourceLink(source));
    sources.append(li);
  }
  if (entry.timeline?.length) {
    const history = make("dl", undefined, "status-timeline");
    for (const [when, event] of entry.timeline) {
      history.append(make("dt", when), make("dd", event));
    }
    body.append(make("h3", "Legal history"), history);
  }
  if (entry.evidenceChecks?.length) {
    body.append(make("h3", "Lean evidence checks"));
    const checks = make("dl", undefined, "status-timeline");
    for (const check of entry.evidenceChecks) {
      const detail = make("dd");
      detail.append(make("strong", check.result), make("p",
        check.input + " · Source observation " + modelDate(check.sourceDate)
        + (check.effectDate ? " · Effective date " + modelDate(check.effectDate) : "")));
      checks.append(make("dt", check.point + " · " + modelDate(check.asOf)), detail);
    }
    body.append(checks, localLink("Read the Lean classifier", "../NyayLean/Issues.lean"));
  }
  body.append(make("h3", "Sources"), sources);
  const links = make("div", undefined, "status-links");
  links.append(localLink("Link to finding", entryHash(entry.id)));
  if (entry.related) {
    const url = new URL(entry.related, location.href);
    if (url.origin === location.origin && ["http:", "https:"].includes(url.protocol)) {
      links.append(localLink("Explore related material →", url.href));
    }
  }
  body.append(links);
  item.append(summary, body);
  return item;
}
function render() {
  if (!entries) return;
  const route = readRoute();
  const single = Object.hasOwn(route, "id");
  const selected = single ? entries.find(entry => entry.id === route.id) : undefined;
  const category = selected?.category || route.category;
  for (const link of categoryLinks) {
    const key = link.dataset.category;
    const current = key === category && !single;
    if (current) link.setAttribute("aria-current", "true");
    else link.removeAttribute("aria-current");
    link.href = filterHash({ category: key, q: route.q, kind: "", page: 1 });
  }
  const categoryRows = category === "all" ? entries : entries.filter(entry => entry.category === category);
  const kinds = [...new Set(categoryRows.map(entry => entry.kind))].sort((a, b) => a.localeCompare(b));
  kindSelect.replaceChildren(new Option("All types", ""), ...kinds.map(kind => new Option(kind, kind)));
  kindSelect.value = kinds.includes(route.kind) ? route.kind : "";
  searchInput.value = route.q;
  document.querySelector(".status-controls").hidden = single;
  const description = getStatus("status-description");
  description.replaceChildren();
  if (single) description.append(localLink("← All findings", "#all"));
  else description.textContent = descriptions[category];
  const words = fold(route.q).split(" ").filter(Boolean);
  const filtered = single ? (selected ? [selected] : []) : categoryRows.filter(entry =>
    (!kindSelect.value || entry.kind === kindSelect.value) && words.every(word => indexedText.get(entry.id).includes(word)));
  const pages = Math.max(1, Math.ceil(filtered.length / statusPageSize));
  const page = Math.min(route.page, pages);
  const start = (page - 1) * statusPageSize;
  const end = Math.min(start + statusPageSize, filtered.length);
  const number = n => n.toLocaleString("en-IN");
  const count = getStatus("status-count");
  count.textContent = single && selected ? "1 finding" : filtered.length
    ? number(start + 1) + "–" + number(end) + " of " + number(filtered.length) + " findings"
    : "0 findings";
  const list = getStatus("status-list");
  if (filtered.length) {
    list.replaceChildren(...filtered.slice(start, end).map((entry, index) => finding(entry, single || index === 0)));
  } else {
    const empty = make("p", single ? "This finding could not be located. " : "No indexed finding matches these filters. ", "empty");
    empty.append(localLink("Browse all findings", "#all"));
    list.replaceChildren(empty);
  }
  const nav = getStatus("status-pages");
  nav.replaceChildren();
  if (pages > 1) {
    if (page > 1) nav.append(localLink("← Previous", filterHash({...route, page: page - 1}), "page-btn"));
    nav.append(make("span", "Page " + number(page) + " of " + number(pages)));
    if (page < pages) nav.append(localLink("Next →", filterHash({...route, page: page + 1}), "page-btn"));
  }
}

function updateFilters() {
  const hash = filterHash({...readRoute(), q: searchInput.value, kind: kindSelect.value, page: 1});
  history.replaceState(null, "", hash);
  render();
}
searchInput.addEventListener("input", updateFilters);
kindSelect.addEventListener("change", updateFilters);
window.addEventListener("hashchange", event => {
  const paging = new URL(event.oldURL).hash.includes("page=") || new URL(event.newURL).hash.includes("page=");
  render();
  if (location.hash.startsWith("#entry/")) {
    getStatus("status-list").querySelector("summary")?.focus();
  } else if (paging) {
    getStatus("status-count").focus();
  }
});

async function loadStatus() {
  const response = await fetch("./status.json");
  if (!response.ok) throw Error("Unavailable");
  const data = await response.json();
  // Surface a finding from each category before the long repeal directory.
  const firstByCategory = new Map();
  for (const entry of data.entries) {
    if (!firstByCategory.has(entry.category)) firstByCategory.set(entry.category, entry);
  }
  const firstEntries = new Set(firstByCategory.values());
  entries = [...firstEntries, ...data.entries.filter(entry => !firstEntries.has(entry))];
  for (const entry of entries) {
    counts.set(entry.category, (counts.get(entry.category) || 0) + 1);
    indexedText.set(entry.id, fold([entry.title, entry.provision, entry.kind, entry.summary, entry.limits,
      ...(entry.timeline || []).flat(), ...entry.sources.map(source => source.title)].join(" ")));
  }
  for (const link of categoryLinks) {
    const size = link.dataset.category === "all" ? entries.length : counts.get(link.dataset.category) || 0;
    link.append(make("span", size.toLocaleString("en-IN"), "status-total"));
  }
  if (data.coverage.asOf) {
    getStatus("status-coverage").append(" Register snapshot " + data.coverage.asOf + ".");
  }
  render();
}
loadStatus().catch(() => {
  document.querySelector(".status-controls").hidden = true;
  getStatus("status-count").textContent = "The status register could not be loaded. Refresh the page to try again.";
});
