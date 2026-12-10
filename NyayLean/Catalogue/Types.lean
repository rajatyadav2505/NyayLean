import Lean.Data.Json
import Lean.Elab.Deriving.FromToJson

namespace NyayLean.Catalogue

/-- The unit that was observed. In particular an archive member is an indexed
file and need not correspond one-to-one with a decision. -/
inductive RecordKind where
  | centralAct
  | stateOrUTAct
  | centralDirectoryEntry
  | centralAssent
  | jurisdictionIndex
  | actCollection
  | repealDirectoryEntry
  | landmarkListing
  | recentJudgmentListing
  | recentOrderListing
  | archivePartition
  | archiveMember
  deriving Repr, DecidableEq

/-- A count and fingerprint of a bounded input. Consult the source's coverage
report for dates, pagination and retrieval failures. -/
structure Collection where
  id : String
  kind : RecordKind
  inventoryPath : String
  coveragePath : String
  scope : String
  count : Nat
  inventorySha256 : String
  coverageSha256 : String
  deriving Repr, DecidableEq

/-- One row emitted by the Python bridge. The source row is retained in
`metadata` so that source-specific citation or archive fields stay accessible. -/
structure SourceRow where
  collection : String
  id : String
  title : String
  url : String
  metadata : Lean.Json
  deriving Lean.FromJson

/-- This predicate only checks that the fields needed to find a record exist.
Source authenticity, legal force and the content of a holding require separate
evidence. -/
def SourceRow.hasLocator (row : SourceRow) : Bool :=
  !row.id.trim.isEmpty && !row.title.trim.isEmpty &&
    (row.url.startsWith "https://" || row.url.startsWith "http://")

/-- An index reference with a known collection and a structurally valid locator.
The type carries no statement of legal force or judicial interpretation. -/
structure Reference where
  collection : Collection
  row : SourceRow
  belongs : row.collection = collection.id
  located : row.hasLocator = true

def resolve (collections : List Collection) (row : SourceRow) : Except String Reference := do
  let some collection := collections.find? (fun c => c.id == row.collection)
    | throw s!"unknown collection {row.collection}"
  if h₁ : row.collection = collection.id then
    if h₂ : row.hasLocator = true then
      return ⟨collection, row, h₁, h₂⟩
    else
      throw s!"missing source locator for {row.collection}/{row.id}"
  else
    throw "collection mismatch"

end NyayLean.Catalogue
