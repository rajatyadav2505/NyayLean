import Std

namespace NyayLean.Constitution

/-- Article headings as printed in the 10 September 2026 official contents.
An article may appear here even if omitted, judicially invalidated or subject to
a special commencement condition. These rows make no in-force determination. -/
structure ArticleEntry where
  article : String
  part : String
  heading : String
  contentsPage : Nat
  indexStatus : String
  deriving Repr

private def parseEntry (line : String) : Option ArticleEntry := do
  let [id, part, title, page, status] := line.splitOn "\t" | none
  return ⟨id, part, title, ← page.toNat?, status⟩

def articles : List ArticleEntry :=
  let source := include_str "../data/constitution/articles.tsv"
  ((source.splitOn "\n").drop 1).filterMap parseEntry

def lookup (id : String) : Option ArticleEntry := articles.find? (fun a => a.article == id)

/-- Article 20(1): only the two express protections here. Comparable penalties
are expressed in one unit (e.g. months of imprisonment); choose the correct
offence and law at the time of the act before supplying these facts. -/
structure Charge where
  violatedLawInForceAtAct : Bool
  formerMaximum : Nat
  proposedPenalty : Nat

def passesArticle20_1 (c : Charge) : Bool :=
  c.violatedLawInForceAtAct && decide (c.proposedPenalty ≤ c.formerMaximum)

theorem no_offence_at_act (c : Charge) (h : c.violatedLawInForceAtAct = false) :
    passesArticle20_1 c = false := by simp [passesArticle20_1, h]

theorem greater_penalty_fails (c : Charge) (h : c.formerMaximum < c.proposedPenalty) :
    passesArticle20_1 c = false := by
  have hn : ¬ c.proposedPenalty ≤ c.formerMaximum := by omega
  simp [passesArticle20_1, hn]

/-- The timing of the trial is absent by design: the comparator in the two limbs
is the time of the conduct. Passing this screen does not establish guilt. -/
example : passesArticle20_1 ⟨true, 24, 25⟩ = false ∧
    passesArticle20_1 ⟨true, 24, 24⟩ = true := by decide

end NyayLean.Constitution

namespace NyayLean.Constitution

/-- SCAORA v Union of India, WP(C) 13/2015, operative order, 16 October 2015.
This table records the Court's treatment of the 99th Amendment and its enactment.
It does not infer constitutionality from the presence or absence of an index entry.
Official record: https://api.sci.gov.in/jonew/courtnic/or/2015/439/or_108399.pdf -/
inductive NjacInstrument where
  | amendment99 | commissionAct2014 | other
  deriving DecidableEq, Repr

def invalidatedByNjacOrder : NjacInstrument → Bool
  | .amendment99 | .commissionAct2014 => true
  | .other => false

theorem njac_order_scope (i : NjacInstrument) :
    invalidatedByNjacOrder i = true ↔ i = .amendment99 ∨ i = .commissionAct2014 := by
  cases i <;> decide

end NyayLean.Constitution
