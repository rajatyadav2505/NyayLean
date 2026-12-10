import NyayLean.Catalogue
import Std.Data.HashSet
import Std.Data.HashMap

open NyayLean.Catalogue

/-- Verify the JSON-lines stream produced by scripts/catalogue.py. Each
(collection, id) pair may appear once, and each count must match its snapshot. -/
def main : IO Unit := do
  let directory ← IO.ofExcept chronologicalDirectory
  unless directory.length == 860 &&
      (directory.filter (fun row => row.annotation == .markedSpent)).length == 14 &&
      (directory.filter (fun row => row.annotation == .partialInvalidation)).length == 1 do
    throw (IO.userError "unexpected chronological directory annotations")
  let stdin ← IO.getStdin
  let mut seen : Std.HashSet (String × String) := {}
  let mut counts : Std.HashMap String Nat := {}
  let mut lineNo := 0
  repeat
    let line ← stdin.getLine
    if line.isEmpty then break
    lineNo := lineNo + 1
    let result := do
      let json ← Lean.Json.parse line
      let row : SourceRow ← Lean.fromJson? json
      resolveSnapshot row
    match result with
    | .error message =>
      throw (IO.userError s!"record {lineNo}: {message}")
    | .ok ref =>
      let key := (ref.collection.id, ref.row.id)
      if seen.contains key then
        throw (IO.userError s!"duplicate key {ref.collection.id}/{ref.row.id}")
      seen := seen.insert key
      counts := counts.insert ref.collection.id (counts.getD ref.collection.id 0 + 1)
  for collection in snapshot do
    let actual := counts.getD collection.id 0
    if actual != collection.count then
      throw (IO.userError s!"{collection.id}: expected {collection.count}, read {actual}")
  IO.println s!"Lean checked {lineNo} catalogue references in {snapshot.length} collections."
