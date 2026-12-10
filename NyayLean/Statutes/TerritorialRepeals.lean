import Std

/-! # Territorial repeal, savings and phased commencement

Primary texts and physical page locators appear under “Territorial repeal and
commencement evidence” in `data/statute_examples_repeals.md`. Each conclusion
concerns the specified enactment and provision. Other enactments can independently
change the same right or the operation of the earlier Act.
-/
namespace NyayLean.Statutes.TerritorialRepeals

inductive Territory where
  | uttarPradesh | uttarakhand | maharashtra | elsewhere
  deriving DecidableEq, Repr

inductive FormerAct where
  | bengalIndigoContracts1836 | cityOfBombayMunicipalSupplementary1888
  deriving DecidableEq, Repr

inductive TerritorialEffect where
  | repealByThisAct | continuanceUnaffected | outsideReviewedScope | beforeCommencement
  deriving DecidableEq, Repr

/-- Effects of UP Revenue Code §230(1), (2)(a), First Schedule A/5 and
Maharashtra Repealing Act §2, Schedule 3. The caller establishes commencement
at the relevant time and place. In particular, `continuanceUnaffected` preserves
whatever legal position otherwise obtains in Uttarakhand. -/
def territorialEffect (act : FormerAct) (place : Territory) (commenced : Bool) :
    TerritorialEffect :=
  if !commenced then .beforeCommencement else
    match act, place with
    | .bengalIndigoContracts1836, .uttarPradesh
    | .cityOfBombayMunicipalSupplementary1888, .maharashtra => .repealByThisAct
    | .bengalIndigoContracts1836, .uttarakhand => .continuanceUnaffected
    | _, _ => .outsideReviewedScope

theorem territorial_repeal_iff (a : FormerAct) (p : Territory) (started : Bool) :
    territorialEffect a p started = .repealByThisAct ↔
      started = true ∧
        ((a = .bengalIndigoContracts1836 ∧ p = .uttarPradesh) ∨
         (a = .cityOfBombayMunicipalSupplementary1888 ∧ p = .maharashtra)) := by
  cases a <;> cases p <;> cases started <;> decide

/-- Section 230 falls in the second tranche commencing 11 February 2016.
The input must be a valid Gregorian civil date encoded YYYYMMDD. -/
def indigoEffectOn (day : Nat) (place : Territory) : TerritorialEffect :=
  territorialEffect .bengalIndigoContracts1836 place (decide (20160211 ≤ day))

theorem indigo_repeal_leaves_uttarakhand_continuance_untouched (day : Nat) (h : 20160211 ≤ day) :
    indigoEffectOn day .uttarPradesh = .repealByThisAct ∧
    indigoEffectOn day .uttarakhand = .continuanceUnaffected := by
  simp [indigoEffectOn, h, territorialEffect]

inductive Matter where
  | accruedRight | incurredLiability | remedyForAccruedRight | incorporatingStatute
  | survivingCustom | proposedNewRight
  deriving DecidableEq, Repr

/-- Selected matters preserved by Maharashtra §3 and UP §230(2)(c)–(e).
The right must already have accrued, the liability already arisen, the remedy
concern that earlier right, or the custom already exist. -/
def selectedSaving (a : FormerAct) (p : Territory) (started : Bool) (m : Matter) : Bool :=
  decide (territorialEffect a p started = .repealByThisAct) && decide (m ≠ .proposedNewRight)

theorem repeal_preserves_accrued_right (a : FormerAct) (p : Territory) (started : Bool)
    (h : territorialEffect a p started = .repealByThisAct) :
    selectedSaving a p started .accruedRight = true ∧
    selectedSaving a p started .remedyForAccruedRight = true ∧
    selectedSaving a p started .proposedNewRight = false := by
  simp [selectedSaving, h]

inductive TelecomNotice where
  | jun2024 | jul2024 | jun2026 | aug2026
  deriving DecidableEq, Repr

inductive TelecomUnit where
  | wholeSection (n : Nat)
  | subsection (sectionNumber paragraph : Nat)
  | section59ClauseB
  deriving DecidableEq, Repr

/-- What each of four specified Gazette notifications commenced. Partial
provisions are queried separately, e.g. `subsection 3 7` and `section59ClauseB`. -/
def commencedBy : TelecomNotice → TelecomUnit → Bool
  | .jun2024, .wholeSection n =>
    decide (n = 1 ∨ n = 2 ∨ (10 ≤ n ∧ n ≤ 30) ∨ (42 ≤ n ∧ n ≤ 44) ∨
      n = 46 ∨ n = 47 ∨ (50 ≤ n ∧ n ≤ 58) ∨ n = 61 ∨ n = 62)
  | .jul2024, .wholeSection n => decide ((6 ≤ n ∧ n ≤ 8) ∨ n = 48)
  | .jul2024, .section59ClauseB => true
  | .jun2026, .subsection 3 n => decide (n = 1 ∨ n = 6)
  | .aug2026, .subsection 3 7 => true
  | _, _ => false

/-- The four named notices span June 2024–August 2026. This universal
quantifier ranges over the four notices in `TelecomNotice` only. -/
theorem four_notices_omit_repeal_clause (n : TelecomNotice) :
    commencedBy n (.wholeSection 60) = false := by
  cases n <;> decide

theorem savings_notice_and_later_authorisation_dates :
    commencedBy .jun2024 (.wholeSection 61) = true ∧
    commencedBy .jun2026 (.subsection 3 7) = false ∧
    commencedBy .aug2026 (.subsection 3 7) = true := by decide

/-- Scope of the selected saving in §60(3) for Part III of the 1885 Telegraph
Act. Each premise must be established for the case and date in question. -/
def transmissionSaving (section60InForce layingLinesUnder164 section164Amended : Bool) : Bool :=
  section60InForce && layingLinesUnder164 && !section164Amended

theorem transmission_saving_iff (s lines amended : Bool) :
    transmissionSaving s lines amended = true ↔
      s = true ∧ lines = true ∧ amended = false := by
  cases s <;> cases lines <;> cases amended <;> decide

end NyayLean.Statutes.TerritorialRepeals
