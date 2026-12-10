"use strict";

// The grammar limits user text to three proposition names and four logical operators.
function parseFormula(source) {
  const clean = source.replace(/\s+/g, "").toUpperCase();
  if (!clean || clean.length > 300) throw Error("Enter a formula of 1–300 characters.");
  const tokens = clean.match(/->|[PQR!&|()]/g) || [];
  if (tokens.join("") !== clean) throw Error("Use only P, Q, R and the listed operators.");
  let at = 0;
  function unary() {
    const token = tokens[at++];
    if (token === "!") return ["not", unary()];
    if (token === "(") {
      const inner = implies();
      if (tokens[at++] !== ")") throw Error("A closing parenthesis is missing.");
      return inner;
    }
    if (["P", "Q", "R"].includes(token)) return token;
    throw Error("A proposition is missing or an operator is misplaced.");
  }
  function binary(next, symbol, op) {
    let left = next();
    while (tokens[at] === symbol) { at++; left = [op, left, next()]; }
    return left;
  }
  const and = () => binary(unary, "&", "and");
  const or = () => binary(and, "|", "or");
  function implies() {
    const left = or();
    if (tokens[at] !== "->") return left;
    at++;
    return ["implies", left, implies()];
  }
  const tree = implies();
  if (at !== tokens.length) throw Error("Check the parentheses and operators.");
  return tree;
}

function evaluate(tree, world, operations) {
  if (typeof tree === "string") return world["PQR".indexOf(tree)];
  const [op, left, right] = tree;
  const p = evaluate(left, world, operations);
  const q = right ? evaluate(right, world, operations) : false;
  return operations[2 * Number(p) + Number(q)][op];
}

function audit(data, premiseText, conclusionText) {
  const premises = premiseText.split(/\r?\n/).filter(s => s.trim()).map(parseFormula);
  if (!premises.length) throw Error("Add at least one premise.");
  const conclusion = parseFormula(conclusionText);
  let pMask = 0, cMask = 0;
  for (const [i, world] of data.worlds.entries()) {
    if (premises.every(p => evaluate(p, world, data.operations))) pMask |= 1 << i;
    if (evaluate(conclusion, world, data.operations)) cMask |= 1 << i;
  }
  return data.certificates[pMask][cMask];
}

function start() {
  const get = id => document.getElementById(id);
  let data;
  function report(title, explanation, world) {
    const h = document.createElement("h2"); h.textContent = title;
    const p = document.createElement("p"); p.textContent = explanation;
    const el = get("verdict"); el.replaceChildren(h, p);
    if (world) {
      const list = document.createElement("ul");
      for (const [i, letter] of [..."PQR"].entries()) {
        const item = document.createElement("li");
        const name = get(letter.toLowerCase() + "-label").value.trim() || letter;
        item.textContent = letter + " · " + name + " — " + (world[i] ? "true" : "false");
        list.append(item);
      }
      el.append(list);
    }
  }
  function run() {
    try {
      const value = audit(data, get("premises").value, get("conclusion").value);
      if (value === "I") report("The premises are inconsistent", "No assignment makes every premise true. Recheck the definitions and whether all premises apply at the same time.");
      else if (value === "E") report("The conclusion follows", "At least one assignment satisfies all premises. In every such assignment the conclusion is true.");
      else report("A counterexample exists", "Under this assignment every premise holds and the conclusion is false.", data.worlds[Number(value)]);
    } catch (error) { report("Check the formula", error.message); }
  }
  get("logic-form").addEventListener("submit", event => { event.preventDefault(); if (data) run(); });
  get("example").addEventListener("change", () => {
    const samples = {valid:["P -> Q\nP", "Q"], converse:["P -> Q\nQ", "P"], clash:["P\n!P", "Q"]};
    [get("premises").value, get("conclusion").value] = samples[get("example").value];
    if (data) run();
  });
  fetch("./reasoning.json").then(r => { if (!r.ok) throw Error(); return r.json(); }).then(d => {
    if (d.worlds.length !== 8 || d.operations.length !== 4 || d.certificates.length !== 256 ||
        d.certificates.some(row => !/^[EI0-7]{256}$/.test(row))) throw Error();
    data = d; get("check").disabled = false; run();
  }).catch(() => report("Certificates unavailable", "Reload the page to retrieve the Lean export."));
}

if (typeof module !== "undefined") module.exports = {parseFormula, evaluate, audit};
if (typeof document !== "undefined") start();
