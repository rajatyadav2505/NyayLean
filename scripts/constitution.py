"""Build navigable references to the official constitutional index; printed status is retained."""
import csv
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
D = ROOT / "data/constitution"
PDF = json.loads((D/"edition.json").read_text())["url"]
NJAC = "https://api.sci.gov.in/jonew/courtnic/or/2015/439/or_108399.pdf"
PRIVACY = "https://www.api.sci.gov.in/supremecourt/2012/35071/35071_2012_Judgement_24-Aug-2017.pdf#page=546"
ELECTORAL = "https://webapi.sci.gov.in/supremecourt/2017/27935/27935_2017_1_1501_50573_Judgement_15-Feb-2024.pdf"
BNSS = "https://www.indiacode.nic.in/bitstream/123456789/20099/1/eng.pdf"
BNS = "https://www.indiacode.nic.in/bitstream/123456789/20062/1/a2023-45.pdf#page=108"


def build():
    with (D/"articles.tsv").open() as f:
        rows=list(csv.DictReader(f,delimiter="\t"))
    ids={r["article"] for r in rows}
    if len(ids)!=506 or len(rows)!=len(ids) or not all(str(i) in ids for i in range(1,396)):
        raise ValueError("Review the edition and article index together")
    edges=[]
    def edge(src, dst, kind, reason, url):
        entry = dict(source=src,target=dst,kind=kind,note=reason,url=url)
        if entry not in edges:
            edges.append(entry)
    for row in rows:
        # A heading citation is a discovery aid; it supplies no legal conclusion.
        for m in re.finditer(r"\barticles?\s+(\d{1,3}[A-Z-]*)(?:\s+(?:and|or)\s+(\d{1,3}[A-Z-]*))?",row["heading"],re.I):
            for key in m.groups():
                if key and key in ids:
                    edge("Art "+row["article"],"Art "+key,"Heading reference",
                         "The printed article heading cites the target. Read the operative clauses for its effect.",
                         PDF+"#page="+row["contents_pdf_page"])
    edge("Art 13","Art 368","Express exception","Article 13(4) addresses amendments made under Article 368. Basic-structure review remains a separate question.",PDF)
    for a in ("19","29","30"):
        edge("Art 15","Art "+a,"Clause cross-reference","Article 15(5) names Article 19(1)(g) and the minority-institution exception in Article 30(1). Article 15(4) references Article 29(2).",PDF)
    edge("Art 19","Art 19","Within one article","Clause (2) qualifies the clause (1)(a) speech right under specified conditions. A restriction still requires the legal and factual predicates of that clause.",PDF)
    edge("Art 20","BNS s 358","Temporal comparison","For pre-repeal conduct, compare the law and penalty at the time of the act with the IPC savings. The procedural regime is a separate inquiry.",BNS)
    edge("BNS s 358","BNSS s 531","Distinct legal questions","The first saves specified substantive effects. The second separately addresses pending proceedings.",BNSS)
    for a in ("124A","124B","124C"):
        edge("NJAC decision (2015)","Art "+a,"Judicial treatment","The contents retain the heading. The Court declared the 99th Amendment and NJAC Act void. The case order is essential when assessing legal force.",NJAC)
    for a in ("14","19"):
        edge("Electoral bonds (2024)","Art "+a,"Judicial treatment","Paragraph 216 distinguishes the informational-right holding from the ground for invalidating unlimited corporate contributions.",ELECTORAL)
    for src in ("M P Sharma • privacy proposition","Kharak Singh • privacy proposition"):
        edge("Puttaswamy (2017)",src,"Express overruling","The operative order overrules the earlier proposition denying constitutional protection to privacy. The scope is limited to what that order specifies.",PRIVACY)
    edge("Puttaswamy (2017)","Art 21","Constitutional interpretation","The nine-judge order locates privacy within Article 21 and other Part III freedoms.",PRIVACY)
    if len({(e['source'],e['target'],e['kind']) for e in edges})!=len(edges):
        raise ValueError("Duplicate cross-reference")
    for edge in edges:
        for label in (edge["source"],edge["target"]):
            if label.startswith("Art ") and label[4:] not in ids:
                raise ValueError(label)
    return {"edition":json.loads((D/"edition.json").read_text()),"articles":rows,"edges":edges}
