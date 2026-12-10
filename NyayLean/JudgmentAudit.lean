import Lean.Data.Json
import Lean.Elab.Deriving.FromToJson

/-! Test a stated interpretation, “whenever these premises hold, this conclusion
follows,” on a finite set of sourced or expressly hypothetical scenarios. A
counterexample refutes that formulation over the register. The choice of a
formulation, its attribution to a court, and the accuracy of the supplied premises
are separate questions. -/
namespace NyayLean.JudgmentAudit

structure Scenario where
  id : String
  established : List String
  denied : List String
  disputed : List String
  deriving Lean.FromJson

structure Finding where
  id : String
  requires : List String
  conclusion : String
  boundary : String
  scenarios : List Scenario
  deriving Lean.FromJson

structure Register where
  findings : List Finding
  deriving Lean.FromJson

inductive Premise where
  | established | denied | disputed | unknown
  deriving DecidableEq, Repr

def Scenario.read (s : Scenario) (p : String) : Premise :=
  if s.established.contains p then .established
  else if s.denied.contains p then .denied
  else if s.disputed.contains p then .disputed
  else .unknown

inductive Guard where
  | satisfied | excluded | unresolved
  deriving DecidableEq, Repr

def guardFor (required : List String) (s : Scenario) : Guard :=
  if required.all (fun p => decide (s.read p = .established)) then .satisfied
  else if required.any (fun p => decide (s.read p = .denied)) then .excluded
  else .unresolved

inductive Outcome where
  | support | counterexample | excluded | conclusionAlreadyEstablished | unresolved
  deriving DecidableEq, Repr

def comparePremises : Guard → Premise → Outcome
  | .excluded, _ => .excluded
  | .satisfied, .established => .support
  | .satisfied, .denied => .counterexample
  | .unresolved, .established => .conclusionAlreadyEstablished
  | _, _ => .unresolved

def evaluate (f : Finding) (s : Scenario) : Outcome :=
  comparePremises (guardFor f.requires s) (s.read f.conclusion)

theorem guard_satisfied_iff (required : List String) (s : Scenario) :
    guardFor required s = .satisfied ↔ ∀ p ∈ required, s.read p = .established := by
  by_cases h : required.all (fun p => decide (s.read p = .established)) = true
  · constructor
    · intro _
      exact fun p hp => of_decide_eq_true
        ((List.all_eq_true (p := fun q : String => decide (s.read q = .established))).mp h p hp)
    · intro _
      simp [guardFor, h]
  · have incomplete : ¬ ∀ p ∈ required, s.read p = .established :=
      fun allPresent => h ((List.all_eq_true (p := fun q : String => decide (s.read q = .established))).mpr
        (fun p hp => decide_eq_true (allPresent p hp)))
    cases denied : required.any (fun p => decide (s.read p = .denied)) <;>
      simp [guardFor, h, denied, incomplete]

theorem counterexample_iff (g : Guard) (p : Premise) :
    comparePremises g p = .counterexample ↔ g = .satisfied ∧ p = .denied := by
  cases g <;> cases p <;> decide

theorem support_iff (g : Guard) (p : Premise) :
    comparePremises g p = .support ↔ g = .satisfied ∧ p = .established := by
  cases g <;> cases p <;> decide

def selected (f : Finding) (outcome : Outcome) : List Scenario :=
  f.scenarios.filter (fun s => decide (evaluate f s = outcome))

/-- Every exported counterexample belongs to the stated scope, affirms every
premise, and denies the conclusion. Every such row is selected. -/
theorem selected_counterexamples_iff (f : Finding) (s : Scenario) :
    s ∈ selected f .counterexample ↔ s ∈ f.scenarios ∧
      (∀ p ∈ f.requires, s.read p = .established) ∧ s.read f.conclusion = .denied := by
  simp [selected, evaluate, counterexample_iff, guard_satisfied_iff]

theorem selected_support_iff (f : Finding) (s : Scenario) :
    s ∈ selected f .support ↔ s ∈ f.scenarios ∧
      (∀ p ∈ f.requires, s.read p = .established) ∧ s.read f.conclusion = .established := by
  simp [selected, evaluate, support_iff, guard_satisfied_iff]

/-- A clear search establishes the conditional across the entire supplied
scope, even when a guard is disputed but the conclusion is independently true. -/
theorem scope_safe_when_search_clear (f : Finding)
    (noCounter : selected f .counterexample = []) (noOpen : selected f .unresolved = []) :
    ∀ s ∈ f.scenarios, guardFor f.requires s = .excluded ∨ s.read f.conclusion = .established := by
  intro s hs
  have absent (outcome : Outcome) (emptyRows : selected f outcome = []) : evaluate f s ≠ outcome := by
    intro result
    have member : s ∈ selected f outcome := List.mem_filter.mpr ⟨hs, decide_eq_true result⟩
    rw [emptyRows] at member
    cases member
  have hc := absent .counterexample noCounter
  have ho := absent .unresolved noOpen
  cases hg : guardFor f.requires s <;> cases hp : s.read f.conclusion <;>
    simp_all [evaluate, comparePremises]

structure Missing where
  scenario : String
  premise : String
  state : String
  deriving Lean.ToJson

private def missingFor (f : Finding) (s : Scenario) : List Missing :=
  (f.requires ++ [f.conclusion]).filterMap fun p =>
    match s.read p with
    | .unknown => some ⟨s.id, p, "unknown"⟩
    | .disputed => some ⟨s.id, p, "disputed"⟩
    | _ => none

structure Report where
  status : String
  reason : String
  supporting : List String
  witnesses : List String
  missing : List Missing
  deriving Lean.ToJson

def assess (f : Finding) : Report := Id.run do
  if f.boundary != "modeled" then
    let relevant := f.scenarios.filter (fun s => decide (guardFor f.requires s ≠ .excluded))
    return ⟨"outsideProofBoundary", "A judicial assessment is required.", [], [],
      relevant.flatMap (missingFor f)⟩
  let supporting := (selected f .support).map Scenario.id
  let witnesses := (selected f .counterexample).map Scenario.id
  if !witnesses.isEmpty then
    return ⟨"counterexample", "A scenario establishes every required premise and denies the conclusion.",
      supporting, witnesses, []⟩
  let unresolved := selected f .unresolved
  let possible := selected f .conclusionAlreadyEstablished
  if !unresolved.isEmpty || (supporting.isEmpty && !possible.isEmpty) then
    let rows := if supporting.isEmpty then unresolved ++ possible else unresolved
    return ⟨"insufficientPremises", "A missing or disputed premise affects the assessment.",
      supporting, [], rows.flatMap (missingFor f)⟩
  if supporting.isEmpty then
    return ⟨"outsideProofBoundary", "No supplied scenario establishes that the claim applies.",
      [], [], []⟩
  return ⟨"supportedInScope", "The conditional holds across the supplied scenarios and at least one establishes all premises and the conclusion.",
    supporting, [], []⟩

private def distinctNames (xs : List String) : Bool :=
  xs.all (fun x => !x.trim.isEmpty && x == x.trim) && xs.eraseDups.length == xs.length

/-- Reject ambiguous identifiers and contradictory evidence before selecting witnesses. -/
def validate (r : Register) : Except String Unit := do
  unless distinctNames (r.findings.map Finding.id) do
    throw "duplicate or blank finding identifier"
  for f in r.findings do
    unless f.boundary == "modeled" || f.boundary == "judicialAssessment" do
      throw s!"{f.id}: unknown proof boundary {f.boundary}"
    unless distinctNames (f.conclusion :: f.requires) do
      throw s!"{f.id}: blank or repeated premise, or conclusion repeated among premises"
    unless distinctNames (f.scenarios.map Scenario.id) do
      throw s!"{f.id}: duplicate or blank scenario identifier"
    for s in f.scenarios do
      unless distinctNames (s.established ++ s.denied ++ s.disputed) do
        throw s!"{f.id}/{s.id}: blank, repeated or inconsistently classified premise"

private def sample (rows : List Scenario) : Finding :=
  ⟨"test", ["condition"], "result", "modeled", rows⟩

example : (assess (sample [⟨"one", ["condition", "result"], [], []⟩,
    ⟨"two", [], ["condition"], []⟩])).status = "supportedInScope" := by decide

example : (assess (sample [⟨"one", ["condition", "result"], [], []⟩,
    ⟨"two", ["condition"], ["result"], []⟩])).witnesses = ["two"] := by decide

example : (assess (sample [⟨"one", ["condition"], [], ["result"]⟩])).status =
    "insufficientPremises" := by decide

example : (assess (sample [⟨"one", [], ["condition"], []⟩])).status =
    "outsideProofBoundary" := by decide

example : (assess { sample [⟨"one", ["condition", "result"], [], []⟩] with
    boundary := "judicialAssessment" }).status = "outsideProofBoundary" := by decide

example : (assess (sample [⟨"one", [], ["result"], ["condition"]⟩])).missing.map Missing.state =
    ["disputed"] := by decide

end NyayLean.JudgmentAudit
