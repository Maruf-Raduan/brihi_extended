#!/usr/bin/env python3
"""Parse hand-transcribed Chapter 8 rice patterns, cross-check against OCR rows, write CSV + RAG docs."""
import sys, json, csv, collections
RAW, OCR = "frg2024_ch8_patterns_raw.txt", sys.argv[1]
ocr = [r for p in sys.argv[1:] for r in json.load(open(p))["rows"]]
by_page = collections.defaultdict(list)
def f(x):
    try: return float(x)
    except: return None
for r in ocr:
    by_page[r["book_page"]].append(tuple(f(r[k]) for k in ("N","P","K","S","Mg","Zn","B")))
NUTS = ["N","P","K","S","Mg","Zn","B"]
VIS={161,163,164,170,171,172,174,175,185,186,187,188,189,190,191,192,193,194,195,196,197,198,199,200,201}  # pages where OCR dropped/merged cells; checked by eye against the page image
rows, pats, problems = [], [], []
for ln, line in enumerate(open(RAW, encoding="utf-8"), 1):
    line = line.rstrip("\n")
    if not line.strip() or line.startswith("#"): continue
    aez, pg, of, body = line.split("|", 3)
    aez, pg = int(aez), int(pg)
    pid = f"ch8-aez{aez}-p{pg}-{len(pats)+1:03d}"
    seq = []
    for part in body.split(";"):
        bits = part.split(":")
        if len(bits) == 2: seq.append((bits[0], bits[1], None, None))
        elif len(bits) == 4:
            vals = [None if v in ("-", "") else float(v) for v in bits[3].split(",")]
            if len(vals) != 7: problems.append(f"line {ln}: {len(vals)} values")
            seq.append((bits[0], bits[1], float(bits[2]), vals))
        elif len(bits) == 3: problems.append(f"line {ln}: bad part {part}")
    pats.append(dict(pattern_id=pid, aez=aez, book_page=pg, of_t_ha=of, sequence=[(s,c) for s,c,_,_ in seq]))
    for s, c, yg, vals in seq:
        if vals is None: continue
        hit = tuple(vals) in by_page[pg] or any(all(a == b or b is None or a is None for a, b in zip(vals, o)) and sum(1 for a,b in zip(vals,o) if a==b)>=5 for o in by_page[pg])
        rows.append(dict(pattern_id=pid, aez=aez, book_page=pg, season=s, crop=c, yield_goal_t_ha=yg,
                         **{n+"_kg_ha": v for n, v in zip(NUTS, vals)}, of_t_ha_pattern=of, ocr_crosscheck="ocr_match" if hit else ("visual_verified" if pg in VIS else "UNVERIFIED")))
# invariants: N constant per crop/yield goal (excluding AEZ 14)
inv = collections.defaultdict(set)
for r in rows:
    if r["aez"] != 14: inv[(r["crop"], r["yield_goal_t_ha"])].add(r["N_kg_ha"])
for k, v in inv.items():
    if len(v) > 1: problems.append(f"N varies for {k}: {sorted(v)}")
with open("frg2024_ch8_rice_patterns.csv", "w", newline="", encoding="utf-8") as fh:
    w = csv.DictWriter(fh, fieldnames=list(rows[0].keys())); w.writeheader(); w.writerows(rows)
print(len(pats), "patterns;", len(rows), "rice rows")
print("ocr match:", collections.Counter(r["ocr_crosscheck"] for r in rows))
print("problems:", problems)
for r in rows:
    if r["ocr_crosscheck"] == "UNVERIFIED": print("UNVERIFIED", r["aez"], r["book_page"], r["crop"], r["yield_goal_t_ha"], [r[n+"_kg_ha"] for n in NUTS])
json.dump(dict(patterns=pats), open("/tmp/ch8_pats.json", "w"))

# ---- RAG docs
ZNOTE={11:"Boro 7.5 t/ha N is printed 175 in this zone (174 elsewhere); kept as printed.",
 13:"S, Mg and B are printed as 0 for all rice rows in this zone.",
 14:"N doses are lower than other zones (Boro 116/92, T. Aman 60, B. Aman 24) as printed.",
 21:"Boro 7.5 t/ha N is printed 74 in this zone (174 in all other zones); probably a misprint of 174 but kept as printed - confirm with the guide's authors before use.",
 2:"Some rows print the season of the T. Aus crop as Rabi.",3:"Some rows print the season of the T. Aus crop as Rabi.",
 22:"A T. Aman row (K 53) is printed inside the vegetable block with OF 0; recorded as its own entry.",
 26:"Not a target zone; included for completeness.",24:"Not a target zone (St Martin's Island); included for completeness."}
docs=[]
byp=collections.defaultdict(list)
for p in pats: byp[p["aez"]].append(p)
rr=collections.defaultdict(list)
for r in rows: rr[r["pattern_id"]].append(r)
for aez,ps in sorted(byp.items()):
    pages=sorted({p["book_page"] for p in ps})
    lines=[]
    for p in ps:
        parts=[]
        for s_,c in p["sequence"]:
            m=[r for r in rr[p["pattern_id"]] if r["season"]==s_ and r["crop"]==c]
            if m:
                r=m[0]; g=lambda k:('-' if r[k] is None else format(r[k],'g')); parts.append(f"{s_} {c} (yield goal {r['yield_goal_t_ha']} t/ha): N {g('N_kg_ha')}, P {g('P_kg_ha')}, K {g('K_kg_ha')}, S {g('S_kg_ha')}, Mg {g('Mg_kg_ha')}, Zn {g('Zn_kg_ha')}, B {g('B_kg_ha')} kg/ha")
            else: parts.append(f"{s_} {c}")
        of=p["of_t_ha"] if p["of_t_ha"] not in ("","-") else "not printed"
        lines.append(f"[book p.{p['book_page']}, OF {of} t/ha] "+" -> ".join(parts))
    part = ""
    txt=(f"FRG-2024 Chapter 8, AEZ {aez}: location-specific fertilizer doses for rice-based cropping patterns (for farmers without a soil test){part}. "
         "Doses in kg/ha are for the stated yield goal (+/-10%); OF = organic fertilizer t/ha as printed for the pattern. Only patterns containing rice are listed; "
         "other crops are named without doses. "+(ZNOTE[aez]+" " if aez in ZNOTE else "")+" | ".join(lines))
    docs.append(dict(id=f"ch8-aez{aez}-rice-patterns",type="ch8_location_rice_patterns",text=txt,
                     metadata=dict(aez=aez,book_pages=pages,source="FRG-2024 Chapter 8",n_patterns=len(ps))))
with open("frg2024_rag_part3.jsonl","w",encoding="utf-8") as fh:
    for d in docs: fh.write(json.dumps(d,ensure_ascii=False)+"\n")
allp=[d for d in (json.loads(l) for l in open("frg2024_rag_part1.jsonl")) if d["type"]!="region_aez"]+[json.loads(l) for l in open("frg2024_rag_part5.jsonl")]+[json.loads(l) for l in open("frg2024_rag_part6.jsonl")]+[json.loads(l) for l in open("frg2024_rag_part2.jsonl")]+docs+[json.loads(l) for l in open("frg2024_rag_part4.jsonl")]
ids=[d["id"] for d in allp]; assert len(ids)==len(set(ids))
with open("frg2024_rag_all.jsonl","w",encoding="utf-8") as fh:
    for d in allp: fh.write(json.dumps(d,ensure_ascii=False)+"\n")
print(len(docs),"ch8 docs;",len(allp),"total docs")
