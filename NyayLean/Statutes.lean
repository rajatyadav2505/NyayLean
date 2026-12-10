import NyayLean.Statutes.Schedules
import NyayLean.Statutes.BankersBooks
import NyayLean.Statutes.TerritorialRepeals
import Std

/-!
# Statutory rules and historical repeal evidence

Scope and primary sources are listed in `data/statute_examples_repeals.md`.
Inputs representing findings about a particular proceeding or instrument must
be established separately. Each output answers one identified statutory clause.
-/

namespace NyayLean.Statutes

structure DirectoryEntry where
  serial : Nat
  year : String
  actNumber : String
  title : String
  repealedBy : String
  deriving Repr

private def parseDirectoryRow (line : String) : Option DirectoryEntry := do
  let [serial, year, actNumber, title, repealedBy] := line.splitOn "\t" | none
  return ⟨← serial.toNat?, year, actNumber, title, repealedBy⟩

/-- Entries printed in the Legislative Department's June 2014–2025 directory.
Some pre-independence entries use regnal citations, and some use state Act numbers. -/
def repealDirectory : List DirectoryEntry :=
  let tsv := include_str "../data/statute_examples_repeals.tsv"
  ((tsv.splitOn "\n").drop 1).filterMap parseDirectoryRow

def lookupRepeals (year actNumber : String) : List DirectoryEntry :=
  repealDirectory.filter (fun row => row.year == year && row.actNumber == actNumber)

/-- Names the old enactment and statutory basis for selected repeal events, with
their effective date. The same enactment can still govern a saved matter. -/
structure Replacement where
  oldAct : String
  oldYear : Nat
  oldNumber : Nat
  newAct : String
  repealSection : Nat
  repealDate : String
  deriving Repr

def replacements : List Replacement := [
  ⟨"Indian Post Office Act, 1898", 1898, 6, "Post Office Act, 2023", 16, "2024-06-18"⟩,
  ⟨"Indian Penal Code, 1860", 1860, 45, "Bharatiya Nyaya Sanhita, 2023", 358, "2024-07-01"⟩,
  ⟨"Code of Criminal Procedure, 1973", 1974, 2, "Bharatiya Nagarik Suraksha Sanhita, 2023", 531, "2024-07-01"⟩,
  ⟨"Indian Evidence Act, 1872", 1872, 1, "Bharatiya Sakshya Adhiniyam, 2023", 170, "2024-07-01"⟩,
  ⟨"Income-tax Act, 1961", 1961, 43, "Income-tax Act, 2025", 536, "2026-04-01"⟩,
  ⟨"Bankers' Books Evidence Act, 1891", 1891, 18, "Bankers' Books Evidence Act, 2026", 16, "2026-10-01"⟩
]

/-! ## Commencement instruments dated 23 February 2024 -/

inductive ProvisionGroup where
  | bnsExcept106_2 | bns106_2 | bnssExceptCorrespondingEntry
  | bnssEntryFor106_2 | bsa
  deriving Repr, DecidableEq

/-- Precisely what S.O. 848(E), 849(E) and 850(E) brought into force on
1 July 2024. A negative answer concerns only these three notifications. -/
def commencedByJulyNotifications : ProvisionGroup → Bool
  | .bns106_2 | .bnssEntryFor106_2 => false
  | .bnsExcept106_2 | .bnssExceptCorrespondingEntry | .bsa => true

example : commencedByJulyNotifications .bnsExcept106_2 = true ∧
    commencedByJulyNotifications .bns106_2 = false := by decide

/-! ## Criminal procedure and evidence on 1 July 2024 -/

inductive ProceedingKind where
  | appeal | application | trial | inquiry | investigation
  /-- An established proceeding that meets none of the five narrower descriptions. -/
  | otherProceeding
  deriving Repr, DecidableEq

/-- Which question the selected clause answers about the very same matter
pending immediately before commencement. `outsideClause` leaves other
savings provisions and other possible legal bases open. -/
inductive SavingResult where
  | saved | outsideClause | unresolved
  deriving Repr, DecidableEq

private def pendingResult : Option Bool → SavingResult
  | some true => .saved
  | some false => .outsideClause
  | none => .unresolved

/-- BNSS §531(1), (2)(a). The predecessor is the Code of Criminal Procedure,
1973 (Act 2 of 1974), as in force immediately before commencement. -/
def crpcSaving (kind : ProceedingKind) (pendingImmediatelyBefore : Option Bool) :
    SavingResult :=
  match kind with
  | .otherProceeding => .outsideClause
  | _ => pendingResult pendingImmediatelyBefore

/-- BSA §170(1), (2). The predecessor is the Indian Evidence Act, 1872.
This text also expressly lists the wider category of a pending proceeding. -/
def evidenceActSaving (_kind : ProceedingKind) (pendingImmediatelyBefore : Option Bool) :
    SavingResult :=
  pendingResult pendingImmediatelyBefore

theorem savingsAgreeOnNamedKinds (kind : ProceedingKind) (p : Option Bool)
    (h : kind ≠ .otherProceeding) : crpcSaving kind p = evidenceActSaving kind p := by
  cases kind <;> simp_all [crpcSaving, evidenceActSaving]

theorem pendingProceedingDistinguishesClauses :
    crpcSaving .otherProceeding (some true) = .outsideClause ∧
    evidenceActSaving .otherProceeding (some true) = .saved := by decide

example : crpcSaving .trial none = .unresolved := rfl

/-- BNS §358(2)(c), (e). If a penalty or punishment was incurred for an IPC
offence before repeal, repeal alone leaves a proceeding regarding that penalty
capable of institution or continuation. This says nothing about the procedural
code for the proceeding, conviction, limitation or the amount of punishment. -/
structure CriminalTransition where
  ipcPenaltyIncurredBeforeRepeal : Bool
  kind : ProceedingKind
  pendingImmediatelyBefore : Option Bool

def ipcPenaltyProceedingSaved (facts : CriminalTransition) : Bool :=
  facts.ipcPenaltyIncurredBeforeRepeal

theorem oldPenaltySavingCanOutlastPendingCaseSaving :
    ∃ facts : CriminalTransition,
      ipcPenaltyProceedingSaved facts = true ∧
      crpcSaving facts.kind facts.pendingImmediatelyBefore = .outsideClause := by
  exact ⟨⟨true, .application, some false⟩, rfl, rfl⟩

/-! ## Subordinate instruments after the Indian Post Office Act, 1898 -/

inductive PostalInstrument where
  | rule | notification | order
  deriving Repr

/-- Inputs concern a rule, notification or order made or purportedly made
under the 1898 Act. Model only the extent that relates to a matter covered by
the 2023 Act. An instrument can be tested provision by provision. -/
structure PostalFacts where
  kind : PostalInstrument
  subjectProvidedFor : Bool
  consistentWith2023Act : Bool
  supersededUnder2023Act : Bool

/-- Post Office Act, 2023 §16(2). -/
def postalInstrumentContinues (facts : PostalFacts) : Bool :=
  facts.subjectProvidedFor && facts.consistentWith2023Act && !facts.supersededUnder2023Act

theorem supersessionEndsPostalSaving (facts : PostalFacts)
    (h : facts.supersededUnder2023Act = true) : postalInstrumentContinues facts = false := by
  simp [postalInstrumentContinues, h]

example : postalInstrumentContinues ⟨.order, true, true, false⟩ = true ∧
    postalInstrumentContinues ⟨.order, true, false, false⟩ = false := by decide

/-! ## Continued operation of textual amendments -/

inductive TextChange where
  | expressOmission | expressInsertion | expressSubstitution | other
  deriving Repr, DecidableEq

/-- General Clauses Act, 1897 §6A. The target of the textual change and the
later repealing instrument must be a Central Act or Regulation. The later
instrument must postdate commencement of the General Clauses Act. -/
structure AmendmentFacts where
  qualifyingRepealer : Bool
  qualifyingTarget : Bool
  change : TextChange
  operativeAtRepeal : Bool
  differentIntentionAppears : Bool

def amendmentSavedBy6A (facts : AmendmentFacts) : Bool :=
  facts.qualifyingRepealer && facts.qualifyingTarget && decide (facts.change ≠ .other) &&
    facts.operativeAtRepeal && !facts.differentIntentionAppears

example : amendmentSavedBy6A ⟨true, true, .expressSubstitution, true, false⟩ = true ∧
    amendmentSavedBy6A ⟨true, true, .expressSubstitution, true, true⟩ = false := by decide

/-! ## RTI Act, 2005 §6(3) -/

/-- Evaluate a request or the appropriate part of it for one other public
authority. Separate the five-day outer limit from the additional duties to
transfer as soon as practicable and to inform the applicant immediately. -/
structure RTITransfer where
  heldByOtherAuthority : Bool
  moreCloselyConnectedWithOtherAuthority : Bool
  daysFromReceiptToTransfer : Nat
  asSoonAsPracticable : Bool
  applicantInformedImmediately : Bool

def transferRequired (r : RTITransfer) : Bool :=
  r.heldByOtherAuthority || r.moreCloselyConnectedWithOtherAuthority

def transferDutiesSatisfied (r : RTITransfer) : Bool :=
  !transferRequired r || (decide (r.daysFromReceiptToTransfer ≤ 5) &&
    r.asSoonAsPracticable && r.applicantInformedImmediately)

theorem fiveDaysAloneInsufficient :
    ∃ r : RTITransfer, transferRequired r = true ∧
      r.daysFromReceiptToTransfer = 5 ∧ transferDutiesSatisfied r = false := by
  exact ⟨⟨false, true, 5, true, false⟩, rfl, rfl, rfl⟩

/-! ## Income-tax Act, 2025 §536, as amended by Finance Act, 2026 §122 -/

/-- For ordinary tax years beginning on 1 April only. A prior deduction or
exclusion is tracked for one sum. The required inclusion under the old Act is
a legal input and cannot be inferred from a change in the taxpayer's situation. -/
structure TaxRecapture where
  benefitYearStartingApril : Nat
  inclusionYearStartingApril : Nat
  receivedDeductionOrExclusion : Bool
  inclusionRequiredUnder1961Act : Bool
  oldHeadOfIncome : String

/-- §536(2)(h)(i)–(ii), restricted to the post-transition year example.
Returns the year and head to which the sum is assigned under this clause.
The 2026 substituted text covers any statutory reason for inclusion. -/
def postTransitionIncome (facts : TaxRecapture) : Option (Nat × String) :=
  if facts.benefitYearStartingApril < 2026 ∧ 2026 ≤ facts.inclusionYearStartingApril ∧
      facts.receivedDeductionOrExclusion = true ∧ facts.inclusionRequiredUnder1961Act = true then
    some (facts.inclusionYearStartingApril, facts.oldHeadOfIncome)
  else none

theorem priorBenefitAloneInsufficient (facts : TaxRecapture)
    (h : facts.inclusionRequiredUnder1961Act = false) : postTransitionIncome facts = none := by
  simp [postTransitionIncome, h]

example : postTransitionIncome ⟨2025, 2026, true, true, "Capital gains"⟩ =
    some (2026, "Capital gains") := by decide

end NyayLean.Statutes
