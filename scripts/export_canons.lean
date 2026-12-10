import NyayLean.MaxwellCanons
import Lean

open NyayLean.MaxwellCanons

private def evidence : Evidence → String
  | .yes => "yes"
  | .no => "no"
  | .unknown => "unresolved"

private def day : Option Nat → String
  | some n => toString n
  | none => "unknown"

private def nameOfImplement : Implement → String
  | .handcart => "handcart"
  | .wheelbarrow => "wheelbarrow"
  | .luggageTrolley => "luggage trolley"
  | .powerDrill => "power drill"

private def sense : Sense → String
  | .ordinary => "ordinary usage"
  | .technical => "established trade usage"
  | .unresolved => "field of usage disputed"

private def reachLabel : Reach → String
  | .prospective => "No intention to reach a completed earlier transaction appears in the text or scheme."
  | .unknown => "The transitional clause is missing from the record."
  | .extendsFrom n => s!"The transitional clause expressly covers transactions from day {n}."

private def facts : Question → List String
  | .ordinary context delivered ordinaryMin tradeMin =>
    ["A fictional instrument requires delivery of a ‘ton’.",
     s!"The shipment weighs {delivered} kg.",
     s!"The stipulated ordinary threshold is {ordinaryMin} kg. The settled trade threshold is {tradeMin} kg.",
     "Applicable context: " ++ sense context]
  | .whole service consent =>
    ["Clause 3 permits electronic notice. Clause 8 requires the recipient’s consent to electronic service.",
     "The notice used an authorized electronic channel: " ++ evidence service,
     "The recipient consented: " ++ evidence consent]
  | .harmony lo hi =>
    ["Both clauses govern filing the same application. The bounds are inclusive.",
     "The first clause permits filing from day " ++ day lo ++ ".",
     "The second clause permits filing through day " ++ day hi ++ "."]
  | .special covered displaced =>
    ["An earlier rule exempts named emergency carriers. A later rule charges carriers a fee.",
     "This carrier falls in the earlier special class: " ++ evidence covered,
     "The later text or its necessary scheme displaces the exemption: " ++ evidence displaced]
  | .retro start event reach =>
    ["The provision imposes a new substantive levy when a sale closes.",
     s!"The provision commences on day {start}.",
     "The sale closed on day " ++ day event ++ ".", reachLabel reach]
  | .ejusdem listed candidate narrows =>
    ["A fictional rule lists " ++ String.intercalate ", " (listed.map nameOfImplement) ++ ", followed by ‘other equipment’.",
     "Proposed class: hand-propelled load carriers.",
     "Unlisted item: " ++ nameOfImplement candidate,
     "The wording and setting support limiting the residual phrase to that class: " ++ evidence narrows]
  | .defect text remedy otherText otherRemedy =>
    ["Earlier procedure left some filers unable to obtain proof of receipt. The amendment requires a written acknowledgment.",
     "Candidate reading fits the enacted wording: " ++ evidence text,
     "Candidate reading remedies the identified gap: " ++ evidence remedy,
     "Rival reading fits the wording: " ++ evidence otherText,
     "Rival reading remedies the gap: " ++ evidence otherRemedy]

private structure Example where
  label : String
  question : Question
  explanation : String

private def samples : List Example := [
  ⟨"Does the shipment meet the quantity term under the ordinary reading?", .ordinary .ordinary 1000 1000 1016,
    "At the stipulated metric threshold, 1,000 kg satisfies the clause."⟩,
  ⟨"Does the same shipment meet the settled trade meaning?", .ordinary .technical 1000 1000 1016,
    "The trade context makes the 1,016 kg threshold relevant. The same shipment falls short."⟩,
  ⟨"Does the shipment qualify while the field of usage is disputed?", .ordinary .unresolved 1000 1000 1016,
    "The readings give opposite answers. Evidence about the instrument’s field of use could resolve the difference."⟩,
  ⟨"Is service effective through the authorized channel with consent?", .whole .yes .yes,
    "Taking the permission and the condition together gives each clause work to do."⟩,
  ⟨"Does using the authorized channel suffice after the recipient refused consent?", .whole .yes .no,
    "Clause 8 supplies a further condition. The channel satisfies clause 3 alone."⟩,
  ⟨"Is electronic service effective when consent is disputed?", .whole .yes .unknown,
    "The same statutory reading makes the evidence of consent decisive."⟩,
  ⟨"Can both filing clauses operate on their common boundary?", .harmony (some 10) (some 10),
    "Day 10 satisfies both clauses. A one-day intersection is enough to answer the compatibility question."⟩,
  ⟨"Can both clauses operate when the minimum exceeds the maximum?", .harmony (some 11) (some 10),
    "No filing day satisfies both. Priority, amendment or another textual qualification would need separate analysis."⟩,
  ⟨"Can compatibility be established without the second deadline?", .harmony (some 10) none,
    "The missing upper limit could leave a common day or exclude every day."⟩,
  ⟨"Does the earlier exemption protect the named emergency carrier?", .special .yes .no,
    "The later fee can operate for other carriers while preserving the specific exemption."⟩,
  ⟨"Does the earlier exemption survive an express charge on emergency carriers?", .special .yes .yes,
    "The later rule specifically reaches the very class that enjoyed the exemption."⟩,
  ⟨"Does the exemption extend to a carrier outside the named class?", .special .no .no,
    "Preserving a special rule leaves its original class boundary in place."⟩,
  ⟨"Does the exemption apply while class membership is disputed?", .special .unknown .no,
    "The surviving exemption supplies the rule. Membership still needs proof."⟩,
  ⟨"Does the temporal rule reach a sale completed on commencement day?", .retro 100 (some 100) .prospective,
    "The taxable event occurs on the first day the hypothetical levy operates."⟩,
  ⟨"Does that rule reach an otherwise identical sale one day earlier?", .retro 100 (some 99) .prospective,
    "A charge on this completed transaction would change the earlier sale’s substantive consequences."⟩,
  ⟨"Does an express lookback cover a sale on its first day?", .retro 100 (some 90) (.extendsFrom 90),
    "The enacted reach includes day 90. This example tests textual reach only."⟩,
  ⟨"Does the same lookback reach a sale one day before its cutoff?", .retro 100 (some 89) (.extendsFrom 90),
    "The clause extends backwards only to day 90."⟩,
  ⟨"Does the presumption resolve the missing transition text?", .retro 100 (some 99) .unknown,
    "The event predates commencement. A missing clause could expressly cover it."⟩,
  ⟨"Does the class reading include an unlisted luggage trolley?", .ejusdem [.handcart, .wheelbarrow] .luggageTrolley .yes,
    "The trolley shares the load-carrying and hand-propelled features of both named items."⟩,
  ⟨"Does the same class reading include a power drill?", .ejusdem [.handcart, .wheelbarrow] .powerDrill .yes,
    "The drill has a different function. The nominated class supplies a boundary."⟩,
  ⟨"Does a mixed list establish this hand-carrier analogy?", .ejusdem [.handcart, .powerDrill] .luggageTrolley .unknown,
    "A drill is among the listed examples. This proposed genus cannot account for the list, so other readings remain open."⟩,
  ⟨"Does the analogy decide inclusion when the text expressly uses ‘equipment of any kind’?", .ejusdem [.handcart, .wheelbarrow] .powerDrill .no,
    "The premise for limiting the residual phrase fails. The full reach of the broader wording must be examined directly."⟩,
  ⟨"Does a copy issued to the filer better address the proof-of-receipt gap?", .defect .yes .yes .yes .no,
    "Both readings fit the hypothetical term ‘acknowledgment’. A registry-only entry gives the filer no usable proof."⟩,
  ⟨"Does the same defect support replacing a written acknowledgment with an oral assurance?", .defect .no .yes .yes .yes,
    "Even stipulating that an oral assurance would solve the practical problem, the legislature chose a written remedy."⟩,
  ⟨"Does the defect choose between two equally effective written acknowledgments?", .defect .yes .yes .yes .yes,
    "A paper receipt and a signed electronic receipt each give proof on the stipulated facts. The identified mischief leaves the choice open."⟩,
  ⟨"Can the historical argument succeed before its proposed remedy is shown to work?", .defect .yes .unknown .yes .no,
    "The gap in the old practice is known. The connection between the proposed reading and the remedy still needs evidence."⟩
]

private def resultLabel : Result → String
  | .supports => "Supports the proposed reading"
  | .rebuts => "Counters the proposed reading"
  | .unresolved => "Missing or disputed premise"
  | .noPreference => "This canon does not distinguish the readings"

private structure Row where
  principleId : String
  label : String
  inputs : List String
  result : String
  explanation : String
  deriving Lean.ToJson

private def render (e : Example) : Row :=
  ⟨e.question.principleId, e.label, facts e.question, resultLabel e.question.evaluate, e.explanation⟩

-- Replay every scenario used by the public export. Rows and conclusions remain in register order.
example : samples.map (fun s => s.question.evaluate) =
    [.supports, .rebuts, .unresolved, .supports, .rebuts, .unresolved, .supports, .rebuts,
     .unresolved, .supports, .rebuts, .rebuts, .unresolved, .supports, .rebuts, .supports,
     .rebuts, .unresolved, .supports, .rebuts, .noPreference, .noPreference, .supports, .rebuts,
     .noPreference, .unresolved] := by decide

def main : IO Unit := IO.println (Lean.toJson (samples.map render)).compress

