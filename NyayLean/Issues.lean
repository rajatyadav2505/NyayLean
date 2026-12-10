import NyayLean.Statutes
import NyayLean.Conflicts

/-!
# What a source establishes about a legal issue

A disposition is relative to one identified issue and source on a specified date.
A reference to a larger bench, a case-specific interim order, and final treatment
of a legal proposition can all occur in one case and have different effects.
Civil dates here are ordered YYYYMMDD keys of known dates.
-/
namespace NyayLean.Issues

inductive RepealExtent where
  | entireAct | namedProvisions
  deriving DecidableEq, Repr

/-- The evidence categories are inputs supplied after reading the relevant text.
A limited-purpose measure may be spent while still appearing on the statute book. -/
inductive Evidence where
  | interpretiveReferral
  | interimOrderForParties
  | judicialResolutionOnPoint
  | indexDisagreesWithOperativeText
  | savingsDependsOnMissingFact
  | excludedByNamedCommencementNotice
  | commencementSourceMissing
  | expressRepeal (extent : RepealExtent) (effectiveDate : Option Nat)
  | limitedPurposeShownExhausted
  | repealRecommended
  | ageOrUnsupportedObsolescence
  deriving DecidableEq, Repr

structure Observation where
  recordedOn : Nat
  evidence : Evidence
  deriving DecidableEq, Repr

inductive Status where
  | observationUnavailableOnDate
  | referredAtOrder
  | interimReliefInCase
  | judiciallyResolvedOnPoint
  | sourceDiscrepancy
  | savingsRequiresFacts
  | outsideThisCommencementNotice
  | commencementUnverified
  | repealEffectiveDateUnverified
  | repealScheduled (extent : RepealExtent)
  | expressRepealEffective (extent : RepealExtent)
  | spentPurpose
  | reformRecommendation
  | noBasisForObsolescence
  deriving DecidableEq, Repr

/-- A source becoming available and a repeal taking effect are independently dated.
A record of an old reference says what that order did; later disposal needs a
separate judicial source. The absence of such a source here makes no present-day finding. -/
def classifyAt (day : Nat) (o : Observation) : Status :=
  if day < o.recordedOn then .observationUnavailableOnDate
  else match o.evidence with
    | .interpretiveReferral => .referredAtOrder
    | .interimOrderForParties => .interimReliefInCase
    | .judicialResolutionOnPoint => .judiciallyResolvedOnPoint
    | .indexDisagreesWithOperativeText => .sourceDiscrepancy
    | .savingsDependsOnMissingFact => .savingsRequiresFacts
    | .excludedByNamedCommencementNotice => .outsideThisCommencementNotice
    | .commencementSourceMissing => .commencementUnverified
    | .expressRepeal _ none => .repealEffectiveDateUnverified
    | .expressRepeal extent (some effectiveDate) =>
      if day < effectiveDate then .repealScheduled extent else .expressRepealEffective extent
    | .limitedPurposeShownExhausted => .spentPurpose
    | .repealRecommended => .reformRecommendation
    | .ageOrUnsupportedObsolescence => .noBasisForObsolescence

theorem no_future_evidence (day : Nat) (o : Observation) (h : day < o.recordedOn) :
    classifyAt day o = .observationUnavailableOnDate := by simp [classifyAt, h]

theorem express_repeal_requires_both_dates (day observed effective : Nat) (e : RepealExtent) :
    classifyAt day ⟨observed, .expressRepeal e (some effective)⟩ = .expressRepealEffective e ↔
      observed ≤ day ∧ effective ≤ day := by
  by_cases a : day < observed
  · have h : ¬ observed ≤ day := by omega
    simp [classifyAt, a, h]
  · have h : observed ≤ day := by omega
    by_cases b : day < effective
    · have j : ¬ effective ≤ day := by omega
      simp [classifyAt, a, b, j]
    · have j : effective ≤ day := by omega
      simp [classifyAt, a, b, h, j]

/-! Sathish N Vaidya & Ors v M P Noronha, SLP(C) Diary 58716/2026, 2 December
2026, paragraphs 3–8. Two questions under CPC Order XXXIX rule 2A concern
acceptance of an unconditional apology and whether the discretionary wording
must invariably be read as mandatory. A direction concerning the appellants'
detention in the same order constitutes a separate determination.
https://api.sci.gov.in/supremecourt/2026/58716/58716_2026_7_8_76684_Order_02-Dec-2026.pdf
-/
inductive VaidyaIssue where
  | acceptApology | mayAlwaysMeansShall | appellantsDetention
  deriving DecidableEq, Repr

def vaidyaAtOrder : VaidyaIssue → Observation
  | .acceptApology | .mayAlwaysMeansShall => ⟨20261202, .interpretiveReferral⟩
  | .appellantsDetention => ⟨20261202, .interimOrderForParties⟩

theorem detention_stay_does_not_answer_referred_questions :
    classifyAt 20261202 (vaidyaAtOrder .acceptApology) = .referredAtOrder ∧
    classifyAt 20261202 (vaidyaAtOrder .mayAlwaysMeansShall) = .referredAtOrder ∧
    classifyAt 20261202 (vaidyaAtOrder .appellantsDetention) = .interimReliefInCase := by decide

/-- BNSS §531(2)(a) and BNS S.O. 850(E) are distinct. Missing proof of pendency
under the former and an express carve-out from this particular commencement
notice under the latter require different follow-up evidence. See the primary
instruments in data/statute_examples_repeals.md. -/
theorem savings_and_commencement_ask_different_questions :
    NyayLean.Statutes.crpcSaving .trial none = .unresolved ∧
    NyayLean.Statutes.commencedByJulyNotifications .bns106_2 = false ∧
    classifyAt 20240701 ⟨20240701, .savingsDependsOnMissingFact⟩ = .savingsRequiresFacts ∧
    classifyAt 20240701 ⟨20240223, .excludedByNamedCommencementNotice⟩ =
      .outsideThisCommencementNotice := by decide

/-- Puttaswamy's disposition was an express, limited overruling of an earlier
position on constitutional privacy. The scope remains tied to that proposition.
See NyayLean.Conflicts for the nine-judge operative order and precise test. -/
theorem puts_privacy_denial_and_apology_question_in_different_categories :
    NyayLean.Conflicts.overruledByPuttaswamy .kharakSingh .deniesConstitutionalPrivacy = true ∧
    classifyAt 20170824 ⟨20170824, .judicialResolutionOnPoint⟩ = .judiciallyResolvedOnPoint ∧
    classifyAt 20261202 (vaidyaAtOrder .acceptApology) = .referredAtOrder := by decide

end NyayLean.Issues
