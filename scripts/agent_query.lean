import Lean
import NyayLean.Generated.ArgumentRules
import NyayLean.Combinations

open Lean NyayLean.Arguments NyayLean.Combinations

/-! The Python adapter validates external IDs and sends this compact internal
request on one line. Lean independently recomputes paths, joint routes and each
route's tri-state factual gaps. A false premise blocks this particular route. -/
private structure Query where
  knownTrue : List String
  knownFalse : List String
  selected : List String
  direct : List String
  deriving FromJson

private def encode : Token → String
  | .fact id => "f:" ++ id
  | .rule id => "r:" ++ id

private def assess (q : Query) (route : List Token) (output : Json) : Json :=
  let facts := (route.filterMap (fun t => match t with
    | .fact id => some id
    | .rule _ => none)).eraseDups
  let missing := facts.filter (fun id => !q.knownTrue.contains id && !q.knownFalse.contains id)
  let denied := facts.filter q.knownFalse.contains
  let status := if !denied.isEmpty then "contradicted" else if !missing.isEmpty then "conditional" else "supported"
  Json.mkObj [("tokens", output), ("unknown", toJson missing), ("contradicted", toJson denied), ("status", toJson status)]

private def individual (q : Query) (entry : String × NyayLean.Arguments.Expr) : String × Json :=
  (entry.1, toJson ((paths entry.2).map fun path => assess q path (toJson (path.map encode))))

private def combined (q : Query) (entries : List (String × NyayLean.Arguments.Expr)) : Json :=
  let routes := (jointRoutes (entries.map Prod.snd)).map fun ps =>
    assess q ps.flatten (toJson (ps.map (fun path => path.map encode)))
  Json.mkObj [("grounds", toJson (entries.map Prod.fst)), ("paths", toJson routes)]

def main : IO Unit := do
  let line ← (← IO.getStdin).getLine
  let q : Query ← IO.ofExcept (Json.parse line >>= fromJson?)
  let selected := rulebook.filter (fun pair => q.selected.contains pair.1)
  let direct := selected.filter (fun pair => q.direct.contains pair.1)
  let output := Json.mkObj [
    ("rules", Json.mkObj (selected.map (individual q))),
    ("joints", toJson ((groups direct).map (combined q)))]
  IO.println output.compress
