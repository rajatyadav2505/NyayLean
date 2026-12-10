import NyayLean.Issues
import Lean

open NyayLean.Issues

private structure Check where
  entryId : String
  point : String
  day : Nat
  observation : Observation

/-- The input type is a legal reading of the linked authority, supplied by the editor.
The disposition and the temporal comparison are calculated by classifyAt. -/
private def checks : List Check := [
  ⟨"vaidya-injunction-discretion", "Interpretation of rule 2A", 20261202, vaidyaAtOrder .mayAlwaysMeansShall⟩,
  ⟨"vaidya-injunction-discretion", "Detention of the appellants", 20261202, vaidyaAtOrder .appellantsDetention⟩,
  ⟨"arbitration-stamping-interplay", "Question sent to seven judges", 20230926, ⟨20230926, .interpretiveReferral⟩⟩,
  ⟨"arbitration-stamping-interplay", "Referral court’s consideration of stamping", 20231213, ⟨20231213, .judicialResolutionOnPoint⟩⟩,
  ⟨"citation-672", "Directory citation and enacted schedule", 20261210, ⟨20261210, .indexDisagreesWithOperativeText⟩⟩,
  ⟨"bnss-unknown-pendency", "Pendency of the same proceeding", 20240701, ⟨20240701, .savingsDependsOnMissingFact⟩⟩,
  ⟨"repeal-659", "Day before the procedural transition", 20240630, ⟨20240223, .expressRepeal .entireAct (some 20240701)⟩⟩,
  ⟨"repeal-659", "Commencement of BNSS section 531", 20240701, ⟨20240223, .expressRepeal .entireAct (some 20240701)⟩⟩,
  ⟨"repeal-37", "Commencement of Telecommunications Act section 60", 20261210, ⟨20261210, .commencementSourceMissing⟩⟩
]

private def evidenceLabel : Evidence → String
  | .interpretiveReferral => "Interpretation referred by the Court"
  | .interimOrderForParties => "Interim order for the parties"
  | .judicialResolutionOnPoint => "Judicial resolution of the stated point"
  | .indexDisagreesWithOperativeText => "Directory and operative text disagree"
  | .savingsDependsOnMissingFact => "Saving depends on a missing fact"
  | .excludedByNamedCommencementNotice => "Named notification excludes the provision"
  | .commencementSourceMissing => "Commencement instrument unverified"
  | .expressRepeal .entireAct _ => "Express repeal of the entire Act"
  | .expressRepeal .namedProvisions _ => "Express repeal with specified scope"
  | .limitedPurposeShownExhausted => "Evidence that the Act’s limited purpose is exhausted"
  | .repealRecommended => "Recommendation to repeal"
  | .ageOrUnsupportedObsolescence => "Age or unsupported policy claim"

private def statusLabel : Status → String
  | .observationUnavailableOnDate => "Source unavailable on that date"
  | .referredAtOrder => "Question referred on the date of the order"
  | .interimReliefInCase => "Interim relief in this case"
  | .judiciallyResolvedOnPoint => "Question decided on this point"
  | .sourceDiscrepancy => "Discrepancy between sources"
  | .savingsRequiresFacts => "Applicability of savings requires case facts"
  | .outsideThisCommencementNotice => "Outside the named commencement notice"
  | .commencementUnverified => "Commencement unverified"
  | .repealEffectiveDateUnverified => "Repeal date unverified"
  | .repealScheduled .entireAct => "Whole-Act repeal scheduled"
  | .repealScheduled .namedProvisions => "Specified-scope repeal scheduled"
  | .expressRepealEffective .entireAct => "Whole-Act repeal effective, subject to savings"
  | .expressRepealEffective .namedProvisions => "Specified-scope repeal effective"
  | .spentPurpose => "Limited statutory purpose exhausted"
  | .reformRecommendation => "Recommendation for reform"
  | .noBasisForObsolescence => "Insufficient basis to establish obsolescence"

private structure Result where
  entryId : String
  point : String
  sourceDate : Nat
  asOf : Nat
  input : String
  effectDate : Option Nat
  result : String
  deriving Lean.ToJson

private def evaluate (c : Check) : Result :=
  let o := c.observation
  let effective := match o.evidence with
    | .expressRepeal _ day => day
    | _ => none
  ⟨c.entryId, c.point, o.recordedOn, c.day, evidenceLabel o.evidence, effective,
    statusLabel (classifyAt c.day o)⟩

open NyayLean.Statutes.TerritorialRepeals

private def territorialLabel : TerritorialEffect → String
  | .repealByThisAct => "Repealed in this territory by the specified enactment"
  | .continuanceUnaffected => "Continuance in this territory unaffected by this repeal"
  | .outsideReviewedScope => "Outside the territorial reach reviewed here"
  | .beforeCommencement => "Before commencement of the repealing provision"

private def indigoCheck (place : Territory) (placeName : String) (day : Nat) : Result :=
  ⟨"up-bengal-indigo-1836", "Effect in " ++ placeName, 20151218, day,
    "Uttar Pradesh Revenue Code section 230 and First Schedule, List A, entry 5", some 20160211,
    territorialLabel (indigoEffectOn day place)⟩

private def territorialChecks : List Result := [
  indigoCheck .uttarPradesh "Uttar Pradesh immediately before commencement" 20160210,
  indigoCheck .uttarPradesh "Uttar Pradesh on commencement" 20160211,
  indigoCheck .uttarakhand "Uttarakhand on commencement" 20160211,
  ⟨"maharashtra-city-bombay-municipal-supplementary-1888",
    "Effect of section 2 in Maharashtra, given its commencement", 20160824, 20261210,
    "Maharashtra Repealing Act section 2, Schedule entry 3, and territorial premise", none,
    territorialLabel (territorialEffect .cityOfBombayMunicipalSupplementary1888 .maharashtra true)⟩
]

private def augustTelecomCheck (id : String) : Result :=
  ⟨id, "Did S.O. 4616(E) commence section 60?", 20260821, 20260821,
    "Gazette of India, S.O. 4616(E), 21 August 2026", none,
    if commencedBy .aug2026 (.wholeSection 60) then "Commenced by this notification"
    else "Outside this notification, which commenced section 3(7)"⟩

-- Test the inputs used by the exporter, their mapped outputs, and the repeal boundary.
example : (checks.map evaluate).map Result.result = [
    "Question referred on the date of the order", "Interim relief in this case",
    "Question referred on the date of the order", "Question decided on this point",
    "Discrepancy between sources", "Applicability of savings requires case facts",
    "Whole-Act repeal scheduled", "Whole-Act repeal effective, subject to savings",
    "Commencement unverified"] := by decide

def main : IO Unit :=
  IO.println (Lean.toJson (checks.map evaluate ++ territorialChecks ++
    ["repeal-37", "repeal-92"].map augustTelecomCheck)).compress
