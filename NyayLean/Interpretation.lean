import NyayLean.Issues
import Lean.Data.Json
import Lean.Elab.Deriving.FromToJson

/-!
# Replaying a statutory or constitutional interpretation

These models compare expressly identified readings on stipulated facts. A
judicial correction is attributed to the court making it. Changing an input
can show a disputed reading's consequence without endorsing that reading.
The secondary treatise provides questions to ask of the primary Indian text.
-/
namespace NyayLean.Interpretation
open NyayLean

inductive RemissionReading where
  | statutorySentencingState | earlierTransferException
  deriving DecidableEq, Repr

structure RemissionFile where
  unionLimb : Option Bool
  sentencedIn : Option String
  offenceIn : Option String
  exceptionalTrialTransfer : Bool

inductive DecisionMaker where
  | central | state (name : String) | insufficientEvidence
  deriving DecidableEq, Repr

def remissionAuthority (r : RemissionReading) (file : RemissionFile) : DecisionMaker :=
  match file.unionLimb with
  | none => .insufficientEvidence
  | some true => .central
  | some false =>
    let selected := if r == .earlierTransferException && file.exceptionalTrialTransfer then
      file.offenceIn else file.sentencedIn
    match selected with
    | some s => .state s
    | none => .insufficientEvidence

private def transferredFile : RemissionFile :=
  ⟨some false, some "Maharashtra", some "Gujarat", true⟩

theorem remission_after_transfer :
    remissionAuthority .statutorySentencingState transferredFile = .state "Maharashtra" ∧
    remissionAuthority .earlierTransferException transferredFile = .state "Gujarat" := by decide

theorem unknown_sentencing_state_does_not_default_to_offence_state (whereOffence : String) (moved : Bool) :
    remissionAuthority .statutorySentencingState ⟨some false, none, some whereOffence, moved⟩ =
      .insufficientEvidence := rfl

/-- Here the number supplied is the legally reckonable number of days after
service (0 at service). Statutory exclusions, service disputes, transferred
pending suits and special extensions must be addressed before giving an input. -/
inductive SuitKind where
  | commercialSpecifiedValue | ordinary
  deriving DecidableEq, Repr

inductive FilingScreen where
  | insufficientEvidence | withinOrdinaryPeriod | conditionalCourtExtension
  | rightForfeited | ordinaryCourtDiscretion
  deriving DecidableEq, Repr

def filingScreen (kind : Option SuitKind) (elapsed : Option Nat) : FilingScreen :=
  match kind, elapsed with
  | some k, some d =>
    if d ≤ 30 then .withinOrdinaryPeriod
    else match k with
      | .commercialSpecifiedValue => if d ≤ 120 then .conditionalCourtExtension else .rightForfeited
      | .ordinary => .ordinaryCourtDiscretion
  | _, _ => .insufficientEvidence

theorem commercial_boundary (d : Nat) :
    filingScreen (some .commercialSpecifiedValue) (some d) = .rightForfeited ↔ 120 < d := by
  by_cases h30 : d ≤ 30
  · have h : ¬ 120 < d := by omega
    simp [filingScreen, h30, h]
  · by_cases h120 : d ≤ 120
    · have h : ¬ 120 < d := by omega
      simp [filingScreen, h30, h120, h]
    · have h : 120 < d := by omega
      simp [filingScreen, h30, h120, h]

theorem ordinary_counterexample_to_universal_forfeiture :
    filingScreen (some .commercialSpecifiedValue) (some 121) = .rightForfeited ∧
    filingScreen (some .ordinary) (some 121) = .ordinaryCourtDiscretion := by decide

inductive PrivacyQuestion where
  | constitutionProtectsPrivacy | domiciliaryVisitsHolding | validityOfANewRestriction
  deriving DecidableEq, Repr

inductive PrivacyReview where
  | denialExpresslyOverruled | outsideExpressOverruling | separateValidityInquiry

def privacyReview (q : PrivacyQuestion) : PrivacyReview :=
  match q with
  | .constitutionProtectsPrivacy =>
    if Conflicts.overruledByPuttaswamy .kharakSingh .deniesConstitutionalPrivacy then
      .denialExpresslyOverruled else .outsideExpressOverruling
  | .domiciliaryVisitsHolding => .outsideExpressOverruling
  | .validityOfANewRestriction => .separateValidityInquiry

theorem privacy_correction_has_a_propositional_boundary :
    privacyReview .constitutionProtectsPrivacy = .denialExpresslyOverruled ∧
    privacyReview .domiciliaryVisitsHolding = .outsideExpressOverruling := ⟨rfl, rfl⟩

inductive InjunctionReading where
  | orderAsDelivered | hypotheticalMandatory | hypotheticalDiscretionary
  deriving DecidableEq, Repr

inductive InjunctionResult where
  | openAtReference | noBreachEstablished | insufficientFindings
  | sanctionRequiredUnderHypothesis | courtMayAssessApology
  deriving DecidableEq, Repr

/-- The two alternatives apply to the referred question with an unconditional
apology tendered. The mandatory hypothesis posits a duty to impose a Rule 2A
measure; even this hypothesis does not require detention in every case. -/
def apologyScreen (reading : InjunctionReading) (breach : Option Bool) : InjunctionResult :=
  match reading with
  | .orderAsDelivered => .openAtReference
  | alternative =>
    match breach with
    | none => .insufficientFindings
    | some false => .noBreachEstablished
    | some true =>
      if alternative = .hypotheticalMandatory then .sanctionRequiredUnderHypothesis
      else .courtMayAssessApology

theorem referring_order_leaves_question_open (breach : Option Bool) :
    apologyScreen .orderAsDelivered breach = .openAtReference := rfl

theorem competing_readings_on_identical_breach :
    apologyScreen .hypotheticalMandatory (some true) = .sanctionRequiredUnderHypothesis ∧
    apologyScreen .hypotheticalDiscretionary (some true) = .courtMayAssessApology := by decide

structure Source where
  title : String
  url : String
  pinpoint : String
  deriving Lean.ToJson

structure Scenario where
  id : String
  title : String
  assumptions : List String
  result : String
  reason : String
  deriving Lean.ToJson

structure Review where
  id : String
  title : String
  citation : String
  source : String
  sourcePinpoint : String
  merits : String
  limitations : String
  interpretation : String
  countermodel : String
  canons : List String
  scenarios : List Scenario
  authorities : List Source
  errors : List String
  openIssues : List String
  lean : String
  deriving Lean.ToJson

private def bilkis : Source :=
  ⟨"Bilkis Yakub Rasool v Union of India", "https://api.sci.gov.in/supremecourt/2022/38741/38741_2022_12_1501_49383_Judgement_08-Jan-2024.pdf",
   "¶¶33.2, 33.6–33.9, 44 and 44.1"⟩
private def radheshyam : Source :=
  ⟨"Radheshyam Bhagwandas Shah v State of Gujarat", "https://api.sci.gov.in/supremecourt/2022/9966/9966_2022_12_1501_35861_Judgement_13-May-2022.pdf",
   "¶¶10–15"⟩
private def scg : Source :=
  ⟨"SCG Contracts India Pvt Ltd v K S Chamankar Infrastructure Pvt Ltd",
   "https://api.sci.gov.in/supremecourt/2018/8868/8868_2018_Judgement_12-Feb-2019.pdf", "¶¶8–11, 16"⟩
private def deshRaj : Source :=
  ⟨"Desh Raj v Balkishan", "https://api.sci.gov.in/supremecourt/2018/48128/48128_2018_1_1501_19686_Judgement_20-Jan-2020.pdf",
   "¶¶10–15, 19–23"⟩
private def puttaswamy : Source :=
  ⟨"K S Puttaswamy v Union of India", "https://api.sci.gov.in/supremecourt/2012/35071/35071_2012_Judgement_24-Aug-2017.pdf#page=546", "Nine-judge operative order (i)–(iv), PDF p. 546"⟩
private def kharak : Source :=
  ⟨"Kharak Singh v State of Uttar Pradesh · Supreme Court Reports scan",
   "https://indian-supreme-court-judgments.s3.amazonaws.com/data/pdf/year%3D1962/english/1964_1_332_361_EN.pdf#page=20",
   "[1964] 1 SCR 332, pp. 350–351 and 361"⟩
private def vaidya : Source :=
  ⟨"Sathish N Vaidya v M P Noronha", "https://api.sci.gov.in/supremecourt/2026/58716/58716_2026_7_8_76684_Order_02-Dec-2026.pdf",
   "Order dated 2 December 2026, ¶¶3–8"⟩

private def decisionLabel : DecisionMaker → String
  | .central => "Central Government"
  | .state s => s
  | .insufficientEvidence => "Insufficient evidence"

private def remissionScenario (id title : String) (reading : RemissionReading) (file : RemissionFile)
    (assumptions : List String) (reason : String) : Scenario :=
  ⟨id, title, assumptions, decisionLabel (remissionAuthority reading file), reason⟩

private def filingLabel : FilingScreen → String
  | .insufficientEvidence => "Insufficient evidence"
  | .withinOrdinaryPeriod => "Within the initial 30 days"
  | .conditionalCourtExtension => "Extension possible on statutory conditions"
  | .rightForfeited => "Right to file forfeited under the commercial rule"
  | .ordinaryCourtDiscretion => "Ordinary court retains discretion"

private def filingScenario (id title : String) (k : Option SuitKind) (d : Option Nat)
    (assumptions : List String) (reason : String) : Scenario :=
  ⟨id, title, assumptions, filingLabel (filingScreen k d), reason⟩

private def privacyLabel : PrivacyReview → String
  | .denialExpresslyOverruled => "Earlier denial expressly overruled"
  | .outsideExpressOverruling => "Outside the express overruling"
  | .separateValidityInquiry => "Separate constitutional inquiry required"

private def privacyScenario (id title : String) (q : PrivacyQuestion) (conditions : List String)
    (reason : String) : Scenario :=
  ⟨id, title, conditions, privacyLabel (privacyReview q), reason⟩

private def injunctionLabel : InjunctionResult → String
  | .openAtReference => "Question referred on 2 December 2026"
  | .noBreachEstablished => "Breach premise fails"
  | .insufficientFindings => "Breach finding missing"
  | .sanctionRequiredUnderHypothesis => "A Rule 2A measure would be required"
  | .courtMayAssessApology => "Court could consider the apology"

private def apologyScenario (id title : String) (r : InjunctionReading) (breach : Option Bool)
    (conditions : List String) (reason : String) : Scenario :=
  ⟨id, title, conditions, injunctionLabel (apologyScreen r breach), reason⟩

private def maxwellOrdinary : Source :=
  ⟨"Maxwell, On the Interpretation of Statutes · 6th ed. (1920)",
   "https://archive.org/details/cu31924021652189/page/3/mode/1up", "Chapter I §II, pp. 3–4"⟩
private def maxwellContext : Source :=
  ⟨"Maxwell · reading the whole Act", "https://archive.org/details/cu31924021652189/page/40/mode/1up",
   "Chapter I §III, pp. 39–40"⟩
private def maxwellPower : Source :=
  ⟨"Maxwell · powers and duties", "https://archive.org/details/cu31924021652189/page/432/mode/1up",
   "Chapter IX §I, pp. 432–433"⟩
private def maxwellMandatory : Source :=
  ⟨"Maxwell · mandatory and directory provisions", "https://archive.org/details/cu31924021652189/page/647/mode/1up",
   "Chapter XII §III, pp. 647–649"⟩

private def remission : Review := {
  id := "remission-transfer"
  title := "Remission after a transferred trial"
  citation := "Radheshyam (2022) and Bilkis Yakub Rasool, 2024 INSC 24"
  source := bilkis.url
  sourcePinpoint := bilkis.pinpoint
  merits := "Both judgments identify the need for a competent government. The 2022 reasoning offered a factual rationale for Gujarat. Bilkis supplies a test a litigant can verify from the sentencing record and tests it against binding authority."
  limitations := "This determines competence under CrPC section 432(7) for the modeled sentence. Entitlement to remission, the applicable policy and any required concurrence demand separate findings."
  interpretation := "Read the State limb’s territorial reference alongside the Union limb. For State cases the sentencing location controls. The trial-transfer order supplies no statutory exception for the place of offence."
  countermodel := "Give the place of offence and sentencing different values. The historical transfer exception selects Gujarat while the statutory test selects Maharashtra. Where the two States coincide, the example cannot distinguish the readings."
  canons := ["ordinary-meaning", "whole-act-context"]
  scenarios := [
    remissionScenario "sentencing-state" "Apply the sentencing-State reading" .statutorySentencingState transferredFile
      ["State limb applies", "Sentenced in Maharashtra", "Offence in Gujarat", "Trial transferred"] "Bilkis applies the territorial reference to the sentencing court.",
    remissionScenario "trial-transfer-reading" "Replay the earlier transfer exception" .earlierTransferException transferredFile
      ["Same facts", "Apply Radheshyam’s superseded transfer reasoning"] "This recreates the earlier result to expose the judicial correction.",
    remissionScenario "union-limb" "Assume the Union limb applies" .statutorySentencingState
      {transferredFile with unionLimb := some true} ["Union executive power extends to the matter"] "The State-selection question drops out under this limb.",
    remissionScenario "missing-sentence" "Remove proof of the sentencing State" .statutorySentencingState
      {transferredFile with sentencedIn := none} ["State limb applies", "Place of offence known", "Sentencing record missing"] "Offence location cannot supply the missing sentencing location."]
  authorities := [bilkis, radheshyam, maxwellOrdinary, maxwellContext]
  errors := ["Judicially identified on 8 January 2024. Bilkis ¶44 held the 13 May 2022 order per incuriam for failing to follow binding judgments including the Constitution Bench in V Sriharan. Paragraph 33.8 identifies Maharashtra as the competent State."]
  openIssues := ["For another applicant, establish the statutory regime, the State/Union limb, the sentencing court and any required concurrence."]
  lean := "NyayLean.Interpretation.remission_after_transfer"
}

private def filings : Review := {
  id := "written-statement-clock"
  title := "When does 120 days extinguish the right to file?"
  citation := "SCG Contracts (2019) and Desh Raj (2020)"
  source := deshRaj.url
  sourcePinpoint := deshRaj.pinpoint
  merits := "SCG ties forfeiture to an express sanction and a restriction on judicial power. Desh Raj preserves that reasoning in commercial suits of specified value and explains the different ordinary-suit regime."
  limitations := "Input days are legally reckonable after service. Establish the applicable version, suit classification, actual service, and any transfer, binding exclusion or exceptional extension before calculation. Available discretion gives no guarantee of acceptance."
  interpretation := "Read the amended Orders V and VIII with section 16 of the Commercial Courts Act. The consequence of delay depends on the version governing the suit."
  countermodel := "With 121 reckonable days in both examples, applying commercial forfeiture to an ordinary suit would erase the distinction in Desh Raj."
  canons := ["whole-act-context", "mandatory-directory"]
  scenarios := [
    filingScenario "commercial-121" "Commercial suit on day 121" (some .commercialSpecifiedValue) (some 121)
      ["Commercial suit of specified value", "Amended rule governs", "121 reckonable days"] "The text prescribes forfeiture beyond the outer period.",
    filingScenario "ordinary-121" "Change only the type of suit" (some .ordinary) (some 121)
      ["Ordinary non-commercial suit", "Same 121 reckonable days"] "The ordinary timetable is directory. Exceptional justification and conduct still matter.",
    filingScenario "commercial-120" "Move the request to day 120" (some .commercialSpecifiedValue) (some 120)
      ["Commercial suit of specified value", "120 reckonable days"] "Filing within the outer period remains possible subject to reasons and costs.",
    filingScenario "service-unknown" "Remove the starting date" (some .commercialSpecifiedValue) none
      ["Commercial suit", "Legally reckonable interval unresolved"] "The filing date of the suit cannot establish this deadline by itself."]
  authorities := [scg, deshRaj, maxwellContext, maxwellMandatory]
  errors := ["Judicially identified on 20 January 2020. Desh Raj ¶¶12 and 21 found that the High Court incorrectly applied the commercial ratio of Oku Tech to this ordinary suit. The Supreme Court retained the commercial authority and separately criticized the appellant’s delay."]
  openIssues := ["On fresh facts, check whether an exclusion or transfer-specific provision changes the clock."]
  lean := "NyayLean.Interpretation.ordinary_counterexample_to_universal_forfeiture"
}

private def privacy : Review := {
  id := "privacy-overruling"
  title := "Which part of Kharak Singh was overruled?"
  citation := "Kharak Singh, [1964] 1 SCR 332 and K S Puttaswamy (2017)"
  source := puttaswamy.url
  sourcePinpoint := puttaswamy.pinpoint
  merits := "Kharak Singh struck down the regulation authorising domiciliary visits. The 2017 nine-judge order recognizes constitutional privacy and expressly defines the scope of its treatment of the earlier judgment."
  limitations := "Maxwell offers an analogy for reading a qualification in context. The authority for constitutional privacy and the extent of overruling is the Indian court’s operative order."
  interpretation := "Read the qualification in clause (ii) with the positive holding in clause (iii). Identify the proposition cited before applying the later judgment."
  countermodel := "A whole-case erasure would sweep away the earlier disposition on domiciliary visits. Clause (ii) targets the denial of constitutional privacy."
  canons := ["whole-act-context", "ordinary-meaning"]
  scenarios := [
    privacyScenario "denial" "Review the earlier denial" .constitutionProtectsPrivacy
      ["Earlier proposition denies constitutional privacy", "2017 order clause (ii) applies"] "The later bench expressly rejected that proposition.",
    privacyScenario "domiciliary" "Switch to the regulation actually struck down" .domiciliaryVisitsHolding
      ["Earlier disposition strikes down regulation 236(b)"] "That distinct disposition falls outside the 2017 order’s express overruling.",
    privacyScenario "fresh-measure" "Test a fresh restriction" .validityOfANewRestriction
      ["New measure challenged", "Its text, purpose and evidence unavailable"] "Recognition of the right cannot by itself decide this measure’s validity."]
  authorities := [puttaswamy, kharak, maxwellContext]
  errors := ["Express judicial overruling on 24 August 2017. Operative clauses (i)–(iii) reject the denial of constitutional privacy in M P Sharma and Kharak Singh to the stated extent."]
  openIssues := ["A new restriction requires scrutiny of its own legal basis, purpose and proportionality."]
  lean := "NyayLean.Interpretation.privacy_correction_has_a_propositional_boundary"
}

private def injunctions : Review := {
  id := "injunction-apology"
  title := "Does breach of an injunction compel a Rule 2A sanction?"
  citation := "Sathish N Vaidya v M P Noronha · SLP(C) Diary 58716/2026"
  source := vaidya.url
  sourcePinpoint := vaidya.pinpoint
  merits := "The bench identified two questions about an unconditional apology and the force of ‘may’. The reference preserves the disputed general issue while the appellants obtain interim relief."
  limitations := "This audit records the order of 2 December 2026. The detention stay concerns these appellants. A subsequent larger-bench decision would need its own source."
  interpretation := "Compare a duty to impose a measure after a proved breach with a discretion to consider compliance and apology. Maxwell’s treatment of enabling words directs attention to context and the beneficiaries of the power."
  countermodel := "Hold an established breach and unconditional apology constant. The mandatory hypothesis requires a Rule 2A measure. The discretionary hypothesis permits consideration of the apology. Neither selects imprisonment as the only response."
  canons := ["power-and-duty", "mandatory-directory"]
  scenarios := [
    apologyScenario "actual-reference" "Read the order as delivered" .orderAsDelivered (some true)
      ["General power in issue", "Only the 2 December referral order supplied"] "Paragraphs 5–6 direct a reference. Paragraph 8 deals with interim relief.",
    apologyScenario "mandatory" "Assume a mandatory consequence" .hypotheticalMandatory (some true)
      ["Hypothesis only", "Disobedience established", "Unconditional apology tendered"] "On this reading, the apology alone cannot displace every statutory measure.",
    apologyScenario "discretion" "Keep the facts and change the reading" .hypotheticalDiscretionary (some true)
      ["Hypothesis only", "Identical breach and apology", "Court retains remedial discretion"] "The court could assess the apology. Acceptance remains for the court.",
    apologyScenario "unproved" "Remove the breach finding" .hypotheticalMandatory none
      ["Hypothesis only", "Evidence of disobedience unsettled"] "The mandatory hypothesis still depends on a breach finding."]
  authorities := [vaidya, maxwellPower, maxwellMandatory]
  errors := []
  openIssues := ["The 2 December order referred whether an unconditional apology can suffice and whether ‘may’ in Order XXXIX rule 2A must invariably be read as mandatory. Its prima facie view on detention did not settle them."]
  lean := "NyayLean.Interpretation.competing_readings_on_identical_breach"
}

def reviews : List Review := [remission, filings, privacy, injunctions]

end NyayLean.Interpretation
