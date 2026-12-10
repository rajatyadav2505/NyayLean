import NyayLean.Combinations
import NyayLean.Generated.ArgumentRules

open Lean NyayLean.Arguments NyayLean.Combinations

private def tokenText : Token → String
  | .fact id => "f:" ++ id
  | .rule id => "r:" ++ id

private def groupJson (groundGroup : List (String × NyayLean.Arguments.Expr)) : Json :=
  let routes := jointRoutes (groundGroup.map Prod.snd)
  Json.mkObj [
    ("grounds", toJson (groundGroup.map Prod.fst)),
    ("routes", toJson (routes.map (fun route => route.map (fun path => path.map tokenText))))
  ]

private def exportTopics (data : Json) : Except String Json := do
  let definitions ← data.getObjVal? "rules"
  let mut direct : List (String × (String × NyayLean.Arguments.Expr)) := []
  for (id, e) in rulebook do
    let rule ← definitions.getObjVal? id
    let kind ← (← rule.getObjVal? "kind").getStr?
    if kind == "Direct application" then
      let topic ← (← rule.getObjVal? "topic").getStr?
      direct := direct ++ [(topic, (id, e))]
  let topics := (direct.map Prod.fst).eraseDups
  let result := topics.map fun topic =>
    let byTopic := (direct.filter (fun row => row.1 == topic)).map Prod.snd
    (topic, toJson ((groups byTopic).map groupJson))
  return Json.mkObj result

def main : IO Unit := do
  let source ← IO.FS.readFile "data/arguments/rules.json"
  match Json.parse source >>= exportTopics with
  | .ok result => IO.println result.compress
  | .error message => throw (IO.userError message)
