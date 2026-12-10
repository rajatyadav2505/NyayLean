import Std

/-! An audit of a propositional reconstruction of one argument.
Each row represents one of the eight valuations of three propositions.
A counterexample is a valuation, independently of whether it describes the legal record. -/
namespace NyayLean.Reasoning

inductive Verdict where
  | inconsistent
  | entails
  | counterexample (world : Nat)
  deriving DecidableEq, Repr

def contrary (premises conclusion : Nat) (world : Nat) : Bool :=
  premises.testBit world && !conclusion.testBit world

def verdict (premises conclusion : Nat) : Verdict :=
  if premises % 256 = 0 then .inconsistent
  else match (List.range 8).find? (contrary premises conclusion) with
    | some world => .counterexample world
    | none => .entails

theorem counterexample_sound {p c w : Nat} (h : verdict p c = .counterexample w) :
    w < 8 ∧ p.testBit w = true ∧ c.testBit w = false := by
  by_cases empty : p % 256 = 0
  · simp [verdict, empty] at h
  · cases hw : (List.range 8).find? (contrary p c) with
    | none => simp [verdict, empty, hw] at h
    | some found =>
      have same : found = w := by simpa [verdict, empty, hw] using h
      subst w
      have mem := List.mem_of_find?_eq_some hw
      have test := List.find?_some (p := contrary p c) hw
      exact ⟨List.mem_range.mp mem, by simpa [contrary] using test⟩

theorem entails_sound {p c : Nat} (h : verdict p c = .entails) {w : Nat}
    (inside : w < 8) (premisesHold : p.testBit w = true) : c.testBit w = true := by
  by_cases empty : p % 256 = 0
  · simp [verdict, empty] at h
  · cases hw : (List.range 8).find? (contrary p c) with
    | some found => simp [verdict, empty, hw] at h
    | none =>
      have excluded := List.find?_eq_none.mp hw w (List.mem_range.mpr inside)
      cases hc : c.testBit w
      · exact False.elim (excluded (by simp [contrary, premisesHold, hc]))
      · rfl

/-- The exported alphabet encodes the verdict and its first countermodel. -/
def certificate (premises conclusion : Nat) : Char :=
  match verdict premises conclusion with
  | .entails => 'E'
  | .inconsistent => 'I'
  | .counterexample w => Char.ofNat ('0'.toNat + w)

example : verdict 0 255 = .inconsistent := by decide
example : verdict 192 204 = .entails := by decide
example : verdict 204 170 = .counterexample 2 := by decide

end NyayLean.Reasoning
