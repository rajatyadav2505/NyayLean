/* Compare exported path outcomes against direct evaluation of each source rule. */
"use strict";
const assert = require("node:assert/strict");
const { pathStatus, submissionStatus, missingFactSets } = require("../web/argument-status.js");
const ruleset = require("../data/arguments/rules.json");
const paths = require("../web/paths.json");
const conjunctions = require("../web/combinations.json");
const states = ["no", "unknown", "yes"];
const ratings = ["contradicted", "unknown", "supported"];

function evaluate(expr, assignment) {
  if (expr.fact) return assignment[expr.fact];
  if (expr.use) return evaluate(ruleset.rules[expr.use].expr, assignment);
  if (expr.all) return Math.min(...expr.all.map(child => evaluate(child, assignment)));
  if (expr.any) return Math.max(...expr.any.map(child => evaluate(child, assignment)));
  throw Error("Unknown rule expression");
}

let checked = 0;
let jointChecks = 0;
// Keep incomparable routes even when one is longer. Repeated premises, duplicate
// routes, and strict supersets must not expand the facts to establish.
assert.deepEqual(missingFactSets([
  ["f:a", "f:a", "r:test"], ["f:a"], ["f:a", "f:b"], ["f:b", "f:c"]
], () => "unknown"), [["a"], ["b", "c"]]);
for (const [topicId, topic] of Object.entries(ruleset.topics)) {
  const facts = Object.keys(topic.facts);
  const rules = Object.entries(ruleset.rules).filter(([, rule]) => rule.topic === topicId);
  for (let i = 0; i < 3 ** facts.length; i++) {
    const assignment = Object.fromEntries(facts.map((key, j) => [key, Math.floor(i / (3 ** j)) % 3]));
    const readFact = key => states[assignment[key]];
    const individual = new Map();
    for (const [id, rule] of rules) {
      const result = submissionStatus(paths[id].map(path => pathStatus(path, readFact)));
      assert.equal(result, ratings[evaluate(rule.expr, assignment)], id + " under " + JSON.stringify(assignment));
      const alternatives = missingFactSets(paths[id], readFact);
      const expected = [];
      const unknown = facts.filter(key => readFact(key) === "unknown");
      // Independent oracle: try every subset of unknowns against the source
      // expression, then retain only inclusion-minimal successful subsets.
      for (let mask = 0; mask < 2 ** unknown.length; mask++) {
        if (expected.some(smaller => (mask & smaller) === smaller)) continue;
        const trial = { ...assignment };
        for (let k = 0; k < unknown.length; k++) {
          if (mask & (1 << k)) trial[unknown[k]] = 2;
        }
        if (evaluate(rule.expr, trial) === 2) expected.push(mask);
      }
      const keys = sets => sets.map(group => JSON.stringify([...group].sort())).sort();
      assert.deepEqual(keys(alternatives),
        keys(expected.map(mask => unknown.filter((_, k) => mask & (1 << k)))),
        id + " missing facts under " + JSON.stringify(assignment));
      individual.set(id, result);
      checked++;
    }
    for (const group of conjunctions[topicId] || []) {
      const direct = Math.min(...group.grounds.map(id => ratings.indexOf(individual.get(id))));
      const joint = submissionStatus(group.routes.map(route => pathStatus(route.flat(), readFact)));
      assert.equal(joint, ratings[direct], JSON.stringify([group.grounds, assignment]));
      jointChecks++;
    }
  }
}
console.log(checked + " rule/assignment pairs agree on status and minimal missing facts");
console.log(jointChecks + " conjunction/assignment pairs agree");
