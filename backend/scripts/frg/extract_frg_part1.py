#!/usr/bin/env python3
"""
Build dataset tables from FRG-2024 PDF pages 1-50 (front matter, Ch.1-3).

Usage: python3 -I extract_frg_part1.py <path/to/FRG_pages_1-50.pdf>

Sources inside the PDF (PDF page = book page + 15):
  Table 2  critical-limit classes          book p.11  (PDF 26, image)  -> hand-transcribed
  Table 3  AEZ <-> district / land types   book p.13-18 (PDF 28-33, text) -> parsed + checked
  Sec 3.3  soil fertility status per AEZ   book p.20-32 (PDF 35-47, images) -> hand-transcribed,
           cross-checked against Table 3 land-type percentages
Administrative divisions are NOT from the FRG (general knowledge) and are labelled so.
"""
import csv, json, re, subprocess, sys, collections, pathlib

PDF = sys.argv[1]
OUT = pathlib.Path(".")
SRC = "Fertilizer Recommendation Guide-2024, BARC"

AEZ_NAMES = {
 1:"Old Himalayan Piedmont Plain", 2:"Active Tista Floodplain", 3:"Tista Meander Floodplain",
 4:"Karatoya-Bangali Floodplain", 5:"Lower Atrai Basin", 6:"Lower Punarbhaba Floodplain",
 7:"Active Brahmaputra-Jamuna Floodplain", 8:"Young Brahmaputra and Jamuna Floodplain",
 9:"Old Brahmaputra Floodplain", 10:"Active Ganges Floodplain", 11:"High Ganges River Floodplain",
 12:"Low Ganges River Floodplain", 13:"Ganges Tidal Floodplain", 14:"Gopalganj-Khulna Bils",
 15:"Arial Bil", 16:"Middle Meghna River Floodplain", 17:"Lower Meghna River Floodplain",
 18:"Young Meghna Estuarine Floodplain", 19:"Old Meghna Estuarine Floodplain",
 20:"Eastern Surma-Kushiyara Floodplain", 21:"Sylhet Basin", 22:"Northern and Eastern Piedmont Plains",
 23:"Chittagong Coastal Plain", 24:"St. Martin's Coral Island", 25:"Level Barind Tract",
 26:"High Barind Tract", 27:"North Eastern Barind Tract", 28:"Madhupur Tract",
 29:"Northern and Eastern Hills", 30:"Akhaura Terrace"}

DISTRICT_FIX = {"Dinajupur":"Dinajpur","Kishorganj":"Kishoreganj","Habigonj":"Habiganj","Sirajgonj":"Sirajganj",
 "Narshingdi":"Narsingdi","Laxmipur":"Lakshmipur","B. Baria":"Brahmanbaria","Cox`s Bazar":"Cox's Bazar",
 "Chattagram":"Chattogram","Barisal":"Barishal"}

# Administrative divisions: NOT in FRG; general knowledge, labelled as such in outputs.
DIVISIONS = {
 "Mymensingh":["Mymensingh","Jamalpur","Netrokona","Sherpur"],
 "Sylhet":["Sylhet","Moulvibazar","Habiganj","Sunamganj"],
 "Rangpur":["Rangpur","Dinajpur","Gaibandha","Kurigram","Lalmonirhat","Nilphamari","Panchagar","Thakurgaon"],
 "Khulna":["Khulna","Bagerhat","Chuadanga","Jashore","Jhenaidah","Kushtia","Magura","Meherpur","Narail","Satkhira"],
 "Dhaka":["Dhaka","Gazipur","Manikganj","Munshiganj","Narayanganj","Narsingdi","Tangail","Faridpur","Gopalganj","Madaripur","Rajbari","Shariatpur","Kishoreganj"],
 "Rajshahi":["Rajshahi","Bogura","Joypurhat","Naogaon","Natore","Chapai Nawabganj","Pabna","Sirajganj"],
 "Barishal":["Barishal","Barguna","Bhola","Jhalakati","Patuakhali","Pirojpur"],
 "Chattogram":["Chattogram","Bandarban","Brahmanbaria","Chandpur","Cumilla","Cox's Bazar","Feni","Khagrachhari","Lakshmipur","Noakhali","Rangamati"]}
DIV_OF = {d: v for v, ds in DIVISIONS.items() for d in ds}

# User's target regions: four divisions + Feni district
REGIONS = [("Mymensingh","ময়মনসিংহ","division",DIVISIONS["Mymensingh"]),
           ("Sylhet","সিলেট","division",DIVISIONS["Sylhet"]),
           ("Rangpur","রংপুর","division",DIVISIONS["Rangpur"]),
           ("Khulna","খুলনা","division",DIVISIONS["Khulna"]),
           ("Feni","ফেনী","district",["Feni"])]

# ---------------- Table 3 parser ----------------
LT = {"HL","MHL","MLL","LL","VLL","HS+WB"}
hdr_re  = re.compile(r'^\s*(\d{1,2})\.?\s+[A-Z]')
name_re = re.compile(r"([A-Z][A-Za-z\.`'’\-]*(?: [A-Za-z\.`'’\-]+)*)\s+(\d{2,5})(?=\s|$)")
lt_re   = re.compile(r'\b(HL|MHL|MLL|LL|VLL|HS\+WB)\s+(\d{1,3})\s*$')
area_re = re.compile(r'\((\d+)\s*ha\)')

txt = subprocess.run(["pdftotext","-f","28","-l","33","-layout",PDF,"-"],capture_output=True,text=True,check=True).stdout
aez_area, districts, landtypes = {}, [], collections.defaultdict(list)
cur = None
stop = False
for pi, page in enumerate(txt.split("\f")):
    book_page = 13 + pi
    for line in page.splitlines():
        if line.lstrip().startswith("*HL"):
            stop = True
        if stop: break
        m = hdr_re.match(line)
        if m and 1 <= int(m.group(1)) <= 30:
            cur = int(m.group(1))
        if cur is None: continue
        a = area_re.search(line)
        if a: aez_area[cur] = int(a.group(1))
        l = lt_re.search(line)
        if l: landtypes[cur].append((l.group(1), int(l.group(2))))
        for nm, num in name_re.findall(line):
            if nm in LT or nm in ("AEZ", "WB") or "Coral" in nm: continue  # "WB" is the tail of "HS+WB"
            districts.append((cur, DISTRICT_FIX.get(nm, nm), nm, int(num), book_page))

assert sorted(aez_area) == list(range(1,31)), f"AEZ areas parsed for {sorted(aez_area)}"
print(f"Parsed {len(districts)} AEZ-district rows, {sum(len(v) for v in landtypes.values())} land-type rows")

# check 1: district areas (x100 ha) vs AEZ total
print("\nCheck 1: sum of listed district areas vs AEZ total area")
for z in range(1,31):
    s = sum(d[3] for d in districts if d[0]==z) * 100
    if z == 24: continue
    r = s / aez_area[z]
    flag = "" if 0.97 <= r <= 1.03 else "  <-- review"
    print(f"  AEZ {z:2d}: listed {s:>8} ha / total {aez_area[z]:>8} ha = {r:5.3f}{flag}")
# check 2: land type % sums
print("\nCheck 2: land-type % sums")
for z in range(1,31):
    s = sum(p for _, p in landtypes[z])
    print(f"  AEZ {z:2d}: {s}" + ("" if 98 <= s <= 102 else "  <-- review"))

# ---------------- Section 3.3 soil fertility status (hand-transcribed from page images) ----------------
# aez|land type|extent%|pH range|OM|N|P|K|S|Ca|Mg|Zn|B|book page|note
SOIL = """
1|HL|58|4.3-5.6|L-M|VL-L|L-M|VL-L|VL-L|VL-L|VL-L|VL-L|VL-L|20|
1|MHL|34|4.5-6.1|L-M|VL-L|L-M|VL-L|VL-L|VL-L|VL-L|VL-L|VL-L|20|
2|MHL|72|4.4-6.3|VL-L|VL-L|VL-L|L-M|VL-L|VL-L|VL-L|VL-L|VL-L|21|
3|HL|35|3.6-6.6|L-M|VL-L|L-M|L-M|VL-L|L-M|L-M|VL-L|VL-L|21|
3|MHL|51|4.1-6.8|L-M|VL-L|L-M|L-M|VL-L|L-M|L-M|VL-L|VL-L|21|
4|HL|23|4.1-6.5|L-M|VL-L|L-M|L-M|L-M|L-M|L-M|VL-L|VL-L|22|
4|MHL|44|4.4-6.5|L-M|VL-L|VL-L|L-M|VL-L|L-M|L-M|L-M|VL-L|22|
4|MLL|14|4.3-6.5|L-M|VL-L|VL-L|L-M|L-M|L-M|L-M|L-M|VL-L|22|
5|MLL|21|4.2-6.5|L-M|VL-L|VL-L|L-M|VL-L|M-Opt|M-Opt|L-M|L-M|22|
5|LL|65|4.5-6.7|L-M|VL-L|VL-L|L-M|VL-L|M-Opt|M-Opt|L-M|L-M|22|
6|LL|60|4.8-7.8|L-M|VL-L|VL-L|L-M|L-M|Opt|Opt|L-M|L-M|22|
7|MHL|37|4.4-8.4|L-M|VL-L|VL-L|VL-L|VL-L|M-Opt|L-M|VL-L|VL-L|23|
7|MLL|20|4.8-8.3|VL-L|VL-L|VL-L|VL-L|VL-L|M-Opt|L-M|VL-L|VL-L|23|
8|HL|18|4.3-7.2|L-M|VL-L|VL-L|L-M|L-M|M-Opt|M-Opt|VL-L|VL-L|23|
8|MHL|42|4.5-7.4|L-M|VL-L|VL-L|L-M|VL-L|L-M|L-M|VL-L|VL-L|23|
8|MLL|19|4.6-7.6|L-M|VL-L|VL-L|L-M|VL-L|L-M|L-M|VL-L|VL-L|23|
9|HL|28|4.0-7.3|L-M|VL-L|VL-L|VL-L|VL-L|L-M|L-M|L-M|VL-L|23|
9|MHL|35|4.3-7.5|L-M|VL-L|VL-L|VL-L|VL-L|L-M|M-Opt|VL-L|VL-L|23|
9|MLL|20|4.4-7.6|L-M|VL-L|VL-L|VL-L|VL-L|L-M|M-Opt|VL-L|VL-L|23|
10|HL|12|6.5-8.3|L-M|VL-L|VL-L|L-M|VL-L|M-Opt|M-Opt|VL-L|VL-L|24|
10|MHL|33|5.9-8.3|L-M|VL-L|VL-L|L-M|VL-L|M-Opt|M-Opt|VL-L|VL-L|24|
10|MLL|18|5.8-8.5|L-M|VL-L|VL-L|L-M|VL-L|M-Opt|M-Opt|VL-L|VL-L|24|
11|HL|43|4.6-8.8|L-M|VL-L|VL-L|L-M|VL-L|Opt-H|Opt-H|VL-L|L-M|24|
11|MHL|32|4.8-8.9|L-M|VL-L|VL-L|L-M|VL-L|Opt-H|Opt-H|VL-L|L-M|24|
11|MLL|12|5.8-8.7|L-M|VL-L|VL-L|L-M|VL-L|Opt-H|Opt-H|VL-L|L-M|24|Zn printed as 'VL--L' in the guide; read as VL-L
12|HL|13|6.3-8.7|L-M|VL-L|VL-L|L-M|VL-L|Opt-H|Opt-H|VL-L|L-M|25|
12|MHL|29|5.5-8.5|L-M|VL-L|VL-L|L-M|VL-L|Opt-H|Opt-H|VL-L|L-M|25|
12|MLL|31|5.6-8.4|L-M|VL-L|VL-L|L-M|L-M|Opt-H|Opt-H|VL-L|L-M|25|
12|LL|14|5.8-8.0|L-M|VL-L|VL-L|L-M|L-M|Opt-H|Opt-H|VL-L|L-M|25|
13|MHL|78|5.1-7.9|L-M|VL-L|VL-L|L-M|Opt-H|Opt-H|Opt-H|VL-L|M-Opt|25|
14|MHL|13|4.6-7.6|Opt-H|L-M|VL-L|M-Opt|L-M|L-M|Opt|L-M|L-M|26|
14|MLL|41|4.5-7.6|H-VH|L-M|VL-L|M-Opt|L-M|L-M|H|L-M|L-M|26|
14|LL|28|4.4-7.2|H-VH|L-M|VL-L|M-Opt|L-M|M-Opt|H|L-M|L-M|26|
14|VLL|11|4.3-6.8|H-VH|L-M|VL-L|L-M|L-M|L-M|Opt|L-M|L-M|26|
15|MHL|13|5.6-7.3|H|L-M|L-M|L-M|M-Opt|Opt-H|Opt-H|M-Opt|M-Opt|26|
15|LL|73|5.4-6.9|H|L-M|L-M|L-M|Opt|Opt-H|Opt-H|M-Opt|M-Opt|26|Guide labels this row 'Medium lowland (73%)' and the first row 'Medium highland (13%)'; Table 3 gives MLL 13 / LL 73
16|MLL|29|4.4-6.6|L-M|VL-L|VL-L|VL-L|VL-L|M-Opt|M-Opt|L-M|L-M|26|
16|LL|25|4.2-6.5|L-M|VL-L|VL-L|L-M|VL-L|M-Opt|M-Opt|L-M|L-M|26|
16|VLL|11|4.5-5.7|L-M|VL-L|VL-L|L-M|L-M|M-Opt|M-Opt|L-M|L-M|26|
17|HL|14|5.3-6.7|L-M|L-M|L-M|L-M|L-M|M-Opt|Opt-H|L|L-M|27|
17|MHL|28|4.3-7.7|L-M|L-M|L-M|L-M|L-M|M-Opt|Opt-H|VL-L|L-M|27|
17|MLL|31|4.6-7.3|L-M|L-M|L-M|L-M|L-M|M-Opt|Opt-H|VL-L|L-M|27|
18|MHL|45|4.6-8.2|L-M|VL-L|VL-L|L-M|VL-L|Opt-H|Opt-H|VL-L|L-M|27|
19|MHL|24|4.2-7.6|L-M|VL-L|VL-L|VL-L|L-M|M-Opt|H-Opt|L-M|L-M|28|Table continues from the previous page without a title; assigned to AEZ 19 because land-type percentages match Table 3
19|MLL|33|4.6-7.4|L-M|VL-L|VL-L|VL-L|L-M|M-Opt|H-Opt|L-M|L-M|28|Same note as above
19|LL|21|4.6-6.5|M-Opt|L-M|VL-L|L-M|L-M|M-Opt|H-Opt|L-M|L-M|28|Same note as above
20|MHL|25|3.5-6.6|L-M|VL-L|VL-L|L-M|L-M|L-M|M-Opt|L-M|L-M|28|
20|MLL|20|3.8-6.3|L-M|VL-L|VL-L|L-M|L-M|L-M|M-Opt|L-M|L-M|28|
20|LL|36|3.6-6.9|L-M|L-M|VL-L|L-M|L-M|L-M|M-Opt|L-M|L-M|28|
21|MLL|19|4.5-6.0|L-M|VL-L|VL-L|L-M|M-Opt|L-M|M-Opt|L-M|L-M|28|
21|LL|43|4.6-6.5|L-M|VL-L|VL-L|L-M|M-Opt|L-M|M-Opt|L-M|VL-L|28|
21|VLL|32|4.6-6.6|L-M|VL-L|VL|L-M|L-M|L-M|M-Opt|L-M|VL-L|28|P printed as 'VL' in the guide; Table 3 gives VLL 23 (guide shows 32)
22|HL|33|3.9-6.5|L-M|VL-L|VL-L|VL-L|L-M|L-M|M-Opt|L-M|L-M|29|
22|MHL|31|3.8-6.8|L-M|VL-L|VL-L|VL-L|L-M|L-M|M-Opt|L-M|L-M|29|
22|MLL|16|3.8-6.4|L-M|VL-L|VL-L|L-M|L-M|L-M|M-Opt|L-M|L-M|29|
23|HL|17|4.0-6.5|L-M|VL-L|VL-L|L-M|L-M|M-Opt|M-Opt|VL-L|L-M|29|
23|MHL|43|4.2-6.4|L-M|VL-L|VL-L|L-M|L-M|M-Opt|M-Opt|L-M|L-M|29|
23|MLL|13|4.4-6.5|L-M|VL-L|VL-L|L-M|L-M|M-Opt|M-Opt|L-M|L-M|29|
24|HL|33|5.2-7.6|L-M|VL-L|VL-L|L-M|L-M|Opt-H|Opt-H|VL-L|Opt-H|30|
24|MHL|63|5.3-7.7|L-M|VL-L|VL-L|L-M|L-M|Opt-H|Opt-H|VL-L|Opt-H|30|
25|HL|30|4.1-6.4|L-M|VL-L|VL-L|L-M|VL-L|L-M|L-M|L-M|VL-L|30|
25|MHL|55|4.2-6.8|L-M|VL-L|VL-L|L-M|VL-L|VL-L|L-M|L-M|VL-L|30|
26|HL|93|4.3-7.1|L-M|VL-L|VL-L|L-M|VL-L|L-M|L-M|VL-L|VL-L|30|
27|HL|36|4.0-6.6|L-M|VL-L|VL-L|L-M|VL-L|L-M|M-Opt|VL-L|VL-L|31|
27|MHL|56|4.3-6.9|L-M|VL-L|VL-L|L-M|VL-L|L-M|M-Opt|VL-L|VL-L|31|
28|HL|56|3.7-6.7|L-M|VL-L|VL-L|L-M|VL-L|L-M|L-M|L-M|VL-L|31|
28|MHL|18|3.9-6.8|L-M|VL-L|VL-L|L-M|VL-L|L-M|L-M|L-M|VL-L|31|
29|HL|92|3.5-7.1|L-M|VL-L|VL-L|L-M|VL-L|VL-L|L-M|VL-L|L-M|31|
30|HL|55|4.8-6.3|L-M|VL-L|VL-L|L-M|VL-L|VL-L|L-M|L-M|L-M|32|
30|MHL|11|5.1-6.5|L-M|VL-L|VL-L|L-M|VL-L|L-M|L-M|L-M|L-M|32|
30|MLL|10|5.2-6.7|L-M|VL-L|VL-L|L-M|VL-L|L-M|L-M|L-M|L-M|32|
30|LL|15|5.3-6.4|L-M|VL-L|VL-L|L-M|VL-L|L-M|L-M|L-M|L-M|32|
"""
SOIL_COLS = ["aez_no","land_type","extent_pct","soil_ph_range","OM","N","P","K","S","Ca","Mg","Zn","B","source_book_page","note"]
soil_rows = []
for ln in SOIL.strip().splitlines():
    parts = ln.split("|")
    assert len(parts) == 15, ln
    soil_rows.append(dict(zip(SOIL_COLS, parts)))

# Deficiency statements as written in each AEZ narrative (book p.20-32)
DEF = {
 1:"Natural fertility moderate; low OM and rapid leaching of N, K, S, Ca and Mg; low CEC and buffering capacity.",
 2:"Deficiency of N, P, K, S, Ca, Mg, Zn and B is common.",
 3:"Deficiency of N, P, K, S, Ca, Mg, Zn and B is common.",
 4:"Deficiency of N, P, K, S, Ca, Mg, Zn and B is common.",
 5:"Deficiency of N, P, K, S, Zn and B is common.",
 6:"Mainly deficient in N, P, K and S.",
 7:"Deficiency of N, P, K, S, Zn and B is common.",
 8:"Mainly deficient in N, P, K, S, Zn and B.",
 9:"Mainly deficient in N, P, K, S, Zn and B.",
 10:"Generally deficient in N, P, S, B and Zn.",
 11:"Generally deficient in N, P, K, S, Zn and B.",
 12:"Mainly deficient in N, P, K, S, Zn and B (calcareous soils).",
 13:"Generally deficient in N, P, K and Zn; large areas affected by salinity; acid sulphate soils in parts.",
 14:"Generally deficient in P, S, Zn and B.",
 15:"Generally deficient in N, P and K.",
 16:"Generally deficient in N, P, K, S, Zn and B.",
 17:"Generally deficient in N, P, K, S, Zn and B.",
 18:"Except Ca and Mg, commonly deficient in N, P, K, S, Zn and B; partly saline in the dry season.",
 19:"Generally deficient in N, P, K, S, Zn and B.",
 20:"Commonly deficient in N, P, K, S, Ca, Zn and B.",
 21:"Generally deficient in N, P, K, Ca, Zn and B.",
 22:"Deficiency of N, P, K, S, Ca, Zn and B is generally found.",
 23:"Deficiency of N, P, K, S, Zn and B is generally found; seasonal salinity is the major constraint; acid sulphate soils in mangrove tidal floodplains.",
 24:"Generally deficient in N, P, K, S and Zn.",
 25:"Deficient in N, P, K, S, Ca, Mg, Zn and B.",
 26:"Deficient in N, P, K, S, Ca, Mg, Zn and B.",
 27:"Deficient in N, P, K, S, Ca, Zn and B.",
 28:"Generally deficient in N, P, K, S, Ca, Mg, Zn and B.",
 29:"Deficiencies of N, P, K, S, Ca, Mg, Zn and B are generally found.",
 30:"General fertility of the soil is very low."}

# check 3: soil-table extents vs Table 3 land-type percentages
print("\nCheck 3: soil-status land-type % vs Table 3")
bad = 0
for r in soil_rows:
    z, lt, pct = int(r["aez_no"]), r["land_type"], int(r["extent_pct"])
    t3 = dict(landtypes[z])
    if t3.get(lt) == pct:
        r["extent_check"] = "matches Table 3"
    else:
        bad += 1
        r["extent_check"] = f"differs: Table 3 lists {dict(landtypes[z])}"
        print(f"  AEZ {z} {lt} {pct}% -> Table 3 {t3}")
print(f"  {len(soil_rows)-bad}/{len(soil_rows)} rows match" )

# ---------------- write CSVs ----------------
def wcsv(name, fields, rows):
    with open(OUT/name, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fields); w.writeheader(); w.writerows(rows)

def coverage(z):
    s = sum(d[3] for d in districts if d[0]==z) * 100
    return round(s / aez_area[z], 3) if z != 24 else ""
wcsv("frg2024_aez.csv", ["aez_no","aez_name","area_ha","listed_district_area_vs_total","source_book_page"],
     [{"aez_no":z,"aez_name":AEZ_NAMES[z],"area_ha":aez_area[z],"listed_district_area_vs_total":coverage(z),
       "source_book_page":"13-18"} for z in range(1,31)])
wcsv("_archive_district_based/frg2024_aez_district.csv", ["aez_no","aez_name","district","district_as_printed","division_not_from_frg","area_00ha","source_book_page"],
     [{"aez_no":z,"aez_name":AEZ_NAMES[z],"district":d,"district_as_printed":raw,"division_not_from_frg":DIV_OF.get(d,""),
       "area_00ha":a,"source_book_page":bp} for z,d,raw,a,bp in districts])
wcsv("frg2024_aez_land_types.csv", ["aez_no","aez_name","land_type","extent_pct","source_book_page"],
     [{"aez_no":z,"aez_name":AEZ_NAMES[z],"land_type":lt,"extent_pct":p,"source_book_page":"13-18"}
      for z in range(1,31) for lt,p in landtypes[z]])
wcsv("frg2024_aez_soil_status.csv", SOIL_COLS+["aez_name","extent_check"],
     [{**r,"aez_name":AEZ_NAMES[int(r["aez_no"])]} for r in soil_rows])

# region -> AEZ (derived from Table 3 districts)
region_rows = []
for rname, rbn, level, dlist in REGIONS:
    per = collections.Counter()
    ds_by = collections.defaultdict(list)
    for z,d,raw,a,bp in districts:
        if d in dlist:
            per[z] += a; ds_by[z].append(d)
    tot = sum(per.values())
    for z, a in per.most_common():
        region_rows.append({"region":rname,"region_bn":rbn,"region_level":level,"aez_no":z,"aez_name":AEZ_NAMES[z],
            "listed_area_00ha_in_region":a,"share_of_region_listed_area_pct":round(100*a/tot,1),
            "districts_in_region":"; ".join(ds_by[z]),
            "mapping_status":"verified: FRG-2024 Table 3 (districts); division membership is administrative, not from FRG",
            "source_page":"13-18"})
wcsv("frg2024_region_aez.csv", list(region_rows[0].keys()), region_rows)
# regions file in the shape the dose builder expects
wcsv("frg2024_regions.csv", ["region","region_bn","aez_no","aez_name","mapping_status","source_page"],
     [{"region":r["region"],"region_bn":r["region_bn"],"aez_no":r["aez_no"],"aez_name":r["aez_name"],
       "mapping_status":"verified (Table 3)","source_page":"13-18"} for r in region_rows])

CLASSES = [("Very low","<= 75","25-50% of maximum expected yield without fertilization. High rate of fertilization is required."),
 ("Low","75.1-150","50-75% of maximum expected yield without fertilization. Modest to high rate of fertilization may be needed."),
 ("Medium","150.1-225","75-100% of maximum expected yield without fertilization. Low to medium rate of fertilization may be needed."),
 ("Optimum","225.1-300","Crop response to fertilization less expected."),
 ("High","300.1-375","Crop response to fertilization not expected."),
 ("Very high","> 375","Crop response to fertilization not expected, rather crop may be adversely affected by fertilization.")]
wcsv("frg2024_soil_classes.csv", ["soil_test_class","percent_of_critical_limit","expected_crop_response","source_book_page"],
     [{"soil_test_class":c,"percent_of_critical_limit":p,"expected_crop_response":e,"source_book_page":11} for c,p,e in CLASSES])

# ---------------- RAG documents ----------------
LTN = {"HL":"Highland","MHL":"Medium highland","MLL":"Medium lowland","LL":"Lowland","VLL":"Very lowland","HS+WB":"Homestead/water bodies"}
docs = []
for c, p, e in CLASSES:
    docs.append({"id":f"class-{c.lower().replace(' ','-')}","type":"soil_test_class",
      "text":f"FRG-2024 Table 2: a soil test value of {p}% of the critical limit is interpreted as '{c}'. {e}",
      "metadata":{"soil_test_class":c,"source_book_page":11,"source":SRC}})
docs.append({"id":"howto-frg","type":"method","text":
  "FRG-2024 is meant mainly for extension personnel and is not a blanket recommendation. Steps: read the guide; use the cropping-pattern recommendations "
  "for each AEZ (book pages 160-201) when site-specific soil test values are not available; where soil test values exist, interpret them into very low, low, "
  "medium, optimum, high or very high classes using Appendix 8 (page 215); prepare the high-yield-goal recommendation using the tables on page 215 and Appendix 9. "
  "(Paraphrased from book p.2.)","metadata":{"source_book_page":2,"source":SRC}})
for z in range(1,31):
    ds = [(d,a) for zz,d,raw,a,bp in districts if zz==z]
    lts = "; ".join(f"{LTN[l]} {p}%" for l,p in landtypes[z])
    srows = [r for r in soil_rows if int(r["aez_no"])==z]
    stxt = " ".join(f"[{LTN[r['land_type']]} {r['extent_pct']}%: pH {r['soil_ph_range']}, OM {r['OM']}, N {r['N']}, P {r['P']}, K {r['K']}, S {r['S']}, Ca {r['Ca']}, Mg {r['Mg']}, Zn {r['Zn']}, B {r['B']}]" for r in srows)
    regs = sorted({rg for rg,_,_,dl in REGIONS for d,_ in ds if d in dl})
    docs.append({"id":f"aez-{z:02d}","type":"aez_profile","text":
      f"FRG-2024 AEZ {z}: {AEZ_NAMES[z]} ({aez_area[z]} ha). Major districts (area in '00 ha): "
      + ", ".join(f"{d} {a}" for d,a in ds) + f". Land types: {lts}. Soil fertility status (VL=very low, L=low, M=medium, Opt=optimum, H=high, VH=very high): {stxt} "
      f"Fertility notes: {DEF[z]}",
      "metadata":{"aez_no":z,"aez_name":AEZ_NAMES[z],"area_ha":aez_area[z],"districts":[d for d,_ in ds],"regions":regs,
                  "source_book_page":"13-18; 20-32","source":SRC}})
for rname, rbn, level, dlist in REGIONS:
    rr = [r for r in region_rows if r["region"]==rname]
    docs.append({"id":f"region-{rname.lower()}","type":"region_aez","text":
      f"{rname} ({rbn}) {level}: AEZs from FRG-2024 Table 3 (largest listed area first): " +
      "; ".join(f"AEZ {r['aez_no']} {r['aez_name']} ({r['share_of_region_listed_area_pct']}% of listed area; districts: {r['districts_in_region']})" for r in rr) +
      ". Only the 'major districts' printed in Table 3 are counted, so shares are indicative.",
      "metadata":{"region":rname,"level":level,"aez_nos":[r["aez_no"] for r in rr],"source_book_page":"13-18","source":SRC}})
with open(OUT/"frg2024_rag_part1.jsonl","w",encoding="utf-8") as f:
    for d in docs: f.write(json.dumps(d,ensure_ascii=False)+"\n")
print(f"\nWrote {len(docs)} RAG docs and CSVs to {OUT.resolve()}")
