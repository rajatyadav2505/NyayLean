"use strict";
const get = id => document.getElementById(id);
const book = {articles:[],edges:[],edition:{schedules:[]}};
let article = "20", limit = 12;
function elem(tag, value, cls) {
  const node = document.createElement(tag);
  if (value !== undefined) node.textContent = value;
  if (cls) node.className = cls;
  return node;
}
function ref(label, url) {
  const node = elem("a",label);
  if (url && /^https?:\/\//.test(url)) node.href=url;
  return node;
}
function section() {
  const ids=["articles","references","conflicts"];
  const [view, requested] = location.hash.slice(1).split("/");
  const active=ids.includes(view) ? view : "articles";
  ids.forEach(id => {get(id).hidden=id!==active;});
  document.querySelectorAll(".section-switch a").forEach(a=>{
    if (a.hash==="#"+active) a.setAttribute("aria-current","page"); else a.removeAttribute("aria-current");
  });
  if (active === "articles" && book.articles.length) {
    articles(view === "articles" ? requested : undefined);
  }
}
function articleLink(id, label) {
  const node = elem("a", label);
  node.href = "#articles/" + encodeURIComponent(id);
  return node;
}
function endpoint(label) {
  return label.startsWith("Art ")
    ? articleLink(label.slice(4), label)
    : document.createTextNode(label);
}
function edgeCard(e) {
  const block=elem("article",undefined,"cross-edge");
  const heading = elem("h3");
  heading.append(endpoint(e.source), " → ", endpoint(e.target));
  block.append(elem("small",e.kind),heading,elem("p",e.note),ref("Read authority ↗",e.url));
  return block;
}
function needle(s){return s.trim().toLowerCase().replace(/\barticle\s+/g,"art ");}
function edges() {
  const q=needle(get("edge-filter").value);
  const found=book.edges.filter(e=>needle([e.source,e.target,e.kind,e.note].join(" ")).includes(q));
  const list = get("edge-list");
  list.replaceChildren(elem("p",found.length+" indexed references","list-meta"));
  let shown=0;
  function appendPage(){
    const next=found.slice(shown,shown+30);
    for(const edge of next)list.append(edgeCard(edge));
    shown+=next.length;
    if(shown<found.length){
      const button=elem("button","Show more references","article-choice");
      button.onclick=()=>{button.remove();appendPage();};list.append(button);
    }
  }
  appendPage();
}
function matchingArticles() {
  const q=needle(get("article-search").value).replace(/^art\s+/,"");
  const part = get("part").value;
  const numbered = /^\d+[a-z-]*$/.test(q);
  return book.articles.filter(a => {
    if (part && part !== a.part) return false;
    if (numbered) return a.article.toLowerCase() === q;
    return !q || a.heading.toLowerCase().includes(q) || book.edges.some(e =>
      (e.target === "Art " + a.article || e.source === "Art " + a.article) &&
      needle(e.note + " " + e.source + " " + e.target).includes(q));
  });
}
function articles(requested) {
  let complete = matchingArticles();
  if (requested && !complete.slice(0, limit).some(a => a.article === requested)) {
    // A reference can point outside the current search or part.
    get("article-search").value = requested;
    get("part").value = "";
    complete = matchingArticles();
  }
  if (requested) article = requested;
  else if (!complete.some(a => a.article === article)) article = complete[0]?.article;
  get("article-count").textContent=complete.length+(complete.length === 1 ? " matching heading" : " matching headings");
  const options=complete.slice(0,limit).map(a=>{
    const link = articleLink(a.article, "Art "+a.article+" · "+a.heading);
    link.className = "article-choice";
    if (a.article === article) link.setAttribute("aria-current", "true");
    return link;
  });
  get("article-list").replaceChildren(...options);get("more-articles").hidden=complete.length<=limit;
  const selected=complete.find(a=>a.article===article);
  const detail=get("article-detail");detail.replaceChildren();
  if (!selected){detail.append(elem("p",requested ? "This article is not listed in the edition. Search by article or subject." : "No matching article."));return;}
  detail.append(elem("small","PART "+selected.part+" · "+selected.index_status),elem("h3","Article "+article),elem("p",selected.heading),
    ref("Open the printed contents entry ↗",book.edition.url+"#page="+selected.contents_pdf_page));
  if (selected.text_page) detail.append(elem("p"),ref("Read the article in the official text ↗",book.edition.url+"#page="+selected.text_page));
  const matches=book.edges.filter(e=>e.source==="Art "+article||e.target==="Art "+article);
  if (matches.length){detail.append(elem("h4","Related authorities"),...matches.map(edgeCard));}
}
async function load() {
  const response=await fetch("./constitution.json");if(!response.ok)throw Error("Constitution register unavailable.");
  Object.assign(book,await response.json());
  [...new Set(book.articles.map(a=>a.part))].forEach(p=>{const o=elem("option","Part "+p);o.value=p;get("part").append(o);});
  get("schedules").append(...book.edition.schedules.map(s=>elem("li",s)));
  ["article-search","part"].forEach(id=>get(id).addEventListener("input",()=>{
    if (location.hash.startsWith("#articles/")) history.replaceState(null, "", "#articles");
    limit=12;articles();
  }));
  get("more-articles").onclick=()=>{limit+=24;section();};
  get("edge-filter").oninput=edges;edges();section();
}
async function conflicts() {
  const r=await fetch("./conflicts.json");if(!r.ok)throw Error("Conflict checks unavailable.");
  const data=await r.json();
  get("conflict-list").replaceChildren(...data.map(f=>{
    const block=elem("article",undefined,"conflict-entry");
    block.append(elem("small",f.classification),elem("h3",f.title),elem("p",f.explanation),elem("p",f.witness));
    for(const a of f.authorities)block.append(ref(a.title+" ↗",a.url));
    const lean=elem("p");lean.append(elem("code",f.lean));block.append(lean);return block;
  }));
}
window.addEventListener("hashchange", () => {
  section();
  if (location.hash.startsWith("#articles/")) get("article-detail").focus();
});
section();
load().catch(e=>{get("article-count").textContent=e.message;get("edge-list").textContent=e.message;});
conflicts().catch(e=>{get("conflict-list").textContent=e.message;});
