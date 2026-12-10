import Lean
import NyayLean.Reasoning

open Lean NyayLean.Reasoning

def main : IO Unit := do
  let masks := List.range 256
  let rows := masks.map fun premises =>
    String.ofList (masks.map fun conclusion => certificate premises conclusion)
  let tables := ([false, true] : List Bool).flatMap fun p =>
    [false, true].map fun q => Json.mkObj [
      ("not", toJson (!p)), ("and", toJson (p && q)), ("or", toJson (p || q)),
      ("implies", toJson (!p || q))]
  let worlds := (List.range 8).map fun i => [i.testBit 0, i.testBit 1, i.testBit 2]
  IO.println (Json.mkObj [("worlds", toJson worlds), ("operations", toJson tables),
    ("certificates", toJson rows)]).compress
