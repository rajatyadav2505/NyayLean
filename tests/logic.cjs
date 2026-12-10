const assert = require("node:assert/strict");
const {readFileSync} = require("node:fs");
const {audit, parseFormula} = require("../web/logic.js");
const model = JSON.parse(readFileSync(process.argv[2], "utf8"));
assert.equal(audit(model, "P -> Q\nP", "Q"), "E");
assert.equal(audit(model, "P -> Q\nQ", "P"), "2");
assert.equal(audit(model, "P\n!P", "Q"), "I");
assert.equal(audit(model, "(P | Q) & !R\n!P", "Q"), "E");
assert.equal(audit(model, "P -> Q -> R\nP\nQ", "R"), "E");
assert.equal(audit(model, "P", "P | R"), "E");
for (const input of ["P Q", "P*", "(R", "P ->", ""]) assert.throws(() => parseFormula(input));
for (let p = 0; p < 256; p++) {
  for (let c = 0; c < 256; c++) {
    const answer = model.certificates[p][c];
    if (p === 0) assert.equal(answer, "I");
    else if ((p & ~c) === 0) assert.equal(answer, "E");
    else {
      assert.match(answer, /^[0-7]$/);
      assert.ok((p & ~c) & (1 << Number(answer)));
    }
  }
}
console.log("All 65,536 premise and conclusion masks checked against the Lean certificates");
