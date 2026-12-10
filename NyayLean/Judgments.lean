import Std

/-!
# Selected Supreme Court holdings

The declarations below formalize identified parts of the decisions as delivered.
Courts supply findings about facts, statutory purpose, and the exercise of discretion.
Dates in the electoral-bond example are chronologically sortable YYYYMMDD keys for
known civil dates. Each namespace identifies its source and the precise question it models.
-/

namespace NyayLean.Judgments

/-!
## Rajnesh v Neha, Criminal Appeal 730 of 2020, 4 November 2020

The signed judgment, Part B, VI(a)(i)–(iii), printed p. 55, addresses successive
claims under different statutes. It assigns disclosure to the applicant, consideration
of prior awards to the later court, and variation of an order to the earlier proceeding.
The code assumes that the parties, proceedings, and maintenance claims are within
the scope of those directions. It does not calculate entitlement or quantum.

https://api.sci.gov.in/supremecourt/2018/37875/37875_2018_39_1501_24602_Judgement_04-Nov-2020.pdf
-/
namespace Rajnesh

/-- Records include pending proceedings and orders other than an award. -/
structure PriorProceeding where
  proceedingId : Nat
  orderIds : List Nat
  award : Option Nat
  deriving Repr

/-- The fact that the earlier court has made no award does not suppress its proceeding. -/
inductive RequiredStep where
  | discloseProceeding (proceedingId : Nat)
  | discloseOrder (proceedingId orderId : Nat)
  | considerAdjustment (proceedingId amount : Nat)
  deriving DecidableEq, Repr

def stepsFor (p : PriorProceeding) : List RequiredStep :=
  .discloseProceeding p.proceedingId ::
    (p.orderIds.map (RequiredStep.discloseOrder p.proceedingId) ++
      match p.award with
      | none => []
      | some amount => [.considerAdjustment p.proceedingId amount])

def stepsInLaterClaim (prior : List PriorProceeding) : List RequiredStep :=
  prior.flatMap stepsFor

theorem each_prior_proceeding_is_disclosable (p : PriorProceeding)
    (earlier : List PriorProceeding) (h : p ∈ earlier) :
    .discloseProceeding p.proceedingId ∈ stepsInLaterClaim earlier := by
  apply List.mem_flatMap.mpr
  exact ⟨p, h, by simp [stepsFor]⟩

theorem each_prior_award_requires_consideration (p : PriorProceeding) (amount : Nat)
    (h : p.award = some amount) : .considerAdjustment p.proceedingId amount ∈ stepsFor p := by
  simp [stepsFor, h]

/-- VI(a)(iii) identifies a proceeding, even when one judge hears both matters. -/
def variationInProperProceeding (p : PriorProceeding) (orderId filedIn : Nat) : Prop :=
  orderId ∈ p.orderIds ∧ filedIn = p.proceedingId

theorem different_proceeding_cannot_vary_prior_order (p : PriorProceeding)
    (orderId filedIn : Nat) (h : filedIn ≠ p.proceedingId) :
    ¬ variationInProperProceeding p orderId filedIn := fun compliant => h compliant.2

example : stepsFor ⟨7, [21], none⟩ = [.discloseProceeding 7, .discloseOrder 7 21] := rfl

end Rajnesh

/-!
## Bilkis Yakub Rasool v Union of India, 2024 INSC 24, 8 January 2024

Paragraphs 33.2 and 33.6–33.9 discuss CrPC §432(7) and apply its State limb to a
conviction after transfer. The object here is the identity of the appropriate
government under §432, for a sentence for an offence. Jurisdiction alone leaves
the merits of remission, other statutory requirements and constitutional clemency open.

https://api.sci.gov.in/supremecourt/2022/38741/38741_2022_12_1501_49383_Judgement_08-Jan-2024.pdf
-/
namespace Bilkis

inductive Government (State : Type) where
  | central
  | state (which : State)
  deriving DecidableEq, Repr

structure Sentence (State : Type) where
  offenceState : State
  sentencingState : State
  custodyState : State
  unionExecutivePowerExtendsToMatter : Bool

def appropriateGovernment {State : Type} (s : Sentence State) : Government State :=
  if s.unionExecutivePowerExtendsToMatter then .central else .state s.sentencingState

theorem transfer_to_another_prison_preserves_authority {State : Type}
    (s : Sentence State) (newCustody : State) :
    appropriateGovernment { s with custodyState := newCustody } = appropriateGovernment s := rfl

theorem state_of_offence_lacks_authority_after_transfer {State : Type}
    (s : Sentence State) (stateLimb : s.unionExecutivePowerExtendsToMatter = false)
    (different : s.sentencingState ≠ s.offenceState) :
    appropriateGovernment s ≠ .state s.offenceState := by
  simp [appropriateGovernment, stateLimb, different]

/-- Paragraph 33.8 applies the State limb to sentencing in Mumbai. -/
example : appropriateGovernment ⟨"Gujarat", "Maharashtra", "Gujarat", false⟩ =
    .state "Maharashtra" := rfl

end Bilkis

/-!
## Association for Democratic Reforms v Union of India, 2024 INSC 113

The operative conclusions in paragraph 216 concern specified measures. Paragraph
219(b) and (c) impose two reporting duties with different triggering events.
The March 11 order, paragraphs 2, 13 and 14, specifies the reporting interval
and revises SBI's and ECI's dates. The functions cover those directions at the
two specified decisions only. Additional March orders, including directions on
unique bond numbers, fall outside this model. An in-scope event may require
additional fields to be disclosed under later orders.

15 February 2024, paragraphs 216(a)–(b), 219(b)–(e):
https://webapi.sci.gov.in/supremecourt/2017/27935/27935_2017_1_1501_50573_Judgement_15-Feb-2024.pdf
Operative text also reproduced by the Court in Common Cause, 2 August 2024, paragraphs 2–3:
https://www.api.sci.gov.in/supremecourt/2024/17622/17622_2024_1_30_54391_Order_02-Aug-2024.pdf
SBI v ADR, MA 486/2024, 11 March 2024, paragraphs 2, 13–14:
https://api.sci.gov.in/supremecourt/2024/10865/10865_2024_1_302_51365_Judgement_11-Mar-2024.pdf
-/
namespace ElectoralBonds

/-- Each constructor names the particular measure reviewed on 15 February. -/
inductive Measure where
  | electoralBondScheme2018
  | rpAct29C1FinanceAct2017Proviso
  | companiesAct182_3AsAmended2017
  | incomeTaxAct13A_bAsAmended2017
  | companiesAct182_1ProvisoDeletion2017
  deriving DecidableEq, Repr

inductive ConstitutionalGround where
  | article19_1_a
  | article14
  deriving DecidableEq, Repr

def groundInMajorityConclusion : Measure → ConstitutionalGround
  | .companiesAct182_1ProvisoDeletion2017 => .article14
  | _ => .article19_1_a

theorem unlimited_contributions_ground_iff (m : Measure) :
    groundInMajorityConclusion m = .article14 ↔ m = .companiesAct182_1ProvisoDeletion2017 := by
  cases m <;> decide

structure Bond where
  purchaseDate : Nat
  encashmentDate : Option Nat
  deriving Repr

def inReportingWindow (date : Nat) : Bool :=
  decide (20190412 ≤ date ∧ date ≤ 20240215)

def reportPurchase (b : Bond) : Bool := inReportingWindow b.purchaseDate

def reportEncashment (b : Bond) : Bool :=
  match b.encashmentDate with
  | some date => inReportingWindow date
  | none => false

/-- An encashment in the window can trigger reporting despite a pre-window purchase. -/
example : let b : Bond := ⟨20190410, some 20190413⟩
          reportPurchase b = false ∧ reportEncashment b = true := by decide

inductive Decision where
  | february15Judgment
  | march11Order
  deriving DecidableEq, Repr

/-- Civil-date components only. Close of business and 5 pm are specified in the March order. -/
def cutoffs : Decision → Nat × Nat
  | .february15Judgment => (20240306, 20240313)
  | .march11Order => (20240312, 20240315)

theorem march_order_later_for_both :
    (cutoffs .february15Judgment).1 < (cutoffs .march11Order).1 ∧
    (cutoffs .february15Judgment).2 < (cutoffs .march11Order).2 := by decide

end ElectoralBonds

/-!
## Sanofi India Ltd v Central Bureau of Investigation, 2026 INSC 957

Paragraphs 143–152 give the sequence for attributing one natural person's act
and accompanying state of mind to a corporation. Findings for each route are
court-supplied, after account of any applicable exception. Paragraphs 194–198
address a different question at the CrPC §482 threshold. The three prima facie
elements below concern direct corporate liability for a mens rea offence. The
function assesses these elements only. Neither the existence of criminal liability
nor the full exercise of the High Court's discretion follows from its result.

Official link from the landmark index (diary 13349/2019, 7 September 2026):
https://www.sci.gov.in/view-pdf/?diary_no=133492019&from=latest_judgements_order&order_date=2026-09-07&type=j
The signed-text PDF used to verify paragraphs 143–152, 194–198 is also available at:
https://judgmentsonline.in/wp-content/uploads/2026/09/2026-INSC-957.pdf
-/
namespace Sanofi

inductive Route where
  | constitutionalOrCompanyLaw
  | delegation
  | specialStatutoryRule
  deriving DecidableEq, Repr

/-- Each finding concerns the same natural person and the same act. -/
structure Findings where
  powerUnderConstitutionOrCompanyLaw : Bool
  delegatedWithDiscretionAndIndependence : Bool
  specialRuleAppliesToThisPersonAndAct : Bool
  deriving Repr

def attributionRoute (f : Findings) : Option Route :=
  if f.powerUnderConstitutionOrCompanyLaw then some .constitutionalOrCompanyLaw
  else if f.delegatedWithDiscretionAndIndependence then some .delegation
  else if f.specialRuleAppliesToThisPersonAndAct then some .specialStatutoryRule
  else none

theorem special_rule_only_after_first_two_routes_fail (f : Findings) :
    attributionRoute f = some .specialStatutoryRule ↔
      f.powerUnderConstitutionOrCompanyLaw = false ∧
      f.delegatedWithDiscretionAndIndependence = false ∧
      f.specialRuleAppliesToThisPersonAndAct = true := by
  rcases f with ⟨primary, delegated, special⟩
  cases primary <;> cases delegated <;> cases special <;> decide

structure Allegations where
  personActedForCompany : Bool
  actReferableToOffence : Bool
  mentalStatePlausibleInContext : Bool
  personIdentified : Bool
  personArraigned : Bool

def meetsParagraph196 (a : Allegations) : Bool :=
  a.personActedForCompany && a.actReferableToOffence && a.mentalStatePlausibleInContext

theorem name_and_joinder_do_not_change_this_screen (a : Allegations) (named joined : Bool) :
    meetsParagraph196 { a with personIdentified := named, personArraigned := joined } =
    meetsParagraph196 a := rfl

example : meetsParagraph196 ⟨true, true, true, false, false⟩ = true := rfl
example : meetsParagraph196 ⟨true, false, true, true, true⟩ = false := rfl

end Sanofi
end NyayLean.Judgments
