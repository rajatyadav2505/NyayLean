const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
const {createHash} = require("node:crypto");
const {states, label, filter, getState, getJoined, getDirect, actReceipt, joinCourt, readTSV} = require("../web/national.receipts.js");
const root = path.join(__dirname, "..");
const read = name => fs.readFileSync(path.join(root, name), "utf8");
const json = name => JSON.parse(read(name));
const jsonl = name => read(name).trimEnd().split("\n").map(JSON.parse);
const state = getState(json("web/national.state.json"));
const all = jsonl("data/india_code/state_acts.jsonl");
const observed = all.map(row => actReceipt(row, {state}));
assert.equal(observed.filter(item => item.status !== "not_selected").length, state.summary.selected);
assert.equal(observed.filter(item => item.pdfs?.length).length, state.summary.with_pdf);
assert.equal(state.summary.with_pdf, 34);
assert.equal(observed.filter(item => filter(item, "has_pdf")).length, 34);
assert.equal(observed.filter(item => filter(item, "partial")).length, 1);
assert.equal(observed.filter(item => filter(item, "no_pdf")).length, 15);
assert.equal(observed.filter(item => item.status === "listing_error").length, 0);
assert.equal(label({basis:"listed",verified:true,status:"none"}), "Verified PDF captured · No current listed attachment matched");
for (const status of ["complete", "partial", "none", "empty_source_listing", "not_selected"]) {
  assert(observed.some(item => item.status === status), status);
}
const selected = all.find(row => state.records.has(row.id));
assert.equal(actReceipt({...selected, jurisdiction: "different jurisdiction"}, {state}).status, "not_selected");
assert.equal(actReceipt({...selected, id: "same title, other ID"}, {state}).status, "not_selected");
assert.equal(actReceipt(selected, {}).status, "unavailable");
const artifacts = new Map();
for (const row of state.records.values()) for (const pdf of row.pdfs) {
  assert.match(pdf.url, /^https:\/\/indiacode\.gov\.in\//);
  assert.match(pdf.sha256, /^[a-f0-9]{64}$/);
  const match = pdf.artifact_url.match(/\/actions\/runs\/(\d+)\/artifacts\/(\d+)$/);
  assert(match && pdf.receipt_url.includes("/" + match[1] + "-"));
  assert.match(pdf.receipt_url, /\/(outcomes|original-receipts)\.jsonl#L[1-9]\d*$/);
  artifacts.set(match[2], (artifacts.get(match[2]) || 0) + 1);
}
assert.deepEqual(Object.fromEntries(artifacts), {"16385782726":8, "16387092086":8, "16387088430":16, "16387983344":5});
assert.equal(state.summary.pdf_objects, [...artifacts.values()].reduce((a,b) => a+b, 0));
const id = "000de0a3-39ce-4e18-85f0-0c51b4bdab5d", row = {jurisdiction: "Central", id};
const doc = {url:"https://indiacode.gov.in/one.pdf", sha256:"a".repeat(64), verification:"publisher_checksum"};
const direct = {records:new Map([[id,{runs:{baseline:{outcome:"partial", attachments:[doc]},
  recovery:{outcome:"downloaded", attachments:[doc]}}}]]), url:"https://example.org/receipts"};
assert.equal(actReceipt(row, {direct}).status, "complete");
assert.equal(actReceipt(row, {direct}).pdfs.length, 1);
const joined = {records:new Map([[id,{listing_coverage:"partial", verified_runs:"1,2", listed_attachments:"3",
  matched_listed_attachments:"2", publisher_originals_verified:"1"}]]), url:"./receipt.json"};
assert.deepEqual([actReceipt(row,{direct,joined}).matched,actReceipt(row,{direct,joined}).status],["2","partial"]);
assert.equal(readTSV('india_code_item_id\tlisting_coverage\ttitle\r\n123\tpartial\t"An ""Act""\nTitle"\r\n')[0].title, 'An "Act"\nTitle');
const court = json("data/sci/receipts/coverage.json"), docs = jsonl("data/sci/receipts/documents.jsonl");
const cases = ["landmarks","latest_orders","latest_judgments"].map(name=>jsonl("data/sci/"+name+".jsonl"));
const judgments = joinCourt(court,docs,cases);
assert.equal(judgments.length,court.verified_records);
assert(judgments.every(row => row.title && row.source.startsWith("https://") && row.listing.startsWith("https://")));
assert.throws(() => joinCourt(court,[...docs.slice(1),docs[1]],cases), /identity/);
const tsv = "india_code_item_id\tlisting_coverage\tverified_runs\n"+id+"\tcomplete\t1\n";
const hash = s => createHash("sha256").update(s).digest("hex");
async function checkFetch() {
  global.lines = s=>s.trimEnd().split("\n").map(JSON.parse);
  let source = tsv;
  global.fetch = async () => new Response(source);
  global.load = async () => ({joined_acts_sha256:hash(tsv),coverage:{unique_acts_with_verified_pdf:1,inventory_acts:1}});
  assert.equal((await getJoined()).records.get(id).listing_coverage, "complete");
  source += "\n";
  await assert.rejects(getJoined, /checksum differs/);
  global.load = async () => ({receipt_sha256:"../unexpected", coverage:"bad",outcomes:"bad"});
  await assert.rejects(getDirect, /pointer/);
  if (fs.existsSync(path.join(root, "data/act_texts/runs/joined-acts.tsv"))) {
    const prefix = "data/act_texts/runs/";
    source = read(prefix+"joined-acts.tsv");
    global.load = async () => json(prefix+"joined-coverage.json");
    const real = await getJoined();
    for (const record of real.records.values()) assert(Object.hasOwn(states, record.listing_coverage));
    assert.equal(real.records.size, jsonl("data/india_code/central_acts.jsonl").length);
  }
  console.log("National receipts: selected and outside-collection Acts, local and direct registers, judicial sources, checksums and provenance passed.");
}
checkFetch().catch(error => {console.error(error); process.exitCode=1;});
