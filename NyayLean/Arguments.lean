import Lean

/-! Positive, finite argument expressions. A rule node records an editorial legal
interpretation; the kernel checks consequences conditional on that interpretation.
Each alternative is retained, even if it reaches the same requested relief. -/
namespace NyayLean.Arguments

inductive Token where
  | fact (id : String)
  | rule (id : String)
  deriving Repr, BEq, DecidableEq

abbrev Path := List Token

inductive Expr where
  | fact (id : String)
  | via (ruleId : String) (premise : Expr)
  | either (a b : Expr)
  | both (a b : Expr)
  deriving Repr

def paths : Expr → List Path
  | .fact id => [[.fact id]]
  | .via id e => (paths e).map (fun p => p ++ [.rule id])
  | .either a b => paths a ++ paths b
  | .both a b => (paths a).flatMap (fun p => (paths b).map (fun q => p ++ q))

def holds (given : String → Prop) : Expr → Prop
  | .fact id => given id
  | .via _ e => holds given e
  | .either a b => holds given a ∨ holds given b
  | .both a b => holds given a ∧ holds given b

def tokenHolds (given : String → Prop) : Token → Prop
  | .fact id => given id
  | .rule _ => True

def valid (given : String → Prop) (p : Path) : Prop :=
  ∀ t ∈ p, tokenHolds given t

private theorem valid_append (g : String → Prop) (p q : Path) :
    valid g (p ++ q) ↔ valid g p ∧ valid g q := by
  simp [valid, List.mem_append, or_imp, forall_and]

/-- Exact enumeration for this finite expression language. A path exists under
the supplied facts iff the expression follows from them in the encoded rule set. -/
theorem supported_iff_enumerated (g : String → Prop) (e : Expr) :
    holds g e ↔ ∃ p ∈ paths e, valid g p := by
  induction e with
  | fact id => simp [holds, paths, valid, tokenHolds]
  | via id e ih =>
    change holds g e ↔ _
    rw [ih]
    constructor
    · rintro ⟨p, hp, hv⟩
      refine ⟨p ++ [.rule id], List.mem_map.mpr ⟨p, hp, rfl⟩, ?_⟩
      exact (valid_append g _ _).mpr ⟨hv, by simp [valid, tokenHolds]⟩
    · rintro ⟨q, hq, hv⟩
      obtain ⟨p, hp, rfl⟩ := List.mem_map.mp hq
      exact ⟨p, hp, ((valid_append g _ _).mp hv).1⟩
  | either a b ia ib =>
    rw [holds, ia, ib]
    constructor
    · rintro (⟨p, hp, hv⟩ | ⟨p, hp, hv⟩)
      · exact ⟨p, List.mem_append_left _ hp, hv⟩
      · exact ⟨p, List.mem_append_right _ hp, hv⟩
    · rintro ⟨p, hp, hv⟩
      rcases List.mem_append.mp hp with h | h
      · exact Or.inl ⟨p, h, hv⟩
      · exact Or.inr ⟨p, h, hv⟩
  | both a b ia ib =>
    rw [holds, ia, ib]
    constructor
    · rintro ⟨⟨p, hp, vp⟩, ⟨q, hq, vq⟩⟩
      exact ⟨p ++ q, List.mem_flatMap.mpr ⟨p, hp, List.mem_map.mpr ⟨q, hq, rfl⟩⟩,
        (valid_append g p q).mpr ⟨vp, vq⟩⟩
    · rintro ⟨r, hr, vr⟩
      obtain ⟨p, hp, h⟩ := List.mem_flatMap.mp hr
      obtain ⟨q, hq, rfl⟩ := List.mem_map.mp h
      exact ⟨⟨p, hp, ((valid_append g p q).mp vr).1⟩,
        ⟨q, hq, ((valid_append g p q).mp vr).2⟩⟩

end NyayLean.Arguments
