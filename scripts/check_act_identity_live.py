"""Recheck two specific India Code originals rejected in run 48506179840."""
import json
import subprocess
import sys
from pathlib import Path
from urllib.request import Request, build_opener

import act_texts as acts


# DSpace item IDs and original bitstream IDs recorded by the failing shards.
CASES = {
    "1f8ab025-e52d-4645-9480-656f825d4d50": {  # Bombay Rent-free Estates, XI of 1852
        "3601fbe0-34d7-4209-9422-f0af80fad247", "ca136bb9-288a-4b9b-983b-adf05e9fc1d8",
    },
    "959aa480-f7b1-4335-91b1-37d81993adb1": {  # Minority Educational Institutions, 2 of 2005
        "cbcc0aa9-14af-4c37-b650-8fc33b33aee4",
    },
}


def check(cache):
    inventory = acts.ROOT / "data/india_code/central_acts.jsonl"
    records = [json.loads(line) for line in inventory.read_text().splitlines()]
    rows = [row for row in records if row["id"] in CASES]
    if len(rows) != len(CASES) or {row["id"] for row in rows} != CASES.keys():
        raise ValueError("The two regression records must each occur once in the central inventory")
    opener = build_opener(acts.OfficialRedirect())

    def fetch(url):
        request = Request(acts.validate_official_url(url), headers={"User-Agent": acts.AGENT, "Accept-Encoding": "identity"})
        return opener.open(request, timeout=30)

    results = []
    for row in rows:
        item = row["id"]
        acts.collect_official(row, cache, fetch, refresh=True, ocr_languages="eng+hin")
        record = acts.read_json(cache / "records" / (acts.key_for(item) + ".json"))
        if record.get("source") != row:
            raise ValueError(f"{item}: receipt has the wrong source record")
        urls = {f"https://indiacode.gov.in/server/api/core/bitstreams/{bid}/content" for bid in CASES[item]}
        rejected = []
        for attachment in record["attachments"]:
            if attachment["original_url"] not in urls:
                continue
            if not acts.valid_copy(cache, attachment):
                raise ValueError(f"{item}: PDF size or SHA-256 disagrees with its acquisition receipt")
            identity = {"title": row["title"], "act_number": row["act_number"], "year": row["act_year"],
                        "enactment_date": row["enactment_date_as_catalogued"]}
            pdf = cache / "pdf" / (attachment["sha256"] + ".pdf")
            try:
                evidence = acts.check_title_page(pdf, identity, ocr_languages="eng+hin")
            except (ValueError, subprocess.SubprocessError) as error:
                rejected.append(f"{attachment['original_url']}: {error}")
                continue
            result = {"item": item, "original": attachment["original_url"], "bytes": attachment["bytes"],
                      "sha256": attachment["sha256"], "identity": evidence}
            results.append(result)
            print(json.dumps(result, ensure_ascii=False), flush=True)
            break
        else:
            raise ValueError(f"{item}: none of the previously rejected originals was verified. {rejected}")
    acts.save_json(cache / "verified-samples.json", results)


if __name__ == "__main__":
    check(Path(sys.argv[1]))
