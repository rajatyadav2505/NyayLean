"use strict";

const snapshotRoot = "https://raw.githubusercontent.com/rajatyadav2505/NyayLean/source-snapshots/india-code/";
const bundledRoot = "../data/india_code/";
const pageSize = 25;
const number = value => value.toLocaleString("en-IN");
const key = value => value.trim().toLowerCase();
const display = value => key(value) === "central" ? "Central" : value;
const words = value => value.toLowerCase().normalize("NFKC").replace(/[^\p{L}\p{N}\p{M}]+/gu, " ").trim();
const lines = text => text.split(/\r?\n/).filter(line => line.trim()).map(line => JSON.parse(line));

async function load(url) {
  const controller = new AbortController();
  const timeout = setTimeout(() => controller.abort(), 22000);
  try {
    const response = await fetch(url, {signal: controller.signal});
    if (!response.ok) throw new Error("HTTP " + response.status);
    return url.endsWith(".jsonl") ? lines(await response.text()) : await response.json();
  } finally {
    clearTimeout(timeout);
  }
}

function indexRecords(rows, groups) {
  const index = new Map(groups.map(group => [key(group.title), group]));
  const records = rows.map(row => {
    const jurisdiction = key(row.jurisdiction);
    const group = index.get(jurisdiction);
    if (!group || !row.id || !row.title) throw new Error("Record outside the jurisdiction register or missing a title or ID");
    group.loaded = (group.loaded || 0) + 1;
    const text = [row.title, row.act_number, row.act_year, row.jurisdiction, row.handle,
      row.enactment_date_as_catalogued].filter(Boolean).join(" ");
    return {row, jurisdiction, search: words(text)};
  });
  records.sort((a, b) => a.row.title.localeCompare(b.row.title, "en") || a.jurisdiction.localeCompare(b.jurisdiction));
  groups.sort((a,b) => key(a.title) === "central" ? -1 : key(b.title) === "central" ? 1 : a.title.localeCompare(b.title));
  return {records, groups};
}

async function bundled(request = load) {
  const [report, roster, collections, central, states] = await Promise.all(
    ["coverage.json", "jurisdictions.jsonl", "collections.jsonl", "central_acts.jsonl", "state_acts.jsonl"]
      .map(name => request(bundledRoot + name)));
  if (central.length !== report.central_records || states.length !== report.state_ut_act_records ||
      roster.length !== report.jurisdictions) throw new Error("Bundled coverage counts disagree with the records");
  const byCommunity = new Map(collections.map(row => [row.community_id, row]));
  const groups = roster.map(j => {
    const collection = byCommunity.get(j.id);
    const isCentral = key(j.title) === "central";
    return {title: display(j.title), source: collection?.url || (isCentral && report.central_collection) || j.url,
      expected: isCentral ? report.central_source_records : collection?.reported_records, loaded: 0};
  });
  const result = indexRecords(central.concat(states), groups);
  return {...result, mode: "bundled", report};
}

function snapshotUrl(report, file) {
  if (!/^\d+-\d+$/.test(report.run)) throw new Error("Unrecognised snapshot identifier");
  const url = snapshotRoot + "runs/" + report.run + "/" + file;
  if (report.urls?.[file] !== url) throw new Error("Snapshot file is missing its run-specific URL");
  return url;
}

async function published(report, local, request = load) {
  const [central, states, collections] = await Promise.all(
    ["central_acts.jsonl", "state_acts.jsonl", "collections.jsonl"].map(file => request(snapshotUrl(report, file))));
  const completed = collections.filter(g => g.status === "complete").length;
  if (central.length !== report.central_records || states.length !== report.state_ut_membership_records ||
      collections.length !== report.jurisdictions_expected || completed !== report.completed_collections ||
      report.complete !== (completed === collections.length)) throw new Error("Snapshot totals disagree with its coverage report");
  const groups = collections.map(g => ({title: display(g.title), source: g.source_url, loaded: 0,
    status: g.status, reason: g.reason, expected: g.count, observed: g.observed_utc}));
  const incomplete = new Set(groups.filter(g => g.status !== "complete").map(g => key(g.title)));
  const localRows = local ? local.records.filter(r => incomplete.has(r.jurisdiction)).map(r => r.row) : [];
  const result = indexRecords(central.concat(states, localRows), groups);
  for (const group of groups) {
    if (group.status === "complete" && group.loaded !== group.expected) throw new Error("Snapshot count disagrees for " + group.title);
  }
  return {...result, mode: "published", report, localCount: localRows.length};
}

function matching(records, jurisdiction, query) {
  const terms = words(query).split(" ").filter(Boolean);
  return records.filter(record => (!jurisdiction || record.jurisdiction === jurisdiction) &&
    terms.every(term => record.search.includes(term)));
}

function legalStatusLink(title) {
  const q = title.trim().replace(/^the\s+/i, "").replace(/,?\s+\d{4}\.?$/, "");
  return "./status.html#all?" + new URLSearchParams({q});
}

function safeURL(value) {
  if (typeof value !== "string") return "";
  try {
    const url = new URL(value);
    return url.protocol === "https:" ? url.href : "";
  } catch { return ""; }
}

async function startNational() {
  const byId = id => document.getElementById(id);
  const element = (tag, text) => {
    const node = document.createElement(tag);
    if (text !== undefined) node.textContent = text;
    return node;
  };
  const link = (text, url) => {
    const a = element("a", text);
    a.href = url;
    return a;
  };
  const options = byId("publication"), jurisdiction = byId("jurisdiction"), search = byId("national-search");
  const editions = new Map(), cache = new Map(), notices = new Set();
  const receipts = {}, completed = new Set();
  let courts;
  let edition, currentPage = 1, revision = 0, local = null;
  const notice = extra => {
    const node = byId("publication-notice");
    node.textContent = [...notices, extra].filter(Boolean).join(" ");
    node.hidden = !node.textContent;
  };
  function acquisitionCard(id, paragraphs, sources) {
    const node = byId(id);
    node.replaceChildren(...paragraphs.map(value => element("p", value)));
    for (const [label, href] of sources) node.append(link(label, href));
  }
  function reportAcquisitions() {
    const joined = receipts.joined, direct = receipts.direct;
    const paragraphs = [], sources = [];
    if (joined) {
      paragraphs.push(number(joined.summary.coverage.unique_acts_with_verified_pdf) + " of " +
        number(joined.records.size) + " Acts have at least one verified PDF across the reconciled captures.");
      const outcomes = joined.summary.coverage.current_listing_coverage;
      paragraphs.push(number(outcomes.complete || 0) + " current attachment listings matched in full, " +
        number(outcomes.partial || 0) + " in part. All original publisher files were verified for " +
        number(joined.summary.coverage.acts_with_all_publisher_originals) + " Acts.");
      sources.push(["Reconciled coverage", joined.url], ["Per-Act receipts", "../data/act_texts/runs/joined-acts.tsv"]);
    }
    if (direct) {
      const d = direct.summary;
      paragraphs.push("Direct government-portal captures verified PDFs for " + number(d.acts_with_verified_pdf || 0) +
        " of " + number(d.inventory_items) + " Acts. " + number(d.acts_with_a_complete_retrieval_receipt || 0) +
        " have a complete retrieval in at least one direct capture.");
      sources.push(["Direct capture sources", direct.url]);
    }
    if (paragraphs.length || (completed.has("joined") && completed.has("direct"))) {
      acquisitionCard("central-coverage", paragraphs.length ? paragraphs : ["Central receipt data is unavailable."], sources);
    }
    if (receipts.state) {
      const s = receipts.state.summary;
      const summary = number(s.with_pdf) + " of " + s.selected + " selected Acts have a verified PDF, covering " +
        s.jurisdictions_with_pdf + " of " + s.jurisdictions + " jurisdictions. The initial capture covered " +
        s.direct_with_pdf + " Acts. The first recovery brought that total to " + s.prior_repair_with_pdf +
        ", and the follow-up added " + (s.with_pdf - s.prior_repair_with_pdf) + ".";
      const base = "https://github.com/rajatyadav2505/NyayLean/tree/source-snapshots/state-act-texts/";
      acquisitionCard("state-coverage", [summary, s.pdf_objects + " distinct PDF files, " +
        s.text_objects + " with derived text. " + (s.selected - s.with_pdf) + " selected Acts still lack a verified PDF. " +
        s.listing_errors + " listing errors. Catalogue observation " + s.observed + "."],
        [["Final State/UT receipts", receipts.state.url], ["First recovery", base + "repairs/" + s.direct_run + "/" + s.prior_repair_run],
         ["Initial capture", base + "runs/" + s.direct_run]]);
    } else if (completed.has("state")) {
      acquisitionCard("state-coverage", ["State and union territory acquisition receipts are unavailable."], []);
    }
    if (edition) renderResults();
  }
  function rowReceipt(row, li) {
    const obs = NationalReceipts.actReceipt(row, receipts);
    const text = element("p", NationalReceipts.label(obs));
    text.className = "document-status";
    li.append(text);
    if (!obs.url) return;
    const details = element("details");
    details.className = "receipt-detail";
    details.append(element("summary", "Document receipts"));
    if (obs.listed !== undefined) {
      if (/^\d+$/.test(obs.listed)) {
        details.append(element("p", "Latest official listing: " + obs.matched + " of " + obs.listed +
          " attachments matched. Publisher originals verified: " + obs.originals + "."));
      } else if (obs.verified) details.append(element("p", "A captured PDF is verified. Current listing coverage is unresolved."));
    }
    if (obs.pdfs?.length) {
      details.append(element("p", row.jurisdiction.toLowerCase() === "central" ?
        "Files in the direct government-portal receipts" : "Verified files"));
      for (const file of obs.pdfs) {
        const p = element("p");
        if (safeURL(file.url)) p.append(link("Official PDF ↗", safeURL(file.url)), " · ");
        if (safeURL(file.mirror)) p.append(link("Verified mirror copy ↗", safeURL(file.mirror)), " · ");
        if (safeURL(file.receipt_url)) p.append(link("File verification receipt ↗", safeURL(file.receipt_url)), " · ");
        if (safeURL(file.artifact_url)) p.append(link("Source run artifact ↗", safeURL(file.artifact_url)), " · ");
        p.append(file.verification.replaceAll("_", " ") + (file.text ? " · derived text recorded" : ""), element("br"),
          element("code", "SHA-256 " + file.sha256));
        details.append(p);
      }
    }
    details.append(link("Acquisition evidence", obs.url));
    if (obs.directURL) details.append(" · ", link("Direct Act receipt", obs.directURL));
    for (const id of obs.runIds || []) {
      details.append(" · ", link("Verified in run " + id, "https://github.com/rajatyadav2505/NyayLean/actions/runs/" + id));
    }
    li.append(details);
  }
  function listCourt() {
    if (!courts) return;
    const query = words(byId("court-search").value).split(" ").filter(Boolean);
    const rows = courts.records.filter(row => {
      const full = words([row.title, row.date, row.kind].join(" "));
      return query.every(w => full.includes(w));
    });
    byId("court-count").textContent = number(rows.length) + (rows.length === 1 ? " verified record" : " verified records");
    byId("court-list").replaceChildren(...rows.map(row => {
      const li = element("li"), small = element("small", row.kind + " · " + row.date);
      if (safeURL(row.source)) li.append(link(row.title, safeURL(row.source)));
      else li.append(row.title);
      if (safeURL(row.listing)) small.append(" · ", link("Court listing ↗", safeURL(row.listing)));
      li.append(small);
      return li;
    }));
  }
  async function loadAcquisition(name, request) {
    try { receipts[name] = await request(); }
    catch { /* An unavailable receipt leaves the source catalogue accessible. */ }
    completed.add(name);
    reportAcquisitions();
  }
  loadAcquisition("joined", NationalReceipts.getJoined);
  loadAcquisition("direct", NationalReceipts.getDirect);
  loadAcquisition("state", async () => NationalReceipts.getState(await load("./national.state.json")));
  NationalReceipts.getCourt().then(result => {
    courts = result;
    const counts = courts.coverage.by_kind;
    byId("court-coverage").replaceChildren(document.createTextNode(counts.landmark + " landmarks, " +
      counts.judgment + " latest judgments and " + counts.order + " latest orders in the verified snapshot. "),
      link("Document verification receipt", "../data/sci/receipts/coverage.json"));
    listCourt();
  }).catch(() => { byId("court-coverage").textContent = "The Supreme Court document receipts could not be opened."; });
  byId("court-search").addEventListener("input", listCourt);
  function renderResults() {
    const selectedCoverage = byId("document-filter").value;
    const matches = matching(edition?.records || [], jurisdiction.value, search.value);
    const records = selectedCoverage ?
      matches.filter(({row}) => NationalReceipts.filter(NationalReceipts.actReceipt(row, receipts), selectedCoverage)) : matches;
    const pages = Math.max(1, Math.ceil(records.length / pageSize));
    currentPage = Math.min(currentPage, pages);
    byId("match-count").textContent = number(records.length) + (records.length === 1 ? " matching record" : " matching records");
    byId("page-number").textContent = "Page " + currentPage + " of " + number(pages);
    byId("previous").disabled = currentPage <= 1;
    byId("next").disabled = currentPage >= pages;
    const list = byId("national-results");
    list.start = (currentPage - 1) * pageSize + 1;
    list.replaceChildren();
    const groups = new Map(edition?.groups.map(g => [key(g.title), g]));
    for (const {row, jurisdiction: j} of records.slice(list.start - 1, list.start - 1 + pageSize)) {
      const li = element("li"), links = element("div"), group = groups.get(j);
      links.className = "national-links";
      const title = element("h2", row.title);
      const label = [group.title, row.act_number && "Act " + row.act_number, row.act_year,
        row.enactment_date_as_catalogued && "Catalogue date " + row.enactment_date_as_catalogued,
        group.status && group.status !== "complete" && "Bundled record"].filter(Boolean).join(" · ");
      if (safeURL(row.url)) links.append(link("India Code record ↗", safeURL(row.url)));
      const gazettes = [row.gazette_url, ...(Array.isArray(row.gazette_urls) ? row.gazette_urls : [])];
      for (const url of new Set(gazettes.map(safeURL).filter(Boolean))) links.append(link("Gazette ↗", url));
      links.append(link("Search legal status", legalStatusLink(row.title)));
      li.append(element("small", label), title, links);
      rowReceipt(row, li);
      list.append(li);
    }
  }
  function show(data) {
    edition = data;
    const previous = jurisdiction.value, report = data.report;
    jurisdiction.replaceChildren(new Option("All jurisdictions", ""));
    const details = byId("collection-report");
    details.replaceChildren();
    for (const g of data.groups) {
      jurisdiction.add(new Option(g.title, key(g.title)));
      const p = element("p");
      p.append(safeURL(g.source) ? link(g.title, safeURL(g.source)) : element("strong", g.title));
      if (data.mode === "bundled") p.append(" · " + number(g.loaded) + " displayed" + (Number.isInteger(g.expected) ? " of " + number(g.expected) + " reported" : ""));
      else if (g.status === "complete") p.append(" · " + number(g.loaded) + " records" + (g.observed ? " · observed " + g.observed.slice(0,10) : ""));
      else p.append(" · " + g.status + (g.reason ? " · " + g.reason : "") + " · " + number(g.loaded) + " bundled records available");
      details.append(p);
    }
    jurisdiction.value = [...jurisdiction.options].some(o => o.value === previous) ? previous : "";
    if (data.mode === "bundled") {
      byId("coverage").textContent = "Bundled edition reviewed " + report.reviewed_on + ". " + number(report.central_records) +
        " Central records and " + number(report.state_ut_act_records) + " of " + number(report.state_ut_reported_membership) + " reported state and union territory memberships.";
    } else {
      byId("coverage").textContent = "Published run " + report.run + " · " + report.completed_collections + " of " + report.jurisdictions_expected +
        " collections complete · " + number(report.central_records) + " Central records · " + number(report.state_ut_membership_records) +
        " state and union territory memberships (" + number(report.state_ut_unique_item_ids) + " distinct item IDs)." +
        (data.localCount ? " The results also include " + number(data.localCount) + " bundled records from incomplete collections." : "");
      details.prepend(link("Download the coverage report ↗", snapshotUrl(report, "coverage.json")));
    }
    currentPage = 1;
    renderResults();
  }
  function setOptions(selected) {
    options.replaceChildren();
    for (const [id, {label}] of editions) options.add(new Option(label, id));
    options.value = selected;
    options.disabled = editions.size <= 1;
  }
  async function select(id) {
    const token = ++revision;
    setOptions(id);
    notice(id !== "local" && !cache.has(id) ? "Loading published records…" : "");
    try {
      const data = cache.get(id) || await published(editions.get(id).report, local);
      if (token !== revision) return;
      cache.set(id, data);
      show(data);
      notice();
    } catch (e) {
      if (token !== revision) return;
      notices.add("Published records for " + id + " could not be opened (" + e.message + ").");
      const previous = edition?.report?.run || (local && "local");
      if (previous) {
        setOptions(previous);
        show(cache.get(previous));
      } else byId("coverage").textContent = "Catalogue records are temporarily unavailable. Try another edition or visit India Code.";
      notice();
    }
  }
  for (const [id, shift] of [["previous", -1], ["next", 1]]) byId(id).addEventListener("click", () => {
    currentPage += shift;
    renderResults();
  });
  [search, jurisdiction, byId("document-filter")].forEach(control => control.addEventListener(control === search ? "input" : "change", () => {
    currentPage = 1; renderResults();
  }));
  options.addEventListener("change", () => select(options.value));
  const pointers = Promise.allSettled(["latest-complete", "latest-attempt"].map(file => load(snapshotRoot + file + ".json")));
  try {
    local = await bundled();
    cache.set("local", local);
    editions.set("local", {label: "Bundled edition"});
    show(local);
  } catch (e) {
    notices.add("Bundled catalogue unavailable (" + e.message + ").");
  }
  const reports = await pointers;
  const ids = [];
  for (const [i, result] of reports.entries()) {
    const label = i ? "Latest attempt" : "Latest complete edition";
    try {
      if (result.status === "rejected") throw result.reason;
      const report = result.value;
      snapshotUrl(report, "coverage.json");
      if (!i && !report.complete) throw new Error("incomplete report");
      if (!editions.has(report.run)) {
        editions.set(report.run, {report, label: label + " · " + report.run});
        ids.push(report.run);
      }
      if (i && !report.complete) notices.add("The latest attempt completed " + report.completed_collections + " of " +
        report.jurisdictions_expected + " collections. Select that edition to see the affected jurisdictions.");
    } catch {
      notices.add(label + " is unavailable.");
    }
  }
  if (ids.length) await select(ids[0]);
  else if (local) { setOptions("local"); notice(); }
  else {
    byId("coverage").textContent = "Catalogue records are temporarily unavailable.";
    byId("collection-report").append(link("Browse India Code ↗", "https://indiacode.gov.in/"));
    notice(); renderResults();
  }
}

if (typeof document !== "undefined") startNational();
if (typeof module !== "undefined") module.exports = {bundled, published, matching, legalStatusLink, safeURL, lines};
