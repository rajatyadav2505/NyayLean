import NyayLean.Generated.ArgumentRules

open Lean NyayLean.Arguments

private def asString : Token → String
  | .fact id => "f:" ++ id
  | .rule id => "r:" ++ id

def main : IO Unit := do
  let rows := rulebook.map fun (id, expr) =>
    (id, toJson ((paths expr).map (fun p => p.map asString)))
  IO.println (Json.mkObj rows).compress
