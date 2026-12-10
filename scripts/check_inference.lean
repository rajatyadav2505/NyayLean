import Lean
import NyayLean.Reasoning

open Lean NyayLean.Reasoning

/-! Read a finite, caller-declared propositional reconstruction as JSON data.
Each block reuses the eight-world verdict from NyayLean.Reasoning. The final
block masks nonexistent valuations when fewer than three atoms are declared. -/

private inductive Formula where
  | atom (index : Nat)
  | neg (p : Formula)
  | conj (p q : Formula)
  | disj (p q : Formula)
  | impl (p q : Formula)

private def evalFormula (world : Nat) : Formula → Bool
  | .atom i => world.testBit i
  | .neg p => !(evalFormula world p)
  | .conj p q => evalFormula world p && evalFormula world q
  | .disj p q => evalFormula world p || evalFormula world q
  | .impl p q => !(evalFormula world p) || evalFormula world q

private def countNodes : Formula → Nat
  | .atom _ => 1
  | .neg p => countNodes p + 1
  | .conj p q | .disj p q | .impl p q => countNodes p + countNodes q + 1

private def parseFormula (atoms : List String) : Nat → Json → Except String Formula
  | 0, _ => throw "Formula exceeds depth 32"
  | fuel + 1, value => do
    let obj ← value.getObj?
    let fields := RBNode.fold (fun xs key v => (key, v) :: xs) ([] : List (String × Json)) obj
    match fields with
    | [("atom", label)] =>
      let id ← label.getStr?
      if !atoms.contains id then throw "Undeclared atom"
      return .atom (atoms.idxOf id)
    | [("not", p)] => return .neg (← parseFormula atoms fuel p)
    | [(op, args)] =>
      let args ← args.getArr?
      match args.toList with
      | [p, q] =>
        let left ← parseFormula atoms fuel p
        let right ← parseFormula atoms fuel q
        match op with
        | "and" => return .conj left right
        | "or" => return .disj left right
        | "implies" => return .impl left right
        | _ => throw "Unknown operator"
      | _ => throw "Binary operator needs two operands"
    | _ => throw "Formula needs one operator"

private def audit (atoms : List String) (premises : List Formula) (conclusion : Formula) : Verdict := Id.run do
  let count := 2 ^ atoms.length
  let mut consistent := false
  for block in List.range ((count + 7) / 8) do
    let base := 8 * block
    let mut pMask := 0
    let mut cMask := 0
    for i in List.range (min 8 (count - base)) do
      let world := base + i
      if premises.all (fun p => evalFormula world p) then pMask := pMask + 2 ^ i
      if evalFormula world conclusion then cMask := cMask + 2 ^ i
    match verdict pMask cMask with
    | .inconsistent => pure ()
    | .entails => consistent := true
    | .counterexample i => return .counterexample (base + i)
  return if consistent then .entails else .inconsistent

private structure Input where
  atoms : List String
  premises : List Json
  conclusion : Json
  deriving FromJson

private def evaluateRequest (input : Input) : Except String Json := do
  let atoms := input.atoms
  if atoms.isEmpty || atoms.length > 10 || atoms.eraseDups != atoms || atoms.contains "" then
    throw "Declare 1 to 10 distinct nonempty atom identifiers"
  if input.premises.length > 32 then throw "Too many premises"
  let premises ← input.premises.mapM (parseFormula atoms 32)
  let conclusion ← parseFormula atoms 32 input.conclusion
  if (premises.map countNodes).sum + countNodes conclusion > 512 then throw "Too many formula nodes"
  let (status, witness) := match audit atoms premises conclusion with
    | .inconsistent => ("inconsistentPremises", Json.null)
    | .entails => ("valid", Json.null)
    | .counterexample w => ("counterexample", Json.mkObj (atoms.zipIdx.map fun (id, i) => (id, toJson (w.testBit i))))
  return Json.mkObj [("status", toJson status), ("counterexample", witness)]

def main : IO Unit := do
  let input ← (← IO.getStdin).getLine
  IO.println (← IO.ofExcept (Json.parse input >>= fromJson? >>= evaluateRequest)).compress
