import Std

namespace NyayLean.Catalogue

/-- A publisher's historical annotation. It describes what the dated source
records about an Act, without deciding the law governing a later dispute. -/
inductive DirectoryAnnotation where
  | unassessed | markedSpent | reportedRepeal | reportedInvalidation | partialInvalidation
  deriving Repr, DecidableEq

def DirectoryAnnotation.parse : String → Option DirectoryAnnotation
  | "unassessed" => some .unassessed
  | "source_marks_spent" => some .markedSpent
  | "source_notes_repeal" => some .reportedRepeal
  | "source_notes_invalidation" => some .reportedInvalidation
  | "source_notes_partial_invalidation" => some .partialInvalidation
  | _ => none

structure CentralDirectoryRow where
  serial : Nat
  title : String
  year : Nat
  actNumber : String
  pdfPage : Nat
  annotation : DirectoryAnnotation
  deriving Repr

private def parseDirectoryRow (line : String) : Except String CentralDirectoryRow := do
  let [serial, title, year, number, page, note] := line.splitOn "\t"
    | throw "invalid chronological directory columns"
  let some i := serial.toNat? | throw s!"invalid serial {serial}"
  let some y := year.toNat? | throw s!"invalid year at {serial}"
  let some p := page.toNat? | throw s!"invalid page at {serial}"
  let some a := DirectoryAnnotation.parse note | throw s!"unknown annotation at {serial}"
  return ⟨i, title, y, number, p, a⟩

/-- All 860 lines of the chronological directory ending with Act 37 of 2025.
Location-specific savings, subsequent amendments and later enactments require
their own sources. Each row retains its printed page and serial. -/
def chronologicalDirectory : Except String (List CentralDirectoryRow) :=
  (((include_str "../../data/legislative_directory/chronological.tsv").splitOn "\n").drop 1
    |>.filter (fun line => !line.isEmpty)).mapM parseDirectoryRow

end NyayLean.Catalogue
