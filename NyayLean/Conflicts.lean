import NyayLean.Judgments
import Lean.Data.Json
import Lean.Elab.Deriving.FromToJson

/-!
# Comparing legal propositions

`compareNorms` compares formal propositions about the same specific legal issue,
with a subject, an exhaustive set of modeled factual settings, a polarity and
an inclusive time window. A difference of dates or wording alone proves nothing.
An overlap is a candidate for legal review. The separate, closed treatment tables
below identify the specific instruments or propositions actually decided by the Court.
The dates in this module are YYYYMMDD keys of known valid civil dates.
-/
namespace NyayLean.Conflicts
open NyayLean.Judgments

inductive Issue where
  | protectsPrivacy | politicalFundingDisclosure | reportingRequired | speechRestriction | familyPromiseException
  deriving BEq, DecidableEq, Repr

inductive Subject where
  | constitutionalOrder | bondPurchase | bondEncashment | citizensSpeech | agreementWithoutConsideration
  deriving BEq, DecidableEq, Repr

inductive Setting where
  | ordinary | reasonableDefamationLaw | unreasonableDefamationLaw
  | writtenRegisteredFamilyPromise | writtenUnregisteredFamilyPromise
  deriving DecidableEq, Repr

structure Norm where
  issue : Issue
  subject : Subject
  circumstances : List Setting
  affirmed : Bool
  startDay : Nat
  endDay : Nat
  deriving Repr

inductive Comparison where
  | differentIssue | differentScope | disjointPeriods | compatible
  | opposed (day : Nat) (setting : Setting)
  deriving Repr, DecidableEq

/-- The returned day and setting constitute a common witness for opposite propositions. -/
def compareNorms (a b : Norm) : Comparison :=
  if a.issue ≠ b.issue then .differentIssue
  else if a.subject ≠ b.subject then .differentScope
  else match a.circumstances.find? (fun s => decide (s ∈ b.circumstances)) with
    | none => .differentScope
    | some setting =>
      let day := max a.startDay b.startDay
      if min a.endDay b.endDay < day then .disjointPeriods
      else if a.affirmed = b.affirmed then .compatible
      else .opposed day setting

/-- Both propositions apply to this factual setting and day, and give different
answers to the same question about the same subject. -/
structure OpposedAt (a b : Norm) (day : Nat) (setting : Setting) : Prop where
  sameIssue : a.issue = b.issue
  sameSubject : a.subject = b.subject
  oppositeAnswers : a.affirmed ≠ b.affirmed
  leftSetting : setting ∈ a.circumstances
  rightSetting : setting ∈ b.circumstances
  leftStart : a.startDay ≤ day
  leftEnd : day ≤ a.endDay
  rightStart : b.startDay ≤ day
  rightEnd : day ≤ b.endDay

/-- Every reported witness satisfies both scopes, including both time windows. -/
theorem reported_opposition_is_witnessed (a b : Norm) (day : Nat) (setting : Setting)
    (h : compareNorms a b = .opposed day setting) : OpposedAt a b day setting := by
  by_cases hi : a.issue = b.issue
  case neg => simp [compareNorms, hi] at h
  by_cases hu : a.subject = b.subject
  case neg => simp [compareNorms, hi, hu] at h
  cases hs : a.circumstances.find? (fun s => decide (s ∈ b.circumstances)) with
  | none => simp [compareNorms, hi, hu, hs] at h
  | some found =>
    by_cases hd : min a.endDay b.endDay < max a.startDay b.startDay
    · simp [compareNorms, hi, hu, hs, hd] at h
    by_cases hp : a.affirmed = b.affirmed
    · simp [compareNorms, hi, hu, hs, hd, hp] at h
    have out : Comparison.opposed (max a.startDay b.startDay) found = .opposed day setting := by
      simpa [compareNorms, hi, hu, hs, hd, hp] using h
    have inRight : found ∈ b.circumstances :=
      of_decide_eq_true (List.find?_some (p := fun s : Setting => decide (s ∈ b.circumstances)) hs)
    cases out
    have overlap : max a.startDay b.startDay ≤ min a.endDay b.endDay := by omega
    exact ⟨hi, hu, hp, List.mem_of_find?_eq_some hs, inRight,
      Nat.le_max_left _ _, Nat.le_trans overlap (Nat.min_le_left _ _),
      Nat.le_max_right _ _, Nat.le_trans overlap (Nat.min_le_right _ _)⟩

/-- Any actual overlap of the modeled scopes with opposite answers is detected.
Several settings or days can witness one overlap; the checker returns one. -/
theorem detects_opposition_iff (a b : Norm) :
    (∃ day setting, compareNorms a b = .opposed day setting) ↔
      ∃ day setting, OpposedAt a b day setting := by
  constructor
  · rintro ⟨day, setting, result⟩
    exact ⟨day, setting, reported_opposition_is_witnessed a b day setting result⟩
  · rintro ⟨day, setting, hi, hu, hp, hleft, hright, hls, hle, hrs, hre⟩
    have overlap : max a.startDay b.startDay ≤ min a.endDay b.endDay :=
      Nat.le_trans (Nat.max_le.mpr ⟨hls, hrs⟩) (Nat.le_min.mpr ⟨hle, hre⟩)
    have hd : ¬ min a.endDay b.endDay < max a.startDay b.startDay := by omega
    cases hs : a.circumstances.find? (fun s => decide (s ∈ b.circumstances)) with
    | none =>
      exact False.elim ((List.find?_eq_none.mp hs) setting hleft (decide_eq_true hright))
    | some found =>
      exact ⟨max a.startDay b.startDay, found, by simp [compareNorms, hi, hu, hs, hd, hp]⟩

/-! Article 13(1),(2),(4). The finding concerns one identified extent of the law.
No blanket invalidation of the whole instrument follows. Basic-structure review
of constitutional amendments is a separate issue. -/
inductive InstrumentType where
  | preConstitutionLawInForce | postConstitutionStateLaw | article368Amendment
  deriving DecidableEq, Repr

inductive Finding where
  | outstanding | compatible | inconsistentWithPartIII
  deriving DecidableEq, Repr

inductive Article13Result where
  | openQuestion | noInconsistencyFound | voidToExtent13_1 | voidToExtent13_2 | outsideArticle13
  deriving DecidableEq, Repr

def article13 (kind : InstrumentType) (assessment : Finding) : Article13Result :=
  match kind, assessment with
  | .article368Amendment, _ => .outsideArticle13
  | _, .outstanding => .openQuestion
  | _, .compatible => .noInconsistencyFound
  | .preConstitutionLawInForce, .inconsistentWithPartIII => .voidToExtent13_1
  | .postConstitutionStateLaw, .inconsistentWithPartIII => .voidToExtent13_2

theorem art368_outside_article13 (f : Finding) :
    article13 .article368Amendment f = .outsideArticle13 := by
  cases f <;> rfl

/-- Article 13(3)(a) gives an inclusive definition of law. This type records
the expressly listed forms only. Its Boolean argument records a finding of
force of law in India; a social custom cannot be presumed to have that force. -/
inductive ListedForm where
  | ordinance | order | byelaw | rule | regulation | notification | custom | usage
  deriving DecidableEq, Repr

def expresslyIncludedUnder13_3a (_form : ListedForm) (hasForceOfLawInIndia : Bool) : Bool :=
  hasForceOfLawInIndia

/-- Article 13(3)(b) addresses law made before constitutional commencement by
a legislature or other competent authority in the territory of India. Local
non-operation then does not disqualify a law within that inclusive definition.
Contextual exceptions and other ways of satisfying 'laws in force' remain open. -/
structure HistoricalLaw where
  madeBeforeCommencement : Bool
  madeByCompetentAuthorityInTerritory : Bool
  previouslyRepealed : Bool
  operatingInAreaAtCommencement : Bool

def expresslyIncludedUnder13_3b (law : HistoricalLaw) : Bool :=
  law.madeBeforeCommencement && law.madeByCompetentAuthorityInTerritory && !law.previouslyRepealed

theorem local_nonoperation_alone_not_a_repeal (law : HistoricalLaw) :
    expresslyIncludedUnder13_3b { law with operatingInAreaAtCommencement := false } =
      expresslyIncludedUnder13_3b law := rfl

example : expresslyIncludedUnder13_3b ⟨true, true, false, false⟩ = true ∧
    expresslyIncludedUnder13_3b ⟨true, true, true, false⟩ = false := by decide

/-- Article 19(2). Each supported ground is listed. `other` expresses an asserted
basis outside the list. The ground must actually be engaged by the law. -/
inductive SpeechGround where
  | sovereigntyIntegrity | stateSecurity | foreignRelations | publicOrder | decencyMorality
  | contempt | defamation | incitementToOffence | other
  deriving BEq, DecidableEq, Repr

structure Restriction where
  imposedByLaw : Bool
  reasonable : Bool
  operativeGround : SpeechGround

def withinArticle19_2 (r : Restriction) : Bool :=
  r.imposedByLaw && r.reasonable && r.operativeGround != .other

theorem unreasonable_restriction_not_saved (ground : SpeechGround) (byLaw : Bool) :
    withinArticle19_2 ⟨byLaw, false, ground⟩ = false := by cases byLaw <;> rfl

/-- Contract Act §25(1) assumed an agreement made without consideration. This screen
isolates one exception and does not decide other §25 exceptions or contract validity. -/
def section25_1 (written registered nearRelation naturalLoveAndAffection : Bool) : Bool :=
  written && registered && nearRelation && naturalLoveAndAffection

theorem missing_registration_fails_first_exception (w kin affection : Bool) :
    section25_1 w false kin affection = false := by cases w <;> rfl

/-- The nine-judge operative order identifies the earlier proposition it overrules.
The table records express treatment only. `other` is a guard against treating
every holding in the two earlier cases as overruled. -/
inductive Precedent where
  | mpSharma | kharakSingh | other
  deriving DecidableEq, Repr

inductive Proposition where
  | deniesConstitutionalPrivacy | other
  deriving DecidableEq, Repr

def overruledByPuttaswamy : Precedent → Proposition → Bool
  | .mpSharma, .deniesConstitutionalPrivacy
  | .kharakSingh, .deniesConstitutionalPrivacy => true
  | _, _ => false

theorem precise_overruling (p : Precedent) (h : Proposition) :
    overruledByPuttaswamy p h = true ↔
      (p = .mpSharma ∨ p = .kharakSingh) ∧ h = .deniesConstitutionalPrivacy := by
  cases p <;> cases h <;> decide

/-- Article 141 concerns law declared by the Supreme Court. A date for named
litigants can bind the addressee under an order without declaring a deadline for
other litigants. Classification of the underlying passage is a legal input. -/
inductive Passage where
  | lawDeclared | caseSpecificDirection | editorialSummary
  deriving DecidableEq, Repr

def bindsOtherIndianCourtsUnder141 : Passage → Bool
  | .lawDeclared => true
  | _ => false

theorem article141_scope (p : Passage) :
    bindsOtherIndianCourtsUnder141 p = true ↔ p = .lawDeclared := by cases p <;> decide

inductive Classification where
  | adjudicatedInvalidity | limitedOverruling | qualifiedRight | statutoryException
  | revisedTimetable | limitedPrecedentialScope | article13Excluded | possibleTension
  | outsideSubject | outsideTime | compatible | insufficientEvidence
  deriving DecidableEq, Repr

def classificationLabel : Classification → String
  | .adjudicatedInvalidity => "Judicial invalidation to the stated extent"
  | .limitedOverruling => "Precedent overruled on a specified proposition"
  | .qualifiedRight => "Express constitutional qualification"
  | .statutoryException => "Express statutory exception"
  | .revisedTimetable => "Timetable revised in the same matter"
  | .limitedPrecedentialScope => "Case-specific direction and Article 141"
  | .article13Excluded => "Outside Article 13 under clause (4)"
  | .possibleTension => "Opposing propositions requiring review"
  | .outsideSubject => "Different subject or factual scope"
  | .outsideTime => "Disjoint periods"
  | .compatible => "Compatible on the modeled issue"
  | .insufficientEvidence => "Insufficient evidence for this classification"

def classifyPair (a b : Norm) : Classification :=
  match compareNorms a b with
  | .differentIssue | .differentScope => .outsideSubject
  | .disjointPeriods => .outsideTime
  | .compatible => .compatible
  | .opposed .. => .possibleTension

structure Authority where
  title : String
  url : String
  deriving Lean.ToJson

structure Result where
  id : String
  title : String
  classification : String
  explanation : String
  authorities : List Authority
  witness : String
  lean : String
  deriving Lean.ToJson

private def constitution : Authority :=
  ⟨"Constitution of India · Articles 13, 14, 19, 21 and 141",
   "https://www.legislative.gov.in/static/uploads/2025/08/b9a933fb88c0a5afba254256bc55a3f0.pdf"⟩
private def privacy : Authority :=
  ⟨"Puttaswamy · operative order (i)–(iii), PDF p. 546",
   "https://api.sci.gov.in/supremecourt/2012/35071/35071_2012_Judgement_24-Aug-2017.pdf#page=546"⟩
private def bonds : Authority :=
  ⟨"ADR · 15 February 2024, paragraphs 216 and 219",
   "https://webapi.sci.gov.in/supremecourt/2017/27935/27935_2017_1_1501_50573_Judgement_15-Feb-2024.pdf"⟩
private def bondsReproduced : Authority :=
  ⟨"Common Cause · paragraphs 2–3 reproduce the operative conclusions and directions",
   "https://www.api.sci.gov.in/supremecourt/2024/17622/17622_2024_1_30_54391_Order_02-Aug-2024.pdf#page=2"⟩
private def marchOrder : Authority :=
  ⟨"SBI v ADR · 11 March 2024, paragraphs 13–14",
   "https://api.sci.gov.in/supremecourt/2024/10865/10865_2024_1_302_51365_Judgement_11-Mar-2024.pdf"⟩
private def contractAct : Authority :=
  ⟨"Indian Contract Act, 1872 · section 25 and illustration (b)",
   "https://www.indiacode.nic.in/bitstream/123456789/2187/2/A187209.pdf#page=18"⟩

private def reportNorm (who : Subject) (yes : Bool) (first last : Nat) : Norm :=
  ⟨.reportingRequired, who, [.ordinary], yes, first, last⟩

theorem purchase_versus_encashment :
    compareNorms (reportNorm .bondPurchase true 20190412 20240215)
      (reportNorm .bondEncashment false 20190412 20240215) = .differentScope := by decide

theorem reporting_window_boundary :
    compareNorms (reportNorm .bondPurchase true 20190412 20240215)
      (reportNorm .bondPurchase false 20190401 20190411) = .disjointPeriods := by decide

theorem overlap_is_only_a_candidate :
    compareNorms (reportNorm .bondPurchase true 20190412 20240215)
      (reportNorm .bondPurchase false 20190412 20190412) = .opposed 20190412 .ordinary := by decide

private def check (condition : Bool) (result : Classification) : Classification :=
  if condition then result else .insufficientEvidence

/-- The nine-judge reference asked whether to accept the earlier denial of
constitutional protection. The common day is the day of that inquiry. It
does not represent an assertion about retrospective remedies. -/
def privacyPositionAtReference (acceptsProtection : Bool) : Norm :=
  ⟨.protectsPrivacy, .constitutionalOrder, [.ordinary], acceptsProtection, 20170824, 20170824⟩

def privacyDisposition (caseName : Precedent) (point : Proposition) : Classification :=
  let compared := compareNorms (privacyPositionAtReference false) (privacyPositionAtReference true)
  check (decide (compared = .opposed 20170824 .ordinary) &&
    overruledByPuttaswamy caseName point) .limitedOverruling

theorem privacy_opposition_requires_express_treatment :
    privacyDisposition .kharakSingh .deniesConstitutionalPrivacy = .limitedOverruling ∧
    privacyDisposition .kharakSingh .other = .insufficientEvidence := by decide

def unlimitedCorporateFunding : Classification :=
  check (decide (ElectoralBonds.groundInMajorityConclusion
      .companiesAct182_1ProvisoDeletion2017 = .article14) &&
    decide (article13 .postConstitutionStateLaw .inconsistentWithPartIII = .voidToExtent13_2))
    .adjudicatedInvalidity

def bondSecrecy : Classification :=
  check (decide (ElectoralBonds.groundInMajorityConclusion
    .rpAct29C1FinanceAct2017Proviso = .article19_1_a) &&
    decide (article13 .postConstitutionStateLaw .inconsistentWithPartIII = .voidToExtent13_2))
    .adjudicatedInvalidity

def revisedBondDeadlines : Classification :=
  let previous := ElectoralBonds.cutoffs .february15Judgment
  let revised := ElectoralBonds.cutoffs .march11Order
  check (decide (previous.1 < revised.1 ∧ previous.2 < revised.2)) .revisedTimetable

private def row (id title : String) (result : Classification) (explanation : String)
    (sources : List Authority) (witness decl : String) : Result :=
  ⟨id, title, classificationLabel result, explanation, sources, witness, "NyayLean.Conflicts." ++ decl⟩

def results : List Result := [
  row "privacy-overruling" "Which privacy holding ceased to bind?"
    (privacyDisposition .kharakSingh .deniesConstitutionalPrivacy)
    "The nine-judge bench recognized constitutional privacy under Article 21 and other Part III freedoms. Its operative order rejects the denial of that protection attributed to M P Sharma and Kharak Singh."
    [privacy, constitution] "Opposite answers on constitutional privacy were before the Court on 24 August 2017. Changing the proposition to an unrelated holding removes the express overruling." "privacy_opposition_requires_express_treatment",
  row "adr-equality" "Unlimited corporate contributions and Article 14" unlimitedCorporateFunding
    "The Constitution Bench invalidated the 2017 deletion of the contribution cap in the proviso to section 182(1) of the Companies Act. The encoded finding is specific to that deletion."
    [bonds, bondsReproduced, constitution] "The cap deletion maps to Article 14. Paragraph 216(a) identifies different measures under Article 19(1)(a)." "unlimitedCorporateFunding",
  row "adr-information" "Political-funding nondisclosure and Article 19(1)(a)" bondSecrecy
    "Paragraph 216(a) invalidated the electoral-bond disclosure exemption in the proviso to section 29C(1) of the Representation of the People Act. Article 13(2) limits the consequence to the contravention."
    [bonds, bondsReproduced, constitution] "The 2017 proviso is the identified statutory measure. The model supplies no invalidity finding for unrelated sections." "bondSecrecy",
  row "speech-ground" "Speech and a defamation restriction"
    (check (withinArticle19_2 ⟨true, true, .defamation⟩) .qualifiedRight)
    "Article 19(2) permits reasonable restrictions on citizens’ speech imposed by law on specified grounds. Here the example assumes findings of legal authority, reasonableness and a genuine connection to defamation."
    [constitution] "Removing reasonableness makes this restriction fail the clause (2) screen." "unreasonable_restriction_not_saved",
  row "contract-exception" "Can an agreement without consideration qualify under section 25(1)?"
    (check (section25_1 true true true true) .statutoryException)
    "The opening rule and first exception belong together. An agreement expressed in writing and registered, made on account of natural love and affection between near relations, satisfies this exception."
    [contractAct] "Changing registration to false defeats this exception even if the remaining conditions hold." "missing_registration_fails_first_exception",
  row "bond-timetable" "Which electoral-bond disclosure deadlines did the Court set?" revisedBondDeadlines
    "For these parties and disclosures, the 11 March order set later deadlines than the 15 February judgment. Each instrument retains its own historical direction."
    [bonds, marchOrder] "SBI’s date moved from 6 to 12 March 2024, close of business. ECI’s date moved from 13 to 15 March 2024, 5 pm." "revisedBondDeadlines",
  row "direction-141" "Does SBI’s deadline bind other litigants as a general timetable?"
    (check (!bindsOtherIndianCourtsUnder141 .caseSpecificDirection &&
             bindsOtherIndianCourtsUnder141 .lawDeclared) .limitedPrecedentialScope)
    "Article 141 makes the law declared by the Supreme Court binding on courts in India. Paragraph 13 of the 11 March order addresses SBI’s particular disclosure obligation."
    [marchOrder, constitution] "The 12 March deadline is classified as a case-specific direction. The separate law-declared category carries Article 141 force." "article141_scope",
  row "article13-amendment" "Does Article 13 directly test an Article 368 amendment?"
    (check (decide (article13 .article368Amendment .outstanding = .outsideArticle13)) .article13Excluded)
    "Article 13(4) expressly excludes amendments made under Article 368 from this Article. The classification leaves review under the basic-structure doctrine open."
    [constitution] "Changing the instrument to an ordinary post-Constitution law produces an open Article 13 question until the Part III assessment is supplied." "art368_outside_article13",
  row "bond-event-scope" "Can an encashment be reportable when the purchase falls outside the window?"
    (classifyPair (reportNorm .bondPurchase true 20190412 20240215)
      (reportNorm .bondEncashment false 20190412 20240215))
    "Paragraph 219(b) addresses purchases and paragraph 219(c) addresses encashments. Opposite answers for two event types can coexist."
    [bonds, bondsReproduced] "For a purchase on 10 April 2019 encashed on 13 April, only the encashment falls within the modeled reporting window." "purchase_versus_encashment",
  row "bond-period" "Does the disclosure direction cover purchases before 12 April 2019?"
    (classifyPair (reportNorm .bondPurchase true 20190412 20240215)
      (reportNorm .bondPurchase false 20190401 20190411))
    "The purchase-reporting interval begins on 12 April 2019. The comparison covers the duty under this direction alone."
    [bonds, marchOrder] "The last day of the comparison interval, 11 April 2019, precedes the first covered day." "reporting_window_boundary",
  row "hypothetical-opposition" "What would a genuinely opposing instruction look like?"
    (classifyPair (reportNorm .bondPurchase true 20190412 20240215)
      (reportNorm .bondPurchase false 20190412 20190412))
    "This is a synthetic boundary test. Adding a hypothetical denial of the same duty for the same category on 12 April creates a possible tension. No actual rival authority is asserted."
    [bonds] "The engine finds the common date 12 April 2019 and the same purchase setting. Judicial resolution would require another source." "overlap_is_only_a_candidate"
]

/-! The pair checker exports the Cartesian product of a finite register. Explanations
identify the scope of a denial (e.g. no duty *under this direction*) and distinguish
the date of a historical interpretive question from the dates on which a court sat. -/
structure RegisteredNorm where
  id : String
  title : String
  authority : Authority
  description : String
  deriving Lean.ToJson

inductive EntryId where
  | courtPrivacy | mpPrivacy | kharakPrivacy
  | purchaseIn | encashmentIn | purchaseBefore | purchaseAfter | hypotheticalPurchaseDenial
  | reasonableSpeechRestriction | unreasonableSpeechRestriction
  | registeredFamilyPromise | unregisteredFamilyPromise
  deriving DecidableEq, Repr

private def entryId : EntryId → String
  | .courtPrivacy => "puttaswamy-privacy"
  | .mpPrivacy => "mp-sharma-privacy"
  | .kharakPrivacy => "kharak-singh-privacy"
  | .purchaseIn => "adr-purchases"
  | .encashmentIn => "adr-encashments"
  | .purchaseBefore => "adr-purchases-before"
  | .purchaseAfter => "adr-purchases-after"
  | .hypotheticalPurchaseDenial => "example-no-purchase-report"
  | .reasonableSpeechRestriction => "art19-reasonable-defamation-law"
  | .unreasonableSpeechRestriction => "art19-unreasonable-defamation-law"
  | .registeredFamilyPromise => "contract25-registered"
  | .unregisteredFamilyPromise => "contract25-unregistered"

private def registerDetails (key : EntryId) : RegisteredNorm :=
  let id := entryId key
  match key with
  | .courtPrivacy => ⟨id, "Puttaswamy · constitutional privacy", privacy,
      "Nine-judge answer on 24 August 2017. The Constitution protects privacy as an intrinsic part of Article 21 and other Part III freedoms."⟩
  | .mpPrivacy => ⟨id, "M P Sharma · privacy proposition reviewed", privacy,
      "Earlier denial of constitutional privacy as identified in clause (i) of the 2017 operative order. The comparison date is the reference decision."⟩
  | .kharakPrivacy => ⟨id, "Kharak Singh · privacy proposition reviewed", privacy,
      "Earlier denial identified in clause (ii) of the 2017 operative order. The comparison is confined to that proposition as considered on 24 August 2017."⟩
  | .purchaseIn => ⟨id, "ADR · purchases inside the reporting period", bondsReproduced,
      "Paragraph 219(b) required SBI to report purchases from 12 April 2019 through 15 February 2024."⟩
  | .encashmentIn => ⟨id, "ADR · encashments inside the reporting period", bondsReproduced,
      "Paragraph 219(c) required SBI to report bond encashments by political parties during the reporting period."⟩
  | .purchaseBefore => ⟨id, "ADR · purchases before the first covered day", bondsReproduced,
      "The example takes purchases on 1–11 April 2019. Paragraph 219(b) imposes no purchase-reporting duty for those transactions."⟩
  | .purchaseAfter => ⟨id, "ADR · purchases after the reporting period", bondsReproduced,
      "The example takes 16 February 2024, outside the purchase-reporting interval. This comparison describes the temporal scope, without assuming a lawful purchase then."⟩
  | .hypotheticalPurchaseDenial => ⟨id, "Hypothetical · deny reporting on the opening day", bondsReproduced,
      "Synthetic test for comparison with paragraph 219(b). Assume a rival direction excludes purchases on 12 April 2019. The linked judgment supplies only the actual direction."⟩
  | .reasonableSpeechRestriction => ⟨id, "Article 19(2) · reasonable defamation law", constitution,
      "Assume a restriction on a citizen’s speech is imposed by law, relates to defamation and is reasonable. This conditional example passes the clause (2) screen."⟩
  | .unreasonableSpeechRestriction => ⟨id, "Article 19(2) · unreasonable defamation law", constitution,
      "Assume the same legal ground but a finding of unreasonableness. The restriction fails the clause (2) screen."⟩
  | .registeredFamilyPromise => ⟨id, "Contract Act §25(1) · registered family promise", contractAct,
      "Assume a written, registered promise between near relations made on account of their natural love and affection. This agreement without consideration satisfies the first exception."⟩
  | .unregisteredFamilyPromise => ⟨id, "Contract Act §25(1) · unregistered family promise", contractAct,
      "Assume the same facts apart from registration. This example fails the first exception. Other exceptions and legal bases remain outside the comparison."⟩

private def entries : List EntryId :=
  [.courtPrivacy, .mpPrivacy, .kharakPrivacy, .purchaseIn, .encashmentIn,
   .purchaseBefore, .purchaseAfter, .hypotheticalPurchaseDenial,
   .reasonableSpeechRestriction, .unreasonableSpeechRestriction, .registeredFamilyPromise, .unregisteredFamilyPromise]

private def encoded : EntryId → Norm
  | .courtPrivacy => privacyPositionAtReference true
  | .mpPrivacy | .kharakPrivacy => privacyPositionAtReference false
  | .purchaseIn => reportNorm .bondPurchase true 20190412 20240215
  | .encashmentIn => reportNorm .bondEncashment true 20190412 20240215
  | .purchaseBefore => reportNorm .bondPurchase false 20190401 20190411
  | .purchaseAfter => reportNorm .bondPurchase false 20240216 20240216
  | .hypotheticalPurchaseDenial => reportNorm .bondPurchase false 20190412 20190412
  | .reasonableSpeechRestriction => ⟨.speechRestriction, .citizensSpeech, [.reasonableDefamationLaw],
      withinArticle19_2 ⟨true, true, .defamation⟩, 20260910, 20260910⟩
  | .unreasonableSpeechRestriction => ⟨.speechRestriction, .citizensSpeech, [.unreasonableDefamationLaw],
      withinArticle19_2 ⟨true, false, .defamation⟩, 20260910, 20260910⟩
  | .registeredFamilyPromise => ⟨.familyPromiseException, .agreementWithoutConsideration,
      [.writtenRegisteredFamilyPromise], section25_1 true true true true, 20260910, 20260910⟩
  | .unregisteredFamilyPromise => ⟨.familyPromiseException, .agreementWithoutConsideration,
      [.writtenUnregisteredFamilyPromise], section25_1 true false true true, 20260910, 20260910⟩

private def earlierPrivacyCase : EntryId → Option Precedent
  | .mpPrivacy => some .mpSharma
  | .kharakPrivacy => some .kharakSingh
  | _ => none

private def historicalDisposition (x y : EntryId) : Option Classification :=
  let prior :=
    if x = .courtPrivacy then earlierPrivacyCase y
    else if y = .courtPrivacy then earlierPrivacyCase x
    else none
  prior.map (fun p => privacyDisposition p .deniesConstitutionalPrivacy)

private def dayLabel (day : Nat) : String :=
  let pad (n : Nat) := if n < 10 then "0" ++ toString n else toString n
  toString (day / 10000) ++ "-" ++ pad ((day / 100) % 100) ++ "-" ++ pad (day % 100)

private def subjectLabel : Subject → String
  | .constitutionalOrder => "constitutional protection of privacy in India"
  | .bondPurchase => "SBI’s duty to report an electoral-bond purchase"
  | .bondEncashment => "SBI’s duty to report an electoral-bond encashment"
  | .citizensSpeech => "a restriction on a citizen’s speech"
  | .agreementWithoutConsideration => "the first section 25 exception for a promise without consideration"

private def settingLabel : Setting → String
  | .ordinary => "the issue as stated"
  | .reasonableDefamationLaw => "a reasonable restriction under defamation law"
  | .unreasonableDefamationLaw => "an unreasonable restriction under defamation law"
  | .writtenRegisteredFamilyPromise => "a written and registered promise in the stated family circumstances"
  | .writtenUnregisteredFamilyPromise => "a written but unregistered promise in the stated family circumstances"

private def periodLabel (norm : Norm) : String :=
  if norm.startDay = norm.endDay then dayLabel norm.startDay
  else dayLabel norm.startDay ++ " to " ++ dayLabel norm.endDay

structure PairResult where
  left : String
  right : String
  classification : String
  witness : String
  explanation : String
  deriving Lean.ToJson

def compareEntries (x y : EntryId) : PairResult :=
  let a := encoded x
  let b := encoded y
  let base (k : Classification) (w e : String) : PairResult :=
    ⟨entryId x, entryId y, classificationLabel k, w, e⟩
  match compareNorms a b with
  | .opposed day _ =>
    let witness := "Common issue on " ++ dayLabel day ++ " · " ++ subjectLabel a.subject ++ "."
    match historicalDisposition x y with
    | some .limitedOverruling => base .limitedOverruling witness
        "The nine-judge operative order expressly resolves this opposition. Its effect here is confined to the earlier denial that the Constitution protects privacy."
    | _ => base .possibleTension witness
        "The modeled propositions give opposite answers for a common subject and day. The register contains no judgment resolving this hypothetical pair."
  | .differentIssue => base .outsideSubject
      ("One proposition addresses " ++ subjectLabel a.subject ++ ". The other addresses " ++ subjectLabel b.subject ++ ".")
      "The legal questions differ."
  | .differentScope =>
    let detail := if a.subject == b.subject
      then "Compare " ++ String.intercalate ", " (a.circumstances.map settingLabel) ++
        " with " ++ String.intercalate ", " (b.circumstances.map settingLabel) ++ "."
      else "Compare " ++ subjectLabel a.subject ++ " with " ++ subjectLabel b.subject ++ "."
    base .outsideSubject detail "The propositions apply to different subjects or modeled factual settings."
  | .disjointPeriods => base .outsideTime (periodLabel a ++ " compared with " ++ periodLabel b ++ ".")
      "No calendar day satisfies both time conditions for this subject."
  | .compatible => base .compatible
      ("Both give the same answer for " ++ subjectLabel a.subject ++ " on " ++ dayLabel (max a.startDay b.startDay) ++ ".")
      "Agreement on this question leaves other propositions in each authority open."

structure PairExport where
  norms : List RegisteredNorm
  pairs : List PairResult
  deriving Lean.ToJson

def pairExport : PairExport :=
  ⟨entries.map registerDetails, entries.flatMap (fun x => entries.map (compareEntries x))⟩

theorem historical_and_hypothetical_oppositions_are_distinct :
    (compareEntries .mpPrivacy .courtPrivacy).classification = classificationLabel .limitedOverruling ∧
    (compareEntries .courtPrivacy .kharakPrivacy).classification = classificationLabel .limitedOverruling ∧
    (compareEntries .purchaseIn .hypotheticalPurchaseDenial).classification =
      classificationLabel .possibleTension := by decide

end NyayLean.Conflicts
