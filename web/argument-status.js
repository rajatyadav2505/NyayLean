"use strict";

function pathStatus(path, readFact) {
  const facts = path.filter(step => step.startsWith("f:")).map(step => readFact(step.slice(2)));
  if (facts.includes("no")) return "contradicted";
  return facts.includes("unknown") ? "unknown" : "supported";
}

function submissionStatus(paths) {
  if (paths.includes("supported")) return "supported";
  if (!paths.length || paths.includes("unknown")) return "unknown";
  return "contradicted";
}

// Each result is one sufficient set of unknown facts under the current answers.
// Empty alternatives mean all paths conflict. An empty set means a path already holds.
function missingFactSets(paths, readFact) {
  const candidates = [];
  for (const path of paths) {
    const required = new Set();
    let possible = true;
    for (const step of path) {
      if (!step.startsWith("f:")) continue;
      const fact = step.slice(2);
      const value = readFact(fact);
      if (value === "no") {
        possible = false;
        break;
      }
      if (value !== "yes") required.add(fact);
    }
    if (possible) candidates.push(required);
  }

  // Shorter sets come first so a set already retained can subsume a later one.
  candidates.sort((a, b) => a.size - b.size);
  const minimal = [];
  for (const candidate of candidates) {
    if (!minimal.some(set => set.every(fact => candidate.has(fact)))) {
      minimal.push([...candidate]);
    }
  }
  return minimal;
}

if (typeof module === "object" && module.exports) module.exports = { pathStatus, submissionStatus, missingFactSets };
