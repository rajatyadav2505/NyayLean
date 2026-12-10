import Lean

/-!
Broom's 1874 seventh American edition, from the fifth London edition,
is a source for historical headings and research. The four conditional models
below encode narrow propositions of the Indian authorities identified in
`data/maxims/applications.json`. Their inputs represent factual or legal findings.
-/

namespace NyayLean.Maxims

structure ChapterHeading where
  id : String
  latin : String
  page : Nat
  chapter : String
  gloss : String
  contents_leaf : Nat
  text_leaf : Nat
  deriving Lean.FromJson

structure AlphabeticalEntry where
  id : String
  ocr : String
  pdf_page : Nat
  end_pdf_page : Nat
  column : String
  deriving Lean.FromJson

def chapterHeadings : Except String (Array ChapterHeading) := do
  Lean.fromJson? (← Lean.Json.parse (include_str "../data/maxims/index.json"))

def alphabeticalEntries : Except String (Array AlphabeticalEntry) := do
  Lean.fromJson? (← Lean.Json.parse (include_str "../data/maxims/alphabetical.json"))

inductive Prejudice where
  | apprehensionOnly | actual | definiteLikelihood
  deriving DecidableEq, Repr

inductive Futility where
  | unestablished | authorityAsserts | courtFindsOnlyPossibleOutcomeAndNoPrejudice
  deriving DecidableEq, Repr

inductive HearingGround where
  | noViolationShown | publicSafeguardReview | noUsefulRemand | prejudiceUnshown | ordinaryGroundSupported
  deriving DecidableEq, Repr

/-- M.J. James ¶25. The public-interest branch reserves independent review. -/
def hearingGround (breach publicInterestMandatory : Bool) (futility : Futility)
    (prejudice : Prejudice) : HearingGround :=
  if !breach then .noViolationShown
  else if publicInterestMandatory then .publicSafeguardReview
  else if futility == .courtFindsOnlyPossibleOutcomeAndNoPrejudice then .noUsefulRemand
  else if prejudice == .apprehensionOnly then .prejudiceUnshown
  else .ordinaryGroundSupported

theorem ordinaryHearingGround_iff (b p : Bool) (f : Futility) (h : Prejudice) :
    hearingGround b p f h = .ordinaryGroundSupported ↔
    b = true ∧ p = false ∧ f ≠ .courtFindsOnlyPossibleOutcomeAndNoPrejudice ∧
    h ≠ .apprehensionOnly := by
  cases b <;> cases p <;> cases f <;> cases h <;> decide

theorem authorityAssertionIsInsufficient (p : Prejudice) :
    hearingGround true false .authorityAsserts p = hearingGround true false .unestablished p := by
  cases p <;> rfl

/-- Binod Pathak ¶¶49–52. Objection to relying on an abatement caused by
the pleader's breach of the reporting duty in Order XXII Rule 10A CPC. -/
def ownWrongObjection (pleaderKnewDeath reportedDeath causedAbatement invokesAdvantage : Bool) : Bool :=
  pleaderKnewDeath && !reportedDeath && causedAbatement && invokesAdvantage

theorem ownWrongRequiresCausation (k r c i : Bool) (h : ownWrongObjection k r c i = true) :
    k = true ∧ r = false ∧ c = true ∧ i = true := by
  cases k <;> cases r <;> cases c <;> cases i <;> simp_all [ownWrongObjection]

theorem reportOmissionAloneInsufficient (i : Bool) :
    ownWrongObjection true false false i = false := by cases i <;> rfl

inductive Site where | mine | adjoining | elsewhere
  deriving DecidableEq, Repr

/-- Manganese Ore India ¶20. The tariff entry's processing limb only. The
second parameter captures work linked to marketability, sale or transport of
the mineral as mined. -/
def miningProcessing (site : Site) (linkedToMineralAsMined newCommercialArticle : Bool) : Bool :=
  site != .elsewhere && linkedToMineralAsMined && !newCommercialArticle

theorem miningProcessing_iff (s : Site) (m n : Bool) :
    miningProcessing s m n = true ↔
    (s = .mine ∨ s = .adjoining) ∧ m = true ∧ n = false := by
  cases s <;> cases m <;> cases n <;> decide

theorem adjoiningManufactureExcluded (m : Bool) : miningProcessing .adjoining m true = false := by
  cases m <;> rfl

inductive InferenceReview where | basisUnshown | courtMayConsider
  deriving DecidableEq, Repr

/-- Ibrahim Uddin ¶¶6, 9, 14–16. This is a sufficient, deliberately bounded
path to consideration. `procedureSatisfied` covers the applicable disclosure
procedure, including notice when required, and diligence. -/
def documentInference (materialToPleadings possessed withheldWithoutAdequateReason
    procedureSatisfied supportingEvidence : Bool) : InferenceReview :=
  if materialToPleadings && possessed && withheldWithoutAdequateReason &&
      procedureSatisfied && supportingEvidence then .courtMayConsider else .basisUnshown

theorem inferenceReview_iff (r p w d e : Bool) :
    documentInference r p w d e = .courtMayConsider ↔
    r = true ∧ p = true ∧ w = true ∧ d = true ∧ e = true := by
  cases r <;> cases p <;> cases w <;> cases d <;> cases e <;> decide

theorem unexplainedAbsenceAloneInsufficient :
    documentInference false false true false false = .basisUnshown := rfl

end NyayLean.Maxims
