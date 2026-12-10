(() => {
  "use strict";
  const manifest = "a9948e8d9442b58528681b5b716d44049725c92ec98ce5e6a7705944105f0625";
  const origin = "https://raw.githubusercontent.com/rajatyadav2505/NyayLean/source-snapshots/sci/search/v1/" + manifest + "/";
  const prefixes = Array.from({length: 256}, (_, i) => i.toString(16).padStart(2, "0"));
  const hex = async data => Array.from(new Uint8Array(await crypto.subtle.digest("SHA-256", data)),
    byte => byte.toString(16).padStart(2, "0")).join("");
  const normalized = text => text.normalize("NFKC").toLowerCase().match(/[\p{L}\p{M}\p{N}]+/gu) || [];
  const keysFor = async phrase => {
    const words = normalized(phrase);
    if (!words.length || words.length > 256) throw Error("Enter a phrase of 1–256 words.");
    return Promise.all(words.map(async word => (await hex(new TextEncoder().encode(word))).slice(0, 24)));
  };

  function decode(encoded, total) {
    const raw = atob(encoded || "");
    const values = [];
    let last = 0, partial = 0, scale = 1;
    for (let i = 0; i < raw.length; i++) {
      const byte = raw.charCodeAt(i);
      partial += (byte & 127) * scale;
      if (byte >= 128) {
        scale *= 128;
        if (!Number.isSafeInteger(scale)) throw Error("Invalid search-index posting.");
      } else {
        last += partial;
        if (!Number.isSafeInteger(last) || (values.length && partial === 0) || last >= total) {
          throw Error("Invalid search-index position.");
        }
        values.push(last);
        partial = 0;
        scale = 1;
      }
    }
    if (scale !== 1) throw Error("Incomplete search-index posting.");
    return values;
  }

  function pageTable(meta) {
    if (meta.format_version !== 1 || meta.source_manifest_sha256 !== manifest ||
        prefixes.some(p => !meta.shards[p]) || meta.documents.length !== meta.documents_total) {
      throw Error("Search inventory or document totals are inconsistent.");
    }
    let end = 0, totalPages = 0;
    const pages = [];
    for (const doc of meta.documents) {
      const url = new URL(doc.url);
      if (url.protocol !== "https:" || !/(^|\.)sci\.gov\.in$/i.test(url.hostname) ||
          doc.start !== end || !Array.isArray(doc.page_tokens)) throw Error("Invalid court document receipt.");
      for (let i = 0; i < doc.page_tokens.length; i++) {
        const count = doc.page_tokens[i];
        if (!Number.isSafeInteger(count) || count < 0) throw Error("Invalid page boundary.");
        end += count;
        totalPages++;
        if (count) pages.push({doc, number: i + 1, end});
      }
    }
    if (end !== meta.tokens_total || totalPages !== meta.pages_total || pages.length !== meta.pages_with_text) {
      throw Error("Search coverage totals do not match the page boundaries.");
    }
    return pages;
  }

  async function fixedDownload(onProgress) {
    const fetchPublic = async path => {
      const res = await fetch(origin + path, {credentials: "omit", referrerPolicy: "no-referrer"});
      if (!res.ok) throw Error("The published index is unavailable. Try loading it again.");
      return res;
    };
    const meta = await (await fetchPublic("coverage.json")).json();
    const pages = pageTable(meta);
    const shards = new Map();
    // Always fetch every prefix in a fixed sequence, independently of any phrase.
    let next = 0;
    async function worker() {
      while (next < prefixes.length) {
        const prefix = prefixes[next++];
        const bytes = await (await fetchPublic("shards/" + prefix + ".json")).arrayBuffer();
        const info = meta.shards[prefix];
        if (bytes.byteLength !== info.bytes || await hex(bytes) !== info.sha256) throw Error("Search-index shard verification failed.");
        shards.set(prefix, JSON.parse(new TextDecoder().decode(bytes)));
        onProgress(shards.size);
      }
    }
    const completed = await Promise.allSettled(Array.from({length: 6}, () => worker()));
    const failed = completed.find(job => job.status === "rejected");
    if (failed) throw failed.reason;
    return {meta, pages, shards};
  }

  function lowerBound(list, target) {
    let lo = 0, hi = list.length;
    while (lo < hi) {
      const mid = Math.floor((lo + hi) / 2);
      if (list[mid] < target) lo = mid + 1;
      else hi = mid;
    }
    return lo;
  }

  async function match(index, phrase, documentId) {
    const keys = await keysFor(phrase);
    const decoded = new Map();
    for (const key of new Set(keys)) {
      const raw = index.shards.get(key.slice(0, 2))[key.slice(2)];
      decoded.set(key, decode(raw, index.meta.tokens_total));
    }
    const seq = keys.map(key => decoded.get(key));
    let anchor = 0;
    for (let i = 1; i < seq.length; i++) if (seq[i].length < seq[anchor].length) anchor = i;
    const hits = new Map();
    let page = 0;
    for (const at of seq[anchor]) {
      const start = at - anchor;
      if (start < 0) continue;
      while (page < index.pages.length && index.pages[page].end <= start) page++;
      const row = index.pages[page];
      if (!row || start + seq.length > row.end || (documentId && row.doc.id !== documentId)) continue;
      if (seq.every((list, i) => i === anchor || list[lowerBound(list, start + i)] === start + i)) {
        hits.set(row, 1 + (hits.get(row) || 0));
      }
    }
    return hits;
  }

  if (typeof module !== "undefined" && module.exports) module.exports = {manifest, normalized, pageTable, fixedDownload, match};
  if (typeof document === "undefined") return;
  const byId = id => document.getElementById(id);
  const load = byId("sci-index-load"), search = byId("sci-phrase-search"), input = byId("sci-phrase"),
    select = byId("sci-document"), status = byId("sci-index-status"), results = byId("sci-page-results"),
    more = byId("sci-more"), example = byId("sci-example");
  const text = (tag, label) => { const el = document.createElement(tag); el.textContent = label; return el; };
  let index, rows = [], shown = 0, version = 0;
  function clear() { version++; rows = []; shown = 0; results.replaceChildren(); more.hidden = true; }
  function showMore() {
    for (const [row, amount] of rows.slice(shown, shown + 25)) {
      const entry = document.createElement("article");
      entry.className = "conflict-entry";
      const ref = text("a", "Read PDF page " + row.number + " ↗");
      const pdf = new URL(row.doc.url);
      pdf.hash = "page=" + row.number;
      ref.href = pdf.href;
      ref.rel = "noreferrer";
      entry.append(text("h3", row.doc.title), text("p", [row.doc.neutral_citation || row.doc.case_number,
        row.doc.date, row.doc.kind, amount + (amount === 1 ? " occurrence" : " occurrences")].filter(Boolean).join(" · ")), ref);
      results.append(entry);
    }
    shown = Math.min(shown + 25, rows.length);
    more.hidden = shown >= rows.length;
  }
  load.addEventListener("click", async () => {
    load.disabled = true;
    status.textContent = "Fetching public coverage…";
    try {
      index = await fixedDownload(n => { status.textContent = "Verifying public index files · " + n + " of 256"; });
      const m = index.meta, unknown = m.documents.filter(d => d.physical_pages_known === false).length;
      status.textContent = "Searchable text in " + m.documents_with_text + " of " + m.documents_total +
        " PDFs and " + m.pages_with_text + " of " + m.pages_total + " known physical pages. " +
        (m.pages_total - m.pages_with_text) + " pages have no indexed words. " + unknown +
        " documents have an unknown page count. Scans without searchable text and wording lost in extraction can escape a match.";
      for (const doc of m.documents) select.add(new Option(doc.title + " · " + doc.date, doc.id));
      load.hidden = true;
      input.disabled = select.disabled = search.disabled = example.disabled = false;
      input.focus();
    } catch (err) {
      status.textContent = (err.message || "The index could not be loaded.") + " Search requires the complete verified download.";
      load.disabled = false;
    }
  });
  async function query() {
    clear();
    const current = version;
    try {
      const hits = await match(index, input.value, select.value);
      if (current !== version) return;
      rows = Array.from(hits);
      const documents = new Set(rows.map(([row]) => row.doc.id));
      results.append(text("h3", rows.length ? rows.length + " matching pages in " + documents.size + " documents" : "No matching indexed page"),
        text("p", rows.length ? "Inspect the linked page to identify the speaker and the Court’s treatment." :
          "Earlier use may appear in different wording, an unsearchable page or another decision."));
      showMore();
    } catch (err) { if (current === version) results.textContent = err.message; }
  }
  more.addEventListener("click", showMore);
  search.addEventListener("click", query);
  example.addEventListener("click", () => {
    input.value = "right to privacy";
    select.value = "sci-landmark-2017-08-24-w-p-c-no-494-2012";
    query();
  });
  input.addEventListener("input", clear);
  select.addEventListener("change", clear);
  input.addEventListener("keydown", event => { if (event.key === "Enter") query(); });
})();
