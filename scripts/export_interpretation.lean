import NyayLean.Interpretation

def main : IO Unit := do
  let output := Lean.Json.mkObj [("reviews", Lean.toJson NyayLean.Interpretation.reviews)]
  IO.println output.compress
