import NyayLean.Arguments

/-! Combine any finite list of encoded grounds under one factual assignment.
A joint route retains one complete derivation per selected ground. -/
namespace NyayLean.Combinations

open NyayLean.Arguments

/-- All ordered selections, preserving each ground's position in the source register. -/
def selections {α : Type} : List α → List (List α)
  | [] => [[]]
  | x :: xs =>
    let rest := selections xs
    rest ++ rest.map (fun ys => x :: ys)

def groups {α : Type} (xs : List α) : List (List α) :=
  (selections xs).filter (fun selected => decide (2 ≤ selected.length))

/-- Cartesian product over the existing alternative paths for each ground. -/
def jointRoutes : List Expr → List (List Path)
  | [] => [[]]
  | e :: es => (paths e).flatMap (fun p => (jointRoutes es).map (fun ps => p :: ps))

/-- The selected grounds all follow under exactly the factual assignments
supporting at least one complete joint route. This concerns the modeled
premises; any requirements for presenting relief together must be modeled separately. -/
theorem all_hold_iff_joint_route (g : String → Prop) (es : List Expr) :
    (∀ e ∈ es, holds g e) ↔ ∃ ps ∈ jointRoutes es, ∀ p ∈ ps, valid g p := by
  induction es with
  | nil => simp [jointRoutes]
  | cons e es ih =>
    constructor
    · intro h
      obtain ⟨p, hp, vp⟩ := (supported_iff_enumerated g e).mp (h e (by simp))
      have ht : ∀ d ∈ es, holds g d := fun d hd => h d (List.mem_cons_of_mem _ hd)
      obtain ⟨ps, hps, vps⟩ := ih.mp ht
      refine ⟨p :: ps,
        List.mem_flatMap.mpr ⟨p, hp, List.mem_map.mpr ⟨ps, hps, rfl⟩⟩, ?_⟩
      intro q hq
      rcases List.mem_cons.mp hq with hqp | hqt
      · subst q
        exact vp
      · exact vps q hqt
    · rintro ⟨qs, hqs, vqs⟩
      obtain ⟨p, hp, hpmap⟩ := List.mem_flatMap.mp hqs
      obtain ⟨ps, hps, rfl⟩ := List.mem_map.mp hpmap
      have hv : ∀ q ∈ ps, valid g q := fun q hq => vqs q (List.mem_cons_of_mem _ hq)
      intro d hd
      rcases List.mem_cons.mp hd with hde | hdt
      · subst d
        exact (supported_iff_enumerated g e).mpr ⟨p, hp, vqs p (by simp)⟩
      · exact (ih.mpr ⟨ps, hps, hv⟩) d hdt

end NyayLean.Combinations
