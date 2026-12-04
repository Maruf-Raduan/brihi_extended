#!/usr/bin/env python3
"""Writes LIMITATIONS.md, frg2024_limitations.csv and RAG chunks (type=limitation) so the RAG system can state limits in its answers."""
import csv, json
L = [
("L01","location","AEZ is taken from a map, not from FRG-2024",
 "FRG-2024 gives AEZ per district only (Table 3), never per upazila or field. The zone of a point is found by placing its latitude/longitude on the BARC 'major_aez' polygon file supplied by the user (30 zones with the same numbers and names as the guide, plus map-only classes 41 Urban, 42 Kaptai Lake, 43 Waterbodies, 44 Reserved Forest). Provenance is the user's statement (BARC); the .shp/.dbf are dated 2002-11-26 and the zip has no metadata.",
 "The zone is only as good as the map and the coordinates; it is not a statement made in the guide.",
 "Say the zone came from the AEZ map and give the point's status (ok / near_boundary / non_agricultural / outside_map). Never present it as printed in FRG-2024."),
("L02","location","Map boundaries are approximate; start-location coordinates are approximate",
 "The supplied zip has no .prj file (WGS84 lon/lat was assumed), the map is dated 2002 and is small scale. The 5 start-location coordinates are approximate upazila centres from the user's list, not field positions. Sunamganj Sadar is in AEZ 20 but only 0.5 km from the zone edge, with AEZ 21 (Sylhet Basin) 0.8 km away. Dumuria is in AEZ 13, 0.3 km from the zone edge, but the next zone (AEZ 14) is 1.8 km away. Over random points in Bangladesh about 19% fall within 1 km of another map zone.",
 "A farmer's actual field near such a point can lie in the neighbouring zone, which has different land types, soil status and doses.",
 "When status is near_boundary, give the zone, name the neighbouring zone and ask the user to confirm the field's position."),
("L03","location","Map zone areas differ from the guide for some zones; one polygon repaired",
 "Zone areas computed from the map (equal-area projection) are within 10% of the guide's printed hectares for 20 of 30 zones. AEZ 2, 6, 7, 10, 13, 16, 18, 23, 29 and 30 differ by more than 10% (AEZ 18 = 0.59, AEZ 10 = 0.69, AEZ 2 = 0.74 of the guide; AEZ 6 = 1.12). A possible reason, not proved, is that the map cuts Urban, Waterbodies and Reserved Forest out as separate classes. One AEZ 9 polygon had a self-intersecting ring and was repaired. The map covers about 93% of the guide's total area.",
 "Zone boundaries in the affected zones may differ from those the guide used.",
 "Do not claim the map reproduces the guide's zone areas. Check with BARC or SRDI if a boundary decision matters."),
("L04","scope","Rice only, three seasons",
 "Only rice (Boro, T. Aus / D. Aus, T. Aman / B. Aman) is transcribed. Non-rice crops in Chapter 8 patterns are named but their doses are not recorded. Chapter 7 dose tables for other crops are not included.",
 "The system cannot give doses for wheat, maize, potato, vegetables, etc.",
 "Say the dataset covers rice only."),
("L05","chapter8","Chapter 8 doses assume no soil test and fixed yield goals",
 "Chapter 8 doses are for farmers without a soil test, per cropping pattern, at stated yield goals (+/-10%). A dose depends on the whole pattern (the same crop can have a different K or S in a different pattern).",
 "The user's actual cropping pattern, variety and yield goal must be matched; a nearest match can be wrong.",
 "Return the matching pattern with its book page; if no pattern matches, say so instead of mixing rows from different patterns."),
("L06","chapter8","AEZ 4, 5, 6, 15, 16, 17 are not transcribed",
 "Rice patterns were transcribed for AEZ 1-3, 7-14 and 18-30. The skipped zones are not the zones of the 5 start locations (AEZ 9, 20, 3, 13, 19). AEZ 24, 26 and 30 are included but not target zones.",
 "When more locations are added, any point in AEZ 4, 5, 6, 15, 16 or 17 has no Chapter 8 rice doses yet.",
 "Check the point's zone before answering; say 'not yet transcribed' for those zones."),
("L07","chapter8","Organic fertilizer (OF) cell merges",
 "In the printed tables the OF value is often one merged cell spanning several rows or patterns. Where it could not be assigned to one pattern it is left blank (AEZ 7, 10, 11, 13, 14, 19, 24, 25, 26 and 29 have some). One OF cell in AEZ 22 is printed 0 inside a vegetable block.",
 "Blank OF does not mean 'no manure'.",
 "Say 'OF not printed for this pattern' when blank."),
("L08","chapter8","Transcribed by hand from scanned pages",
 "Chapter 8 pages are images. Rows were typed from the page images; 312 of 353 rice rows were also matched by an automatic read of the scan; the other 41 were checked by eye only (column ocr_crosscheck = visual_verified).",
 "A small chance of digit errors remains in the 41 eye-checked rows.",
 "Keep source_book_page in answers so a person can check the printed page."),
("L09","guide_errors","Anomalies printed in the guide, kept as printed",
 "AEZ 21 prints Boro 7.5 t/ha N = 74 (174 in every other zone; probably a misprint). AEZ 11 prints Boro N = 175 (174 elsewhere). AEZ 14 has lower N than other zones. AEZ 13 prints S, Mg, B = 0 for rice. Chapter 7 Boro 6.0 table: P Optimum printed '2', Zn Optimum '0', N Very low '138-184' overlaps Low; Aus 4.0 S Very low '7.8-10' leaves a gap after 7.5. T. Aman 4.0 refers to 'page 76', which is the maize page. Soil-status percentages for AEZ 15 and 21 disagree with Table 3.",
 "Values may be misprints in the source.",
 "Answers touching these values must say 'as printed in FRG-2024, p.X; possible misprint'. Confirm with BARC before relying on them."),
("L10","chapter7","Dose-table limits",
 "Rice dose tables give a range per class for Optimum, Medium, Low and Very low only; High and Very high have no printed dose. Within a class the table gives a range, not a single value.",
 "For soil values in High/Very high there is no table dose. Choosing a point inside a range needs a rule.",
 "For High/Very high say that FRG-2024 gives no dose. For a point value, Appendix 9 Method 1 or 3 can be shown, labelled as a calculation method, not as a table value."),
("L11","method","Appendix 9: Method 2 worked calculation is missing; methods not validated for every case",
 "Method 2 gives the formula and example inputs only; the worked calculation is not in the supplied pages. Method 3 equations are given for rice (Boro, T. Aus, T. Aman). The intercepts match the Very low maximum doses of the Chapter 7 tables, but no rule for choosing between the table range and the equation is printed.",
 "Table range and equation result can differ.",
 "State which of the two was used."),
("L12","conversion","Fertilizer conversion factors differ slightly between pages",
 "Appendix 10 prints P x 5.0, S x 5.6, Zn(7H2O) x 4.76, Mg x 10.5; the Appendix 9 worked example prints 5.00, 5.55, 4.75, 10.52. Zinc and sulphur contributions of other fertilizers (e.g. ZnSO4, MgSO4) can reduce the gypsum need (worked example).",
 "Small rounding differences; fertilizer amounts are approximate.",
 "Use Appendix 10 factors and round to practical amounts."),
("L13","not_covered","Not in the dataset",
 "Weather, sowing time, variety-specific advice beyond the variety-group tables, micronutrient products other than those in Appendix 2, price, and the maps (Appendix 19-35), Appendix 12-13 (conversion tables, organic matter and CEC classes). Bengali text exists only in names.",
 "The system cannot answer questions on these.",
 "Say they are outside the dataset."),
("L14","system","Retrieval quality not tested; not agronomic advice",
 "The chunks were written for retrieval but no test of retrieval quality has been run. The dataset reproduces a 2024 guide; field conditions can differ.",
 "Retrieval can return a neighbouring zone or pattern.",
 "Show the AEZ number, pattern and book page with every dose so a reader can verify; recommend a soil test and the local agriculture office for final decisions."),
("L15","location","Some points give no zone",
 "A point inside map class 41 Urban, 42 Kaptai Lake, 43 Waterbodies or 44 Reserved Forest, or outside the map (for example some river, island and Sundarbans areas), is not inside zones 1-30. The lookup returns no zone; the nearest zone is only a suggestion. A town-centre coordinate can fall in class 41 (the Dhaka city centre does).",
 "Using an upazila centre or town coordinate can give no answer or a wrong zone.",
 "Do not fill in a zone. Ask for a field position or let the user choose a zone from the zone list."),
("L16","location","The map does not give the field's land type",
 "The AEZ tells which land types occur and in what shares (Table 3), not whether the user's field is highland, medium highland, medium lowland, lowland or very lowland. Chapter 8 rice doses are per zone and pattern; soil status in the profiles is per land type.",
 "Soil-status wording (for example 'N VL-L') depends on the land type the user is on.",
 "Ask the user's land type or show the zone's land-type shares."),
]
F=["id","area","limitation","detail","impact","how_handled"]
with open("frg2024_limitations.csv","w",newline="",encoding="utf-8") as fh:
    w=csv.writer(fh); w.writerow(F); w.writerows(L)
md=["# Limitations of the FRG-2024 rice dataset","","Read this before using the data. Each item says what is missing or uncertain, what that means for answers, and how the dataset handles it.",""]
for i,a,t,d,im,h in L:
    md += [f"## {i} {t}  ({a})","",d,"",f"- **Effect:** {im}",f"- **How to handle:** {h}",""]
open("LIMITATIONS.md","w",encoding="utf-8").write("\n".join(md))
docs=[dict(id=f"limit-{i.lower()}",type="limitation",
           text=f"Limitation ({a}): {t}. {d} Effect: {im} How to handle: {h}",
           metadata=dict(source="dataset notes",limitation_id=i,area=a)) for i,a,t,d,im,h in L]
docs.append(dict(id="answering-policy",type="answering_policy",
 text="How to answer with this dataset: (1) Get the user's latitude/longitude and find the zone with aez_lookup. Give a zone only when the status is ok or near_boundary; for near_boundary name the neighbouring zone and ask the user to confirm; for non_agricultural or outside_map ask for a better position or let the user choose a zone. Say the zone came from the AEZ map and not from the guide, and ask the field's land type. (2) If the user has soil test values, classify them with Appendix 8 and use the Chapter 7 dose table (rice, by yield goal and season); if not, use the Chapter 8 pattern for the AEZ. (3) Convert nutrient kg/ha to fertilizer kg/ha with Appendix 10 factors. (4) Always give the AEZ, the pattern or table, and the book page. (5) Flag anomalies, blank OF and missing High/Very high doses as listed in the limitation chunks. (6) Do not invent values: if a combination (zone, pattern, class) is not in the dataset, say so. (7) Recommend a soil test and the local agriculture office for final decisions.",
 metadata=dict(source="dataset notes")))
with open("frg2024_rag_part6.jsonl","w",encoding="utf-8") as fh:
    for d in docs: fh.write(json.dumps(d,ensure_ascii=False)+"\n")
print(len(L),"limitations;",len(docs),"docs")
