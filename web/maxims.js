"use strict";

const book = "https://archive.org/details/cu31924022835551";
const $ = id => document.getElementById(id);
const states = { chapters: [], alphabet: [], uses: [], selected: "", page: 0, list: [], mode: "chapters", errors: new Set() };
const pageSize = 12;
const fold = value => String(value || "").normalize("NFD").replace(/[\u0300-\u036f]/g, "")
  .toLowerCase().replaceAll("æ", "ae").replaceAll("œ", "oe");

function make(tag, text, cls) {
  const el = document.createElement(tag);
  if (text !== undefined) el.textContent = text;
  if (cls) el.className = cls;
  return el;
}
function anchor(label, href, cls) {
  const a = make("a", label, cls);
  const url = new URL(href, location.href);
  if (["https:", "http:"].includes(url.protocol)) a.href = url.href;
  return a;
}
function makeButton(label, callback, cls) {
  const el = make("button", label, cls);
  el.type = "button";
  el.addEventListener("click", callback);
  return el;
}
function cleanModelURL(path) {
  if (path.startsWith("NyayLean/")) return "../" + path;
  return path;
}
let modelText;
function attachModel(article, reference) {
  if (!reference) return;
  if (reference.includes("/") || reference.endsWith(".lean")) {
    article.append(anchor("Read Lean model ↗", cleanModelURL(reference)));
    return;
  }
  const declaration = reference.match(/^NyayLean\.Maxims\.([A-Za-z0-9_]+)$/)?.[1];
  if (!declaration) return;
  const href = "../NyayLean/Maxims.lean";
  const source = anchor("Read Lean model · " + declaration + " ↗", href);
  article.append(source);
  if (!modelText) modelText = fetch(href).then(async response => {
    if (!response.ok) throw Error("Lean file unavailable");
    return (await response.text()).split("\n");
  }).catch(error => { modelText = undefined; throw error; });
  modelText.then(lines => {
    const definition = new RegExp("^(def|theorem) " + declaration + "\\b");
    const first = lines.findIndex(line => definition.test(line));
    if (first === -1 || !article.isConnected) return;
    source.href = href + "#L" + (first + 1);
    const last = lines.slice(first + 1).findIndex(line => !line.trim());
    const code = lines.slice(first, first + (last === -1 ? 8 : Math.min(last + 1, 10)));
    const block = make("pre");
    block.append(make("code", code.join("\n")));
    article.append(block);
  }).catch(() => {});
}
function title(row) {
  return row.latin || row.ocr;
}
function locationLabel(row) {
  if (row.latin) return "Chapter " + row.chapter + " · [" + row.page + "]";
  const pages = row.end_pdf_page && row.end_pdf_page !== row.pdf_page ? row.pdf_page + "–" + row.end_pdf_page : row.pdf_page;
  return "Alphabetical register · PDF p. " + pages + " · " + row.column + " column";
}
function selectedApplications(id) {
  return states.uses.filter(app => app.maxim_id === id);
}
function renderDetail() {
  const target = $("maxim-detail");
  const row = states.list.find(item => item.id === states.selected);
  target.replaceChildren();
  if (!row) {
    target.append(make("p", "Try a different search, chapter or register.", "empty"));
    return;
  }
  const heading = make("div", undefined, "record-head");
  heading.append(make("h2", title(row)));
  const leaf = row.text_leaf ?? (Number(row.pdf_page) - 1);
  heading.append(anchor(row.latin ? "Read Broom ↗" : "View scan ↗", book + "/page/n" + leaf + "/mode/2up", "link-button"));
  target.append(heading, make("p", locationLabel(row), "record-lede"));
  if (row.gloss) {
    target.append(make("p", row.gloss, "scope"));
    const citation = make("p", "Editorial English gloss · Bracketed pages follow Broom’s London pagination. ", "record-lede");
    citation.append(anchor("Contents entry ↗", book + "/page/n" + row.contents_leaf + "/mode/2up"));
    target.append(citation);
  }
  if (row.ocr) {
    target.append(make("p", "This transcription follows the scan’s OCR. Check spelling, punctuation and references against the linked page.", "scope"));
  }
  const uses = selectedApplications(row.id);
  if (!uses.length) {
    const note = states.errors.has("uses")
      ? "The Indian applications register could not be loaded."
      : "This is a historical source entry. A current Indian application has yet to be linked here.";
    target.append(make("p", note, "empty"));
  }
  for (const use of uses) {
    const article = make("section", undefined, "maxim-application");
    article.append(make("h3", use.case), make("p", use.principle));
    if (use.limit) {
      const limit = make("p");
      limit.append(make("strong", "Limit. "), document.createTextNode(use.limit));
      article.append(limit);
    }
    article.append(anchor("Read decision · " + use.pinpoint + " ↗", use.url));
    attachModel(article, use.lean);
    target.append(article);
  }
  const note = make("p", undefined, "record-lede");
  note.append(anchor("Herbert Broom, A Selection of Legal Maxims (1874) ↗", book));
  target.append(note);
}
function renderList() {
  const list = $("maxim-list");
  const start = states.page * pageSize;
  const visible = states.list.slice(start, start + pageSize);
  const count = states.list.length;
  const unit = states.mode === "chapters" ? "headwords" : "OCR entries";
  $("maxim-count").textContent = states.errors.has(states.mode)
    ? "The selected register could not be loaded. Refresh the page to try again."
    : (count ? (start + 1) + "–" + (start + visible.length) + " of " : "") + count + " " + unit;
  list.replaceChildren(...visible.map((row, i) => {
    const li = make("li", undefined, "record-item");
    const btn = makeButton("", () => {
      states.selected = row.id;
      history.replaceState(null, "", "#" + encodeURIComponent(row.id));
      renderList();
      renderDetail();
      $("maxim-detail").focus({preventScroll: true});
      if (matchMedia("(max-width: 640px)").matches) $("maxim-detail").scrollIntoView({block: "start"});
    }, "record-button");
    btn.setAttribute("aria-pressed", String(states.selected === row.id));
    const body = make("span");
    body.append(make("span", title(row), "record-name"), make("span", locationLabel(row), "record-sub"));
    btn.append(make("span", (start + i + 1) + ".", "record-number"), body, make("span", "→", "arrow"));
    li.append(btn);
    return li;
  }));
  const pager = $("maxim-pages");
  pager.replaceChildren();
  if (count > pageSize) {
    const change = offset => {
      states.page += offset;
      states.selected = states.list[states.page * pageSize].id;
      renderList();
      renderDetail();
      document.querySelector("#maxim-list button")?.focus();
    };
    const prev = makeButton("← Previous", () => change(-1), "page-btn");
    const next = makeButton("Next →", () => change(1), "page-btn");
    prev.disabled = start === 0;
    next.disabled = start + pageSize >= count;
    pager.append(prev, next);
  }
}
function filter(targetId) {
  const chapterMode = states.mode === "chapters";
  $("chapter-control").hidden = !chapterMode;
  $("india-only").closest("label").hidden = !chapterMode;
  const terms = fold($("search").value).trim().split(/\s+/).filter(Boolean);
  states.list = states[states.mode].filter(row => {
    if (chapterMode && $("chapter").value && row.chapter !== $("chapter").value) return false;
    const uses = selectedApplications(row.id);
    if (chapterMode && $("india-only").checked && !uses.length) return false;
    const haystack = fold([title(row), row.gloss, row.chapter, row.page,
      ...uses.flatMap(use => [use.case, use.principle, use.limit, use.pinpoint])].join(" "));
    return terms.every(term => haystack.includes(term));
  });
  const idx = targetId ? states.list.findIndex(row => row.id === targetId) : -1;
  states.page = idx > -1 ? Math.floor(idx / pageSize) : 0;
  states.selected = states.list[Math.max(idx, 0)]?.id || "";
  renderList();
  renderDetail();
}
function selectFromHash() {
  const id = location.hash.slice(1);
  if (states.alphabet.some(row => row.id === id)) states.mode = "alphabet";
  else if (states.chapters.some(row => row.id === id)) states.mode = "chapters";
  $("maxim-register").value = states.mode;
  filter(id);
}
$("maxim-register").addEventListener("change", event => {
  states.mode = event.target.value;
  history.replaceState(null, "", location.pathname + location.search);
  filter();
});
for (const id of ["chapter", "india-only", "search"]) {
  $(id).addEventListener(id === "search" ? "input" : "change", () => filter());
}
window.addEventListener("hashchange", selectFromHash);
async function load(name, file) {
  try {
    const response = await fetch("../data/maxims/" + file);
    if (!response.ok) throw Error("HTTP " + response.status);
    const data = await response.json();
    if (!Array.isArray(data)) throw Error("Expected rows");
    states[name] = data;
  } catch { states.errors.add(name); }
}
Promise.all([load("chapters","index.json"), load("alphabet","alphabetical.json"), load("uses","applications.json")]).then(() => {
  for (const chapter of new Set(states.chapters.map(row => row.chapter))) {
    const opt = make("option", chapter);
    opt.value = chapter;
    $("chapter").append(opt);
  }
  selectFromHash();
});
