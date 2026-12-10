import NyayLean.Generated.ArgumentRules
import NyayLean.Judgments
import NyayLean.Statutes

/-! Bridges between the explorer's argument vocabulary and selected legal models.
Other source annotations in the rulebook are human interpretations. -/
namespace NyayLean.Arguments
open NyayLean.Judgments NyayLean.Statutes

/-- A concrete earlier record can support both disclosure and consideration.
The amount remains a matter for the later court. -/
theorem maintenance_award_bridge (p : Rajnesh.PriorProceeding) (earlier : List Rajnesh.PriorProceeding)
    (amount : Nat) (hp : p ∈ earlier) (ha : p.award = some amount) :
    Rajnesh.RequiredStep.discloseProceeding p.proceedingId ∈ Rajnesh.stepsInLaterClaim earlier ∧
    Rajnesh.RequiredStep.considerAdjustment p.proceedingId amount ∈ Rajnesh.stepsFor p :=
  ⟨Rajnesh.each_prior_proceeding_is_disclosable p earlier hp,
   Rajnesh.each_prior_award_requires_consideration p amount ha⟩

/-- Pending status must refer to this matter. This bridge only covers the named kinds. -/
theorem parallel_savings_bridge (k : ProceedingKind) (hk : k ≠ .otherProceeding) :
    crpcSaving k (some true) = .saved ∧ evidenceActSaving k (some true) = .saved := by
  rw [savingsAgreeOnNamedKinds k (some true) hk]
  exact ⟨rfl, rfl⟩

/-- The browser's conjunctive request requires both underlying submissions. -/
theorem joint_request_iff (g : String → Prop) :
    holds g rule_twoDirections ↔ holds g rule_adjust ∧ holds g rule_production := Iff.rfl

end NyayLean.Arguments
