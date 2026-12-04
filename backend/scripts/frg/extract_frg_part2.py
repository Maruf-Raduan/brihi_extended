#!/usr/bin/env python3
"""
Build rice dose dataset from FRG-2024 pages 51-100 (book pp.36-85).

Usage: python3 -I extract_frg_part2.py <FRG_51-100.pdf>

Source pages (file page = book page - 35):
  Rice dose tables         book p.72-75  (file 37-40)
  Application rules        book p.47-50, 72-75, 61
  Fragile ecosystems       book p.70-71 (haor, char, barind, coastal, hill)
The transcription below was typed from the page images; this script then re-parses the PDF
text layer and fails if any cell differs, and flags class ranges that are not contiguous
(those are inconsistencies in the guide itself and are kept as printed).
"""
import csv, json, re, subprocess, sys, pathlib

PDF = sys.argv[1]
OUT = pathlib.Path(".")
SRC = "Fertilizer Recommendation Guide-2024, BARC"
CLASSES = ["Optimum", "Medium", "Low", "Very low"]
NUTR = ["N", "P", "K", "S", "Zn"]

# table_id: (season, yield goal, tolerance, book page, OF t/ha printed, varieties, LIV list, rows)
# rows: class -> "N|P|K|S|Zn" exactly as printed (hyphen for any dash; '-' alone = no recommendation printed)
T = {
 "boro-7.5": ("Boro", 7.5, 0.75, 72, 2,
   ["BRRI dhan29","BRRI dhan58","BRRI dhan89","BRRI dhan92","BRRI dhan96","Bangabandhu dhan100","BRRI dhan102","Binadhan-14","Binadhan-18","Binadhan-24","Binadhan-25"], [],
   {"Optimum":"0-58|0-6|0-40|0-6|-","Medium":"59-116|7-12|41-80|7-12|0.0-1.3","Low":"117-174|13-18|81-120|13-18|1.4-2.6","Very low":"175-232|19-24|121-160|19-24|2.7-3.9"}),
 "boro-6.0": ("Boro", 6.0, 0.6, 72, 2,
   ["BRRI dhan28","BRRI dhan50","BRRI dhan63","BRRI dhan67","BRRI dhan81","BRRI dhan84","BRRI dhan86","BRRI dhan88","Binadhan-8","Binadhan-10"], [],
   {"Optimum":"0-46|2|0-32|0-5|0","Medium":"47-92|6-10|33-64|6-10|0-1.0","Low":"93-138|11-15|65-96|11-15|1.1-2.0","Very low":"138-184|16-20|97-128|16-20|2.1-3.0"}),
 "aus-5.0": ("Aus", 5.0, 0.5, 73, None,
   ["BRRI dhan48","BRRI dhan82","BRRI dhan85","BRRI dhan98","BRRI dhan106","Binadhan-21"], [],
   {"Optimum":"0-24|0-4|0-22|0-3|-","Medium":"25-48|5-8|23-44|4-6|0.0-0.7","Low":"49-72|9-12|45-66|7-9|0.8-1.4","Very low":"73-96|13-16|67-88|10-12|1.5-2.1"}),
 "aus-4.0": ("Aus", 4.0, 0.4, 73, None,
   ["BRRI dhan27","BRRI dhan83","Binadhan-19"], [],
   {"Optimum":"0-21|0-3|0-19|0-2.5|-","Medium":"22-42|4-6|20-38|2.6-5.0|0.0-0.5","Low":"43-63|7-9|39-57|5.1-7.5|0.6-1.0","Very low":"64-84|10-12|58-75|7.8-10|1.1-1.5"}),
 "taman-6.0": ("T.Aman", 6.0, 0.6, 73, None,
   ["BRRI dhan72","BRRI dhan73","BRRI dhan87","BRRI dhan93","BRRI dhan94","BRRI dhan95","BRRI dhan103","Binadhan-16","Binadhan-17","Binadhan-22","Binadhan-23"], [],
   {"Optimum":"0-30|0-5|0-27|0-4|-","Medium":"31-60|6-10|28-54|5-8|0-0.9","Low":"61-90|11-15|55-81|9-12|1.0-1.8","Very low":"91-120|16-20|82-108|13-16|1.9-2.7"}),
 "taman-5.0": ("T.Aman", 5.0, 0.5, 74, None,
   ["BR22","BR23","BRRI dhan30","BRRI dhan33","BRRI dhan46","BRRI dhan49","BRRI dhan51","BRRI dhan52","BRRI dhan62","BRRI dhan70","BRRI dhan71","BRRI dhan75","BRRI dhan76","BRRI dhan77","BRRI dhan78","BRRI dhan79","Binadhan-7","Binadhan-11","Binadhan-12","Binadhan-15","Binadhan-16","Binadhan-17","Binadhan-20"], [],
   {"Optimum":"0-24|0-4|0-22|0-3|-","Medium":"25-48|5-8|23-44|4-6|0.0-0.7","Low":"49-72|9-12|45-66|7-9|0.8-1.4","Very low":"73-96|13-16|67-88|10-12|1.5-2.1"}),
 "taman-4.0": ("T.Aman", 4.0, 0.4, 74, None,
   ["BRRI dhan34","BRRI dhan90","Binadhan-12","Binadhan-13"], [],
   {"Optimum":"0-19|0-3|0-18|0-2.5|-","Medium":"20-38|4-6|19-36|2.6-5.0|0.0-0.7","Low":"39-57|7-9|37-54|5.1-7.5|0.8-1.4","Very low":"58-76|10-12|55-72|7.6-10|1.5-2.1"}),
 "taman-3.0": ("T.Aman", 3.0, 0.3, 74, None,
   ["BR5","Binadhan-9"], ["Kataribhog","Kalijira","Chinigura"],
   {"Optimum":"0-18|0-2.5|0-16|0-2.5|-","Medium":"19-36|2.6-5.0|17-32|2.6-5.0|0.0-0.6","Low":"37-54|5.1-7.5|33-48|5.1-7.5|0.7-1.2","Very low":"55-72|7.6-10|49-64|7.6-10|1.3-1.8"}),
 "baman-2.5": ("B.Aman", 2.5, 0.25, 75, None,
   ["BRRI dhan91"], ["LIV under broadcast culture"],
   {"Optimum":"0-12|0-2.5|0-10|0-2|-","Medium":"13-24|2.6-5.0|11-20|3-4|0.0-0.5","Low":"25-36|5.1-7.5|21-30|5-6|0.6-1.0","Very low":"37-48|7.6-10|31-40|7-8|1.1-1.5"}),
}
# Printed anomalies, kept as printed (found by the contiguity check below)
NOTES = {
 ("boro-6.0","Optimum","P"): "Printed as the single value '2'; the other classes step by 5 (6-10, 11-15, 16-20), so '0-5' may have been intended. Kept as printed.",
 ("boro-6.0","Optimum","Zn"): "Printed as '0' (other tables print a dash for no Zn recommendation at Optimum).",
 ("boro-6.0","Very low","N"): "Printed as '138-184' but Low ends at 138; pattern (47-92, 93-138) suggests 139-184 was intended. Kept as printed.",
 ("aus-4.0","Very low","S"): "Printed as '7.8-10' but Low ends at 7.5; neighbouring tables use 7.6-10. Kept as printed.",
}

def rng(s):
    s = s.strip()
    if s == "-": return None, None
    if "-" in s:
        a, b = s.split("-", 1); return float(a), float(b)
    return float(s), float(s)

# ---- check A: re-parse text layer and compare every cell ----
txt = subprocess.run(["pdftotext","-f","37","-l","40","-layout",PDF,"-"],capture_output=True,text=True,check=True).stdout
txt = txt.replace("–","-").replace("—","-")
txt = txt.split("WHEAT")[0]
parsed, cur_season, cur_yg, order = {}, None, None, []
for line in txt.splitlines():
    s = line.strip()
    m = re.fullmatch(r"(Boro|Aus|T\. Aman|B\. Aman) rice", s)
    if m: cur_season = m.group(1).replace(". ", "."); continue
    m = re.search(r"Yield Goal\s*:\s*([\d.]+)", line)
    if m:
        cur_yg = float(m.group(1)); key = f"{cur_season.lower().replace('.','').replace(' ','')}-{cur_yg:.1f}"
        parsed[key] = {}; order.append(key); continue
    m = re.match(r"^\s*(Optimum|Medium|Low|Very low)\s+(.*)$", line)
    if m and order:
        toks = re.split(r"\s{2,}", m.group(2).strip())
        parsed[order[-1]][m.group(1)] = toks
mism = 0
assert set(parsed) == set(T), f"table sets differ: {sorted(set(parsed)^set(T))}"
for tid, tab in T.items():
    for c in CLASSES:
        mine = tab[7][c].split("|")
        theirs = parsed[tid][c][:5]
        theirs = ["-" if t == "-" else t for t in theirs]
        if mine != theirs:
            mism += 1; print(f"MISMATCH {tid} {c}: typed {mine} vs text layer {theirs}")
print(f"Check A (typed vs PDF text layer): {sum(len(t[7]) for t in T.values())*5} cells, {mism} mismatching rows")
assert mism == 0

# ---- check B: contiguity of class ranges ----
print("Check B: class ranges that are not contiguous (guide's own inconsistencies):")
flag = 0
for tid, tab in T.items():
    for i, n in enumerate(NUTR):
        prev = None
        for c in CLASSES:
            lo, hi = rng(tab[7][c].split("|")[i])
            if prev is not None and lo is not None:
                gap = round(lo - prev[1], 3)
                if gap not in (0.1, 1.0):
                    flag += 1; print(f"  {tid:10s} {n:2s} {prev[0]} ends {prev[1]} -> {c} starts {lo} (gap {gap})")
            if lo is not None: prev = (c, hi)
print(f"  {flag} flagged; each is covered by a note in the CSV" if flag else "  none")

# ---- write long-format dose table ----
dose_rows = []
for tid, (season, yg, tol, page, of, vars_, liv, rows) in T.items():
    for c in CLASSES:
        vals = rows[c].split("|")
        for n, v in zip(NUTR, vals):
            lo, hi = rng(v)
            dose_rows.append({"table_id":tid,"season":season,"yield_goal_t_ha":yg,"yield_goal_tolerance":tol,
               "nutrient":n,"soil_class":c,"dose_min_kg_ha":"" if lo is None else lo,"dose_max_kg_ha":"" if hi is None else hi,
               "dose_as_printed":v if v != "-" else "(dash: none printed)",
               "organic_fertilizer_t_ha_as_printed":(of if (of and c=="Optimum" and n=="N") else ""),
               "source_book_page":page,"note":NOTES.get((tid,c,n),"")})
F = list(dose_rows[0].keys())
with open(OUT/"frg2024_rice_dose_table.csv","w",newline="",encoding="utf-8") as f:
    w = csv.DictWriter(f,F); w.writeheader(); w.writerows(dose_rows)

# ---- varieties ----
usage = {}
for tid,(season,yg,tol,page,of,vars_,liv,rows) in T.items():
    for v in vars_ + liv: usage.setdefault(v, []).append(tid)
var_rows = []
for tid,(season,yg,tol,page,of,vars_,liv,rows) in T.items():
    for v in vars_ + liv:
        var_rows.append({"table_id":tid,"season":season,"yield_goal_t_ha":yg,"variety":v,
          "variety_type":"LIV (local improved)" if v in liv else "HYV/modern (as listed)",
          "also_listed_in":"; ".join(t for t in usage[v] if t != tid),"source_book_page":page})
with open(OUT/"frg2024_rice_varieties.csv","w",newline="",encoding="utf-8") as f:
    w = csv.DictWriter(f,list(var_rows[0].keys())); w.writeheader(); w.writerows(var_rows)
multi = {v:t for v,t in usage.items() if len(t) > 1}
print("Varieties listed under more than one yield goal:", multi)

# ---- rules (paraphrased, rice-relevant) ----
RULES = [
 ("rule-boro-basal","Boro","timing","Apply all P, K, S and Zn as basal during final land preparation; S and Zn may instead be topdressed if deficiency symptoms appear.",72),
 ("rule-boro-light-k","Boro","K split","On light-textured soils apply half of the K as basal and the other half together with the last N topdressing.",72),
 ("rule-rice-n-split","Boro; rice in general","N split","Transplanted rice: apply N in three equal splits - first at final land preparation or just after seedling establishment, second at early/rapid tillering, third 5-7 days before panicle initiation (PI). Broadcast and mix into the soil promptly. The general section (p.48) excludes B. Aman from this three-split rule.",72),
 ("rule-rice-n-direct","Boro; rice in general","N split (direct seeded)","Direct-seeded or broadcast rice culture: apply fertilizer N in two equal splits - basal and at maximum tillering - and mix into the soil promptly.",72),
 ("rule-usg","Boro","urea super granule","About 30% of urea-N is saved with USG/UMG. Example for a 150 kg N/ha dose: 110 kg N/ha as 2.7 g urea briquettes and the remaining 40 kg N/ha as prilled urea topdressing one week before PI.",73),
 ("rule-aman-aus-method","Aus; T.Aman","method cross-reference","The T. Aman table for yield goal 4.0 t/ha says to follow the application method on 'page 76'. In the book, page 76 is the maize section, so the reference looks mistaken; the rice methods are on p.72 and p.48. No separate Aus method is printed.",74),
 ("rule-seedbed","All rice","seedbed","Seedbed normally needs no fertilizer. On low-fertility soil manure at 2 kg/m2 can be used. For S deficiency apply gypsum at 10 g/m2 as topdressing. Yellowing from cold injury in Boro seedbeds is not cured by N or S; cover the seedbed with transparent polythene.",75),
 ("rule-p-zn-timing","All crops","P and Zn timing","Apply phosphate 1-2 days before final land preparation and zinc during final land preparation. Do not mix Zn and P fertilizers in storage.",48),
 ("rule-k-s-mg-b","All crops","K S Mg B timing","Apply the full dose of K, S, Mg and B as basal at final land preparation. On coarse-textured soils K may be split: half at final land preparation, half at rapid tillering.",48),
 ("rule-topdress-moist","All crops","topdressing","Topdress under moist soil conditions and mix thoroughly into the soil as soon as possible. The general principles list also says urea should not be applied to soil with standing water.",48),
 ("rule-n-loss","All crops","N rationale","More than 60% of applied N is lost, so urea is applied at the full rate to every crop. For T. Aman the N rate can be cut by 25-30 kg/ha if 12-15 t of dhaincha green biomass is incorporated, or by 8-10 kg/ha if grain-legume stover (e.g. mungbean) is incorporated.",49),
 ("rule-p-residual","Rice patterns","P residual","Plant uptake of P is only 15-25% of the amount added, so for the second and third crops in a pattern the P rate for rice and jute can be reduced by 40-50%.",49),
 ("rule-k-maintenance","All crops","K rationale","K should be applied as a maintenance dose even when soil K is at optimum. K can be reduced 20-40% in subsequent crops if 2-4 t/ha of crop residues are incorporated.",49),
 ("rule-s-wetland","Rice","S rationale","Wetland rice should receive the full dose of S. In 3-rice patterns the 2nd and 3rd crops receive 50% S. Rabi crops after T. Aman get 50% S except oilseed, maize, potato and vegetables (full S).",49),
 ("rule-mg-rice","Rice","Mg","Mg is not needed for wetland rice. If dolomitic lime is used to raise soil pH, Mg fertilizer is not needed for three years.",50),
 ("rule-zn-rice","Rice","Zn rationale","Zn is low in calcareous and wetland rice soils; apply Zn to rice in calcareous AEZs 10, 11, 12 and 13. In rice-rice patterns give the full Zn dose to the first crop and 50% to the second. No Zn is needed for a rabi crop after T. Aman that received full Zn.",50),
 ("rule-manure","All crops","organic manure","When cowdung, poultry manure, bioslurry or compost is used, deduct its nutrient content from the chemical fertilizer rate, assuming 50% mineralization. INM rule (p.61): nutrient needed from fertilizer A = total crop need B minus supply from manure C.",50),
 ("rule-rainfed","Rice","rainfed","Under rainfed conditions rice yield may fall by about 15%, and all recommended nutrients (N, P, K, S, Mg, Zn, B) should be reduced by 25% compared with the irrigated recommendation.",50),
 ("rule-azolla","Rice","azolla","Azolla supplies roughly 25-40 kg N/ha in wetland rice. Apply 3-4 t/ha to standing water 1-2 weeks after transplanting; after 2-3 weeks drain and incorporate it.",47),
 ("rule-table-classes","Rice","table scope","The rice tables list only the Optimum, Medium, Low and Very low classes. High and Very high classes have no printed dose; per Table 2 no crop response is expected there.",72),
]
with open(OUT/"frg2024_rules.csv","w",newline="",encoding="utf-8") as f:
    w = csv.writer(f); w.writerow(["id","season_or_crop","topic","rule_text_en_paraphrased","source_book_page"])
    for r in RULES: w.writerow(r)

# ---- fragile ecosystems (book p.70-71; Delta Plan regions from p.33) ----
ECO = [
 ("char","Char ecosystem","Sedimentation land of the Padma, Meghna and Brahmaputra-Jamuna systems, about 916,894 ha. Greatest spread in Jamalpur, then Kurigram; coastal chars mostly in Noakhali, Patuakhali, Bhola. Problems: unstable land, coarse texture, low water holding and nutrient capacity, erosion, flooding. Cropping intensity about 145%. Main crops maize, groundnut, mustard, sesame, vegetables.",["Rangpur","Mymensingh"],"Rangpur and Dhaka region (Delta Plan)",70),
 ("haor","Haor ecosystem","Wetland basins in the north-east, about 873,524 ha. Core area in Sunamganj, Habiganj, Moulvibazar and Sylhet; also Kishoreganj, Netrokona and Brahmanbaria. Under water from June to November. Problems: flash floods, strong soil acidity, heavy texture, nutrient deficiency. Cropping intensity about 133%; mainly single-cropped Boro rice, with T. Aman, mustard and vegetables in some areas. Fertilizer recommendations are in section 8 under AEZ 20 and 21.",["Sylhet","Mymensingh"],"Sylhet and Mymensingh region (Delta Plan)",70),
 ("barind","Barind ecosystem","About 2,776,330 ha across greater Dinajpur and Rangpur (Rangpur division) and Pabna, Rajshahi, Bogura, Joypurhat, Naogaon. Covers AEZ 25, 26 and 27. Hard clay soil, drought, heat stress, declining groundwater, low rainfall; AEZ 26 is more constrained than 25 and 27. Fertilizer recommendations are in section 8 under AEZ 25, 26 and 27.",["Rangpur"],"Rajshahi region (Delta Plan)",70),
 ("coastal","Coastal ecosystem","Spread over 19 southern districts: Jashore, Narail, Gopalganj, Shariatpur, Chandpur, Satkhira, Khulna, Bagerhat, Pirojpur, Jhalakati, Barguna, Barishal, Patuakhali, Bhola, Laxmipur, Noakhali, Feni, Chattogram and Cox's Bazar. Constraints: tidal surge, cyclones, acid sulphate soils (Sundarbans, Chakaria), waterlogging, salinity (EC above 4 dS/m, rising in dry months and peaking in March-April), heavy soils, low fertility. Cropping intensity about 127%; rice (Boro and T. Aman), vegetables, sunflower, sesame, watermelon, mungbean. Fertilizer recommendations are in section 8 under AEZ 13.",["Khulna","Feni"],"Khulna and Barishal region (Delta Plan)",71),
 ("hill","Hill ecosystem","About 1,836,605 ha (12.7% of the country) in Chattogram, Sylhet and Mymensingh divisions; AEZ 29. Constraints: steep slopes, erosion, deforestation, jhum cultivation, limited irrigation, soil acidity, low organic matter. Cropping intensity about 129%. Rice (T. Aus, T. Aman, Boro), cowpea, vegetables, sugarcane grown at the foot of hills. Fertilizer recommendations are in section 8 under AEZ 29.",["Sylhet","Mymensingh","Feni"],"Chattogram Hill Tracts (Delta Plan)",71),
]
with open(OUT/"frg2024_ecosystems.csv","w",newline="",encoding="utf-8") as f:
    w = csv.writer(f); w.writerow(["ecosystem","title","summary_paraphrased","relevant_target_regions","delta_plan_region","source_book_page"])
    for k,t,s,r,d,p in ECO: w.writerow([k,t,s,"; ".join(r),d,p])

# ---- RAG documents ----
docs = []
for tid,(season,yg,tol,page,of,vars_,liv,rows) in T.items():
    parts = []
    for c in CLASSES:
        v = rows[c].split("|")
        parts.append(f"{c}: " + ", ".join(f"{n} {x if x != '-' else 'none'}" for n,x in zip(NUTR,v)))
    vtxt = ", ".join(vars_) + (f"; LIV: {', '.join(liv)}" if liv else "")
    anomalies = " ".join(n for (t,c,nu),n in NOTES.items() if t == tid)
    docs.append({"id":f"rice-{tid}","type":"rice_dose_table","text":
      f"FRG-2024 rice recommendation (book p.{page}): {season} rice, yield goal {yg} +/- {tol} t/ha. Varieties: {vtxt}. "
      f"Nutrient recommendation in kg/ha by soil-test class (a range per class): " + " | ".join(parts) + "."
      + (f" Organic fertilizer {of} t/ha is printed in the table." if of else "")
      + " High and Very high classes have no printed dose."
      + (f" Printing notes: {anomalies}" if anomalies else ""),
      "metadata":{"table_id":tid,"season":season,"yield_goal_t_ha":yg,"varieties":vars_+liv,"source_book_page":page,"source":SRC}})
for r in RULES:
    docs.append({"id":r[0],"type":"rule","text":f"FRG-2024 {r[1]} - {r[2]}: {r[3]}","metadata":{"season_or_crop":r[1],"topic":r[2],"source_book_page":r[4],"source":SRC}})
for k,t,s,r,d,p in ECO:
    docs.append({"id":f"eco-{k}","type":"ecosystem","text":f"FRG-2024 {t}: {s} (Delta Plan hotspot: {d}).",
      "metadata":{"ecosystem":k,"relevant_target_regions":r,"source_book_page":p,"source":SRC}})
with open(OUT/"frg2024_rag_part2.jsonl","w",encoding="utf-8") as f:
    for d in docs: f.write(json.dumps(d,ensure_ascii=False)+"\n")

# merge with part 1
p1 = [json.loads(l) for l in open(OUT/"frg2024_rag_part1.jsonl",encoding="utf-8")]
with open(OUT/"frg2024_rag_all.jsonl","w",encoding="utf-8") as f:
    for d in p1 + docs: f.write(json.dumps(d,ensure_ascii=False)+"\n")
ids = [d["id"] for d in p1+docs]; assert len(ids) == len(set(ids)), "duplicate ids"
print(f"Wrote {len(docs)} part-2 docs; merged total {len(ids)} docs in frg2024_rag_all.jsonl")
