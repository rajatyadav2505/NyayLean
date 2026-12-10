"""Match the identity printed on an individual official Central Act rendition."""
import re
import unicodedata
from datetime import date

HINDI_MONTHS = (
    "जनवरी", "फरवरी|फ़रवरी", "मार्च", "अप्रैल", "मई", "जून", "जुलाई",
    "अगस्त|अगस्‍त", "सितंबर|सितम्बर", "अक्टूबर|अक्तूबर", "नवंबर|नवम्बर", "दिसंबर|दिसम्बर",
)


def title_words(text):
    return " ".join(re.findall(r"[a-z0-9]+", unicodedata.normalize("NFKC", text).lower()))


def roman(number):
    if not 0 < number <= 3999:
        return ""
    parts = []
    for value, symbol in ((1000, "M"), (900, "CM"), (500, "D"), (400, "CD"), (100, "C"),
                          (90, "XC"), (50, "L"), (40, "XL"), (10, "X"), (9, "IX"),
                          (5, "V"), (4, "IV"), (1, "I")):
        times, number = divmod(number, value)
        parts.append(symbol * times)
    return "".join(parts).lower()


def hindi_text(text):
    text = unicodedata.normalize("NFC", text).replace("\u200c", "").replace("\u200d", "")
    return " ".join(text.translate(str.maketrans("०१२३४५६७८९", "0123456789")).split())


# Each alternate printed heading is confined to one Act and a cited official
# edition. These are observed discrepancies between the heading and the index.
PRINTED_HEADINGS = {
    ("bombay rent free estates act", "11", "1852"): (
        "bomaby rent free estates act", "1852",
        "https://www.indiacode.nic.in/bitstream/123456789/19027/1/a1852-11.pdf#page=1"),
    ("national commission for minority educational institutes act", "2", "2005"): (
        "national commission for minority educational institutions act", "2004",
        "https://www.indiacode.nic.in/bitstream/123456789/1897/1/A2005-2.pdf#page=3"),
    ("all india institutes of medical science act", "25", "1956"): (
        "all india institutes of medical sciences act", "1956",
        "https://upload.indiacode.nic.in/showfile?actid=AC_CEN_12_13_00016_195625_1517807324129&filename=a1956-25.pdf&type=actfile#page=2"),
    ("drugs and magic remedies objectionable advertisement act", "21", "1954"): (
        "drugs and magic remedies objectionable advertisements act", "1954",
        "https://www.indiacode.nic.in/indiacode/bitstream/123456789/1412/1/A1954-21.pdf#page=4"),
}

# Official bilingual headings for affected records whose captured inventories
# contain only English. Record identity includes the English title and Act ID.
HINDI_TITLES = {
    ("general clauses act", "10", "1897"): ("साधारण खण्ड अधिनियम", "2328"),
    ("arms act", "54", "1959"): ("आयुध अधिनियम", "1398"),
    ("indian easements act", "5", "1882"): ("भारतीय सुखाचार अधिनियम", "2349"),
    ("environment protection act", "29", "1986"): ("पर्यावरण संरक्षण अधिनियम", "1876"),
}


def heading_windows(page, normalize):
    # Keep physical line boundaries so a partial title or a statutory citation
    # in the middle of a sentence cannot stand in for an enactment heading.
    lines = [line for raw in page.splitlines() if (line := normalize(raw))]
    for start in range(len(lines)):
        for end in range(start + 1, min(start + 7, len(lines)) + 1):
            window = " ".join(lines[start:end])
            if len(window) > 700:
                break
            yield window


def full_title(text, title, years):
    text = text.removeprefix("the ")
    return text == title or any(text == f"{title} {year}" for year in years)


def english_identity(page, title, number, year, enacted, title_year=None, *, central=True):
    numeral = roman(int(number))
    numeric = f"(?:0*{number}|{numeral})" if numeral else f"0*{number}"
    signature = re.compile(r"\b(?:(?:central )?act(?: no)?|no) " + numeric + " of " + year + r"(?P<note>[0-9]{0,2})(?![a-z0-9])")
    title_years = {title_year or year}
    variant = PRINTED_HEADINGS.get((title, number, year)) if central else None
    page_words = title_words(page)
    for block in heading_windows(page, title_words):
        for match in signature.finditer(block):
            before, after = block[:match.start()].strip(), block[match.end():].strip()
            heading = before or after
            exact = full_title(heading, title, title_years)
            known_variant = variant and full_title(heading, variant[0], {variant[1]})
            if not exact and not known_variant:
                continue
            evidence = {"language": "en", "matched": "Complete English heading and adjacent Act number and year",
                        "printed_heading": heading, "printed_identifier": match.group()}
            if known_variant or match.group("note"):
                if not enacted:
                    continue
                stamp = rf"\b0?{enacted.day}(?:st|nd|rd|th|d)? (?:of )?{enacted.strftime('%B').lower()} {enacted.year}\b"
                # A year with a footnote digit or a publisher's documented title
                # variant needs the full enactment date beside the signature.
                location = page_words.find(block)
                following = page_words[location + match.end():location + match.end() + 290]
                if not re.search(stamp, following):
                    continue
                evidence["enactment_date"] = enacted.isoformat()
            if known_variant:
                evidence["title_source"] = variant[2]
            return evidence
    return None


def hindi_words(text):
    return " ".join("".join(c if c.isalnum() or unicodedata.category(c).startswith("M")
                            else " " for c in hindi_text(text)).split())


def hindi_filename_title(filename):
    if not filename or not filename.lower().endswith(".pdf") or "/" in filename or "\\" in filename:
        return None
    title = hindi_words(filename[:-4])
    if re.fullmatch(r"[\u0900-\u097f ]+ अधिनियम(?: [0-9]{4})?", title):
        return title
    return None


def hindi_identity(page, number, year, enacted, title, title_source):
    if not title:
        return None
    expected = hindi_words(title)
    expected_core = re.sub(r" [0-9]{4}$", "", expected)
    title_year = expected.split()[-1] if re.search(r" [0-9]{4}$", expected) else year
    signature = re.compile(r"(?<![0-9])" + year + r" का अधिनियम (?:संख्यांक|संख्या|सं) 0*" + number + r"(?![0-9])")
    for block in heading_windows(page, hindi_words):
        for match in signature.finditer(block):
            heading = block[:match.start()].strip() or block[match.end():].strip()
            if not full_title(heading, expected_core, {title_year}):
                continue
            evidence = {"language": "hi", "matched": "Complete Hindi heading and adjacent Act number and year",
                        "printed_heading": heading, "printed_identifier": match.group(), "title_source": title_source}
            if enacted:
                month = "|".join(hindi_words(m) for m in HINDI_MONTHS[enacted.month-1].split("|"))
                stamp = rf"(?<![0-9])0?{enacted.day} (?:{month}) {enacted.year}(?![0-9])"
                words = hindi_words(page)
                start = words.find(block) + match.end()
                seen = re.search(stamp, words[start:start+190])
                if not seen:
                    continue
                evidence.update(printed_date=seen.group(), enactment_date=enacted.isoformat())
            return evidence
    return None


def verify_opening_text(text, identity, *, official_filename=None):
    number, year = str(identity["act_number"]), str(identity["year"])
    title = re.sub(r" (?:18|19|20)\d{2}$", "", title_words(identity["title"]).removeprefix("the "))
    if not title or not re.fullmatch(r"[0-9]+", number) or int(number) == 0 or not re.fullmatch(r"[0-9]{4}", year):
        raise ValueError("insufficient identity data for this official rendition")
    number = str(int(number))
    central = identity.get("jurisdiction", "central").casefold() == "central"
    enacted = date.fromisoformat(identity["enactment_date"]) if identity.get("enactment_date") else None
    title_year = re.search(r" (?:18|19|20)[0-9]{2}$", title_words(identity["title"]))
    hindi_title, source = identity.get("hindi_title"), "official Act record"
    if not hindi_title:
        if central and (known := HINDI_TITLES.get((title, number, year))) is not None:
            hindi_title, handle = known
            source = f"https://www.indiacode.nic.in/handle/123456789/{handle}"
        else:
            hindi_title = hindi_filename_title(official_filename or identity.get("official_filename"))
            source = "official ORIGINAL attachment filename"
    for page_no, page in enumerate(text.split("\f"), 1):
        evidence = None
        if identity.get("language") != "hi":
            evidence = english_identity(page, title, number, year, enacted,
                                        title_year.group().strip() if title_year else None, central=central)
        if not evidence and not identity.get("as_on") and identity.get("language") != "en":
            evidence = hindi_identity(page, number, year, enacted, hindi_title, source)
        if not evidence:
            continue
        if identity.get("as_on"):
            d = date.fromisoformat(identity["as_on"])
            stamp = rf"\bas on (?:the )?0?{d.day}(?:st|nd|rd|th)? {d.strftime('%B').lower()} {d.year}\b"
            if not re.search(stamp, title_words(text)):
                raise ValueError(f"opening pages do not confirm the reviewed consolidation date {d}")
        return {**identity, "matched_page": page_no, "evidence": evidence}
    raise ValueError(f"opening pages do not verify the title and Act {number} of {year}")


def match_pages(text, identity, *, official_filename=None):
    return verify_opening_text(text, identity, official_filename=official_filename)
