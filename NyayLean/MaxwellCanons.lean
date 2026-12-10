import Std

/-!
Worked examples for seven interpretive questions in the judgment-review explorer.
All clauses, objects, dates and disputes below are hypothetical. The source is
Maxwell, *On the Interpretation of Statutes*, sixth edition (1920). Each screen
tests the stated construction on supplied facts. Checks of actual legislative
intent, binding authority and constitutional validity remain external.
-/

namespace NyayLean.MaxwellCanons

inductive Evidence where
  | yes | no | unknown
  deriving DecidableEq, Repr

inductive Result where
  | supports | rebuts | unresolved | noPreference
  deriving DecidableEq, Repr

def Evidence.result : Evidence → Result
  | .yes => .supports
  | .no => .rebuts
  | .unknown => .unresolved

/-- Where a hypothetical service provision requires BOTH conditions, either
established failure defeats the proposed reading even if the other fact is missing. -/
def jointly : Evidence → Evidence → Evidence
  | .no, _ | _, .no => .no
  | .yes, .yes => .yes
  | _, _ => .unknown

theorem jointly_commutes (a b : Evidence) : jointly a b = jointly b a := by
  cases a <;> cases b <;> rfl

inductive Sense where
  | ordinary | technical | unresolved
  deriving DecidableEq, Repr

/-- Maxwell pp. 3–7, 11. Selection of the ordinary or settled trade sense is
an editorial input. Uncertain selection can matter only if the senses differ. -/
def meaning (context : Sense) (ordinary technical : Evidence) : Result :=
  match context with
  | .ordinary => ordinary.result
  | .technical => technical.result
  | .unresolved => if ordinary = technical then ordinary.result else .unresolved

theorem agreement_across_senses (s : Sense) (e : Evidence) : meaning s e e = e.result := by
  cases s <;> simp [meaning]

/-- Maxwell pp. 280–281, 296–297. Both hypothetical clauses bind the same person
on the same day of the same filing. Day counts have already been established. -/
def jointWindow : Option Nat → Option Nat → Result
  | some earliest, some latest => if earliest ≤ latest then .supports else .rebuts
  | _, _ => .unresolved

theorem window_has_witness (lo hi : Nat) :
    jointWindow (some lo) (some hi) = .supports ↔ ∃ d : Nat, lo ≤ d ∧ d ≤ hi := by
  constructor
  · intro h
    by_cases order : lo ≤ hi
    · exact ⟨lo, Nat.le_refl lo, order⟩
    · simp [jointWindow, order] at h
  · rintro ⟨d, lower, upper⟩
    simp [jointWindow, Nat.le_trans lower upper]

/-- Maxwell pp. 313–315. An earlier fee exemption and a later general fee are
both stipulated to be valid. Displacement of the exemption includes express
alteration and a necessarily inconsistent later scheme. -/
def preserveExemption (withinSpecialClass laterDisplaces : Evidence) : Result :=
  match laterDisplaces with
  | .yes => .rebuts
  | .no => withinSpecialClass.result
  | .unknown => if withinSpecialClass = .no then .rebuts else .unresolved

theorem express_displacement (coverage : Evidence) : preserveExemption coverage .yes = .rebuts := rfl

inductive Reach where
  | prospective | extendsFrom (firstPastDay : Nat) | unknown
  deriving DecidableEq, Repr

/-- Maxwell pp. 381–382, 391–392, 399–400, 404. Tests the temporal reach of a
new substantive charge for a completed event. An earlier effective boundary
reflects an established express or necessarily implied reach in this example. -/
def substantiveReach (commencement : Nat) (event : Option Nat) (reach : Reach) : Result :=
  match event with
  | none => .unresolved
  | some day =>
    if commencement ≤ day then .supports
    else match reach with
      | .prospective => .rebuts
      | .extendsFrom first => if first ≤ day then .supports else .rebuts
      | .unknown => .unresolved

theorem prospective_boundary (start day : Nat) :
    substantiveReach start (some day) .prospective = .supports ↔ start ≤ day := by
  by_cases h : start ≤ day <;> simp [substantiveReach, h]

theorem express_past_boundary (day cutoff start : Nat) (past : day < start) :
    substantiveReach start (some day) (.extendsFrom cutoff) = .supports ↔ cutoff ≤ day := by
  have h : ¬ start ≤ day := by omega
  by_cases within : cutoff ≤ day <;> simp [substantiveReach, h, within]

inductive Implement where
  | handcart | wheelbarrow | luggageTrolley | powerDrill
  deriving DecidableEq, Repr

def carriesLoadsByHand : Implement → Bool
  | .handcart | .wheelbarrow | .luggageTrolley => true
  | .powerDrill => false

/-- Maxwell pp. 583–584, 593, 596. The proposed common class is hand-propelled
load carriers. The question is whether the list supports including the candidate
via *this class*. A mixed list or an express broader residual leaves this
particular argument without force. This models no other possible genus. -/
def genus (listed : List Implement) (candidate : Implement) (narrowsResidual : Evidence) : Result :=
  if listed.isEmpty || !(listed.all carriesLoadsByHand) then .noPreference
  else match narrowsResidual with
    | .unknown => .unresolved
    | .no => .noPreference
    | .yes => if carriesLoadsByHand candidate then .supports else .rebuts

/-- Maxwell pp. 39–40, 148–150. Which of two readings does the historical
remedy favour? A reading must be open on the enacted words and remedy the
identified defect. If both qualify the mischief does not distinguish them. -/
def mischief (candidate rival : Evidence) : Result :=
  match candidate, rival with
  | .no, _ => .rebuts
  | .yes, .no => .supports
  | .yes, .yes => .noPreference
  | _, _ => .unresolved

private def meetsThreshold (delivered required : Nat) : Evidence :=
  if required ≤ delivered then .yes else .no

inductive Question where
  | ordinary (context : Sense) (delivered ordinaryMin tradeMin : Nat)
  | whole (authorizedChannel recipientConsent : Evidence)
  | harmony (earliest latest : Option Nat)
  | special (covered displaced : Evidence)
  | retro (commencement : Nat) (event : Option Nat) (reach : Reach)
  | ejusdem (listed : List Implement) (candidate : Implement) (narrows : Evidence)
  | defect (permitted remediesDefect rivalPermitted rivalRemediesDefect : Evidence)
  deriving Repr

def Question.evaluate : Question → Result
  | .ordinary s delivered o t => meaning s (meetsThreshold delivered o) (meetsThreshold delivered t)
  | .whole service consent => (jointly service consent).result
  | .harmony lo hi => jointWindow lo hi
  | .special coverage displaced => preserveExemption coverage displaced
  | .retro start day reach => substantiveReach start day reach
  | .ejusdem listed candidate narrows => genus listed candidate narrows
  | .defect text remedy otherText otherRemedy => mischief (jointly text remedy) (jointly otherText otherRemedy)

theorem purpose_cannot_supply_missing_words (remedy rivalText rivalRemedy : Evidence) :
    (Question.defect .no remedy rivalText rivalRemedy).evaluate = .rebuts := by
  cases remedy <;> cases rivalText <;> cases rivalRemedy <;> rfl

def Question.principleId : Question → String
  | .ordinary .. => "ordinary-meaning"
  | .whole .. => "whole-act"
  | .harmony .. => "harmonisation"
  | .special .. => "specific-over-general"
  | .retro .. => "retrospectivity"
  | .ejusdem .. => "ejusdem-generis"
  | .defect .. => "mischief"

end NyayLean.MaxwellCanons

