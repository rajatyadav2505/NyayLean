# Broom’s legal maxims (1874)

Herbert Broom’s *A Selection of Legal Maxims, Classified and Illustrated*, seventh American edition from the fifth London edition, was printed in Philadelphia in 1874. The title, edition and contents match the Cornell scan identified on the opening page. [Read the public scan](https://archive.org/details/cu31924022835551).

| File | Contents | Source locator |
| --- | --- | --- |
| [index.json](index.json) | All 105 chapter headings with normalized Latin or Law French and editorial English glosses | Contents on PDF pp. 19–22. Each heading also links to its verified text leaf. The bracketed page is the reference printed in the volume. |
| [alphabetical.json](alphabetical.json) | All thirteen pages of the separate alphabetical register, segmented into 618 OCR entries | PDF pp. 23–35, printed xvii–xxix. Entries can continue onto the next column or page. |
| [applications.json](applications.json) | Four conditional Indian applications with Supreme Court pinpoints and Lean declaration names | The source link opens the relevant judgment. |

Both lists include some of the same maxims. The alphabetical text retains the scan's OCR errors in Latin, numerals and citations. Consult the facsimile before quoting it. The author’s preface discusses how exceptions and factual context limit individual maxims. The four Indian applications distinguish court findings, statutory scope and discretionary consequences.

Run `python3 scripts/broom.py` to verify the registers. With Poppler installed, `python3 scripts/broom.py --pdf /path/to/the-scan.pdf` checks the exact edition hash and independently regenerates the alphabetical register from embedded word positions. The SHA-256 and numbering conventions appear in [source.json](source.json). `lake env lean --run scripts/check_maxims.lean` decodes both lists after `lake build`.
