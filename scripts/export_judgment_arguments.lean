import NyayLean.JudgmentAudit

open NyayLean.JudgmentAudit

def main : IO Unit := do
  let source ← IO.FS.readFile "data/interpretation/reviews.json"
  let json ← IO.ofExcept (Lean.Json.parse source)
  let register : Register ← IO.ofExcept (Lean.fromJson? json)
  IO.ofExcept (validate register)
  let rows := register.findings.map fun finding => (finding.id, Lean.toJson (assess finding))
  IO.println (Lean.Json.mkObj rows).compress
