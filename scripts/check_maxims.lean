import NyayLean.Maxims

open NyayLean.Maxims

def main : IO Unit := do
  let chapters ← IO.ofExcept chapterHeadings
  let alphabet ← IO.ofExcept alphabeticalEntries
  unless chapters.size == 105 && alphabet.size == 618 do
    throw <| IO.userError "unexpected edition count"
  for id in ["broom-p113", "broom-p279", "broom-p588", "broom-p938"] do
    unless chapters.any (fun entry => entry.id == id) do
      throw <| IO.userError s!"missing linked maxim {id}"
  IO.println s!"Decoded {chapters.size} principal headwords and {alphabet.size} alphabetical OCR entries."
