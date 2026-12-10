"use strict";

const NationalReceipts = (() => {
  const repo = "rajatyadav2505/NyayLean";
  const raw = "https://raw.githubusercontent.com/" + repo + "/source-snapshots/";
  const tree = "https://github.com/" + repo + "/tree/source-snapshots/";
  const direct = "central-act-texts/comparisons/48506179840-48509563181/";
  const joinedRoot = "../data/act_texts/runs/";
  const sci = "../data/sci/";
  const uuid = /^[a-f0-9]{8}(?:-[a-f0-9]{4}){3}-[a-f0-9]{12}$/i;
  const digest = /^[a-f0-9]{64}$/;
  const states = {
    complete: "All listed attachments accounted for",
    partial: "Some listed attachments verified",
    none: "No verified PDF in this capture",
    empty_source_listing: "Official listing returned no attachments",
    listing_error: "Official attachment listing unavailable",
    unknown: "Attachment coverage unresolved",
    not_selected: "Outside this selected collection",
    unavailable: "Acquisition receipts unavailable"
  };
  function requireReceipt(condition, message) { if (!condition) throw new Error(message); }
  async function checkedText(path, expected) {
    requireReceipt(digest.test(expected), "Missing receipt checksum");
    const response = await fetch(path, {signal: AbortSignal.timeout(22000)});
    if (!response.ok) throw new Error("HTTP " + response.status);
    const bytes = await response.arrayBuffer();
    const hashed = new Uint8Array(await crypto.subtle.digest("SHA-256", bytes));
    const actual = Array.from(hashed, n => n.toString(16).padStart(2, "0")).join("");
    requireReceipt(actual === expected, "Receipt checksum differs");
    return new TextDecoder("utf-8", {fatal: true}).decode(bytes);
  }
  function index(rows, idKey, count) {
    const indexed = new Map();
    for (const row of rows) {
      const id = row[idKey];
      requireReceipt(uuid.test(id) && !indexed.has(id), "Missing or duplicate India Code UUID");
      indexed.set(id, row);
    }
    requireReceipt(indexed.size === count, "Receipt total differs");
    return indexed;
  }
  function readTSV(text) {
    // The publisher writes TSV using Python's csv module; quoted titles may span lines.
    const rows = [], row = [];
    let value = "", quoted = false;
    for (let i = 0; i < text.length; i++) {
      const c = text[i];
      if (quoted && c === '"' && text[i + 1] === '"') { value += '"'; i++; }
      else if (c === '"' && (quoted || !value)) quoted = !quoted;
      else if (!quoted && c === "\t") { row.push(value); value = ""; }
      else if (!quoted && (c === "\n" || c === "\r")) {
        if (c === "\r" && text[i + 1] === "\n") i++;
        row.push(value); rows.push(row.splice(0)); value = "";
      } else value += c;
    }
    requireReceipt(!quoted, "Unclosed TSV field");
    if (row.length || value) { row.push(value); rows.push(row); }
    const fields = rows.shift();
    requireReceipt(fields?.includes("india_code_item_id") && fields.includes("listing_coverage"), "Unknown joined register");
    return rows.map(values => {
      requireReceipt(values.length === fields.length, "Incomplete TSV row");
      return Object.fromEntries(fields.map((field, i) => [field, values[i]]));
    });
  }
  async function getJoined() {
    const summary = await load(joinedRoot + "joined-coverage.json");
    const rows = readTSV(await checkedText(joinedRoot + "joined-acts.tsv", summary.joined_acts_sha256));
    const records = index(rows, "india_code_item_id", summary.coverage.inventory_acts);
    requireReceipt(rows.length > 0 && rows.every(row => Object.hasOwn(states, row.listing_coverage)), "Invalid attachment classification");
    requireReceipt(rows.filter(r => r.verified_runs).length === summary.coverage.unique_acts_with_verified_pdf,
      "Verified Act total differs");
    return {summary, records, url: joinedRoot + "joined-coverage.json"};
  }
  async function getDirect() {
    const pointer = await load(raw + direct + "latest.json");
    const id = pointer.receipt_sha256;
    requireReceipt(digest.test(id) && pointer.coverage === id + "/coverage.json" &&
      pointer.outcomes === id + "/outcomes.jsonl", "Unknown receipt pointer");
    const base = raw + direct + id + "/";
    const summary = await load(base + "coverage.json");
    requireReceipt(summary.receipt_sha256 === id, "Mismatched receipt edition");
    const rows = lines(await checkedText(base + "outcomes.jsonl", summary.outcomes_sha256));
    rows.forEach((r, i) => {
      r.evidence = tree.replace("/tree/", "/blob/") + direct + id + "/outcomes.jsonl#L" + (i + 1);
    });
    return {summary, records: index(rows, "item", summary.inventory_items), url: tree + direct + id};
  }
  function getState(data) {
    const url = tree + "state-act-texts/repairs/" + data.direct_run + "/" + data.repair_run;
    const records = index(data.records.map((row, i) => ({...row,
      evidence: url.replace("/tree/", "/blob/") + "/joined.jsonl#L" + (i + 1)})), "id", data.selected);
    requireReceipt(data.records.filter(r => r.pdfs.length).length === data.with_pdf &&
      data.records.every(r => Object.hasOwn(states, r.status)), "Invalid State/UT receipt total or status");
    return {records, summary: data, url};
  }
  function actReceipt(row, sources) {
    if (row.jurisdiction.toLowerCase() !== "central") {
      if (!sources.state) return {status: "unavailable"};
      const item = sources.state.records.get(row.id);
      if (!item || item.jurisdiction !== row.jurisdiction) return {status: "not_selected"};
      return {status: item.status, pdfs: item.pdfs, url: item.evidence};
    }
    const joined = sources.joined?.records.get(row.id);
    const directItem = sources.direct?.records.get(row.id);
    const runs = Object.values(directItem?.runs || {});
    const files = new Map();
    for (const run of runs) for (const doc of run.attachments) {
      files.set(doc.sha256, {sha256: doc.sha256, url: doc.url, verification: doc.verification, text: !!doc.text_sha256});
    }
    if (joined) {
      return {status: joined.listing_coverage, basis: "listed", verified: !!joined.verified_runs, listed: joined.listed_attachments,
        matched: joined.matched_listed_attachments, originals: joined.publisher_originals_verified,
        pdfs: [...files.values()], url: sources.joined.url, directURL: directItem?.evidence,
        runIds: joined.verified_runs.split(",").filter(id => /^\d+$/.test(id))};
    }
    if (!directItem) return {status: sources.joined || sources.direct ? "not_selected" : "unavailable"};
    const status = runs.some(r => r.outcome === "downloaded") ? "complete" : files.size ? "partial" :
      runs.some(r => r.failure_category === "empty_source_listing") ? "empty_source_listing" : runs.length ? "none" : "unknown";
    return {status, pdfs: [...files.values()], url: directItem.evidence || sources.direct.url};
  }
  function label(observation) {
    if (observation.basis !== "listed") return states[observation.status];
    const matched = observation.status === "none" ? "No current listed attachment matched" : states[observation.status];
    return (observation.verified ? "Verified PDF captured" : "No verified PDF recorded") + " · " + matched;
  }
  function filter(observation, selection) {
    if (!selection) return true;
    const hasPDF = observation.verified || !!observation.pdfs?.length;
    if (selection === "has_pdf") return hasPDF;
    if (selection === "no_pdf") return !hasPDF && (observation.basis === "listed" ||
      !["not_selected", "unavailable", "unknown"].includes(observation.status));
    return observation.status === selection;
  }
  function joinCourt(coverage, receipts, lists) {
    const cases = new Map(lists.flat().map(row => [row.id, row]));
    const seen = new Set();
    requireReceipt(receipts.length === coverage.verified_records, "Judicial receipt count differs");
    return receipts.map(doc => {
      const record = cases.get(doc.id);
      requireReceipt(record?.kind === doc.kind && !seen.has(doc.id) && digest.test(doc.sha256), "Judicial source identity differs");
      seen.add(doc.id);
      return {id: doc.id, kind: doc.kind, title: record.title, date: record.date, source: doc.url, listing: record.url};
    });
  }
  async function getCourt() {
    const coverage = await load(sci + "receipts/coverage.json");
    const [text, ...lists] = await Promise.all([checkedText(sci + "receipts/documents.jsonl", coverage.public_manifest_sha256),
      ...["landmarks", "latest_judgments", "latest_orders"].map(name => load(sci + name + ".jsonl"))]);
    return {coverage, records: joinCourt(coverage, lines(text), lists)};
  }
  return {states, label, filter, getState, getJoined, getDirect, actReceipt, getCourt, joinCourt, readTSV};
})();
if (typeof module !== "undefined") module.exports = NationalReceipts;
