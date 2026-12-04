#!/usr/bin/env python3
"""District-level location -> AEZ mapping (replaces the earlier division-level files).
AEZ membership of a district comes only from FRG-2024 Table 3 (frg2024_aez_district.csv). The guide has no upazila-level AEZ data."""
import csv, json, collections
dist = collections.defaultdict(list)
for r in csv.DictReader(open("frg2024_aez_district.csv", encoding="utf-8")):
    dist[r["district"]].append(r)
rows = []
for d, rs in sorted(dist.items()):
    tot = sum(float(r["area_00ha"]) for r in rs)
    rs = sorted(rs, key=lambda r: -float(r["area_00ha"]))
    for i, r in enumerate(rs, 1):
        rows.append(dict(district=d, aez_no=r["aez_no"], aez_name=r["aez_name"], listed_area_00ha=r["area_00ha"],
                         share_of_district_listed_area_pct=round(100*float(r["area_00ha"])/tot, 1), rank_in_district=i,
                         n_aez_in_district=len(rs), source_book_page=r["source_book_page"]))
with open("frg2024_district_aez.csv", "w", newline="", encoding="utf-8") as fh:
    w = csv.DictWriter(fh, fieldnames=list(rows[0].keys())); w.writeheader(); w.writerows(rows)
LOC = list(csv.DictReader(open("frg2024_locations.csv", encoding="utf-8")))
da = collections.defaultdict(list)
for r in rows: da[r["district"]].append(r)
long = []
docs = []
def aez_txt(d): return "; ".join(f"AEZ {r['aez_no']} {r['aez_name']} ({r['share_of_district_listed_area_pct']}%)" for r in da[d])
for d in sorted(da):
    docs.append(dict(id=f"district-{d.lower().replace(' ','-').replace(chr(39),'')}", type="district_aez",
        text=f"FRG-2024 Table 3: {d} district falls in {len(da[d])} agro-ecological zone(s), largest listed area first: {aez_txt(d)}. Percentages are shares of the district's area listed in Table 3. The guide gives fertilizer doses per AEZ, and does not say which AEZ a particular upazila or field is in.",
        metadata=dict(source="FRG-2024", district=d, aez=[int(r['aez_no']) for r in da[d]], book_pages=[13,14,15,16,17,18])))
for L in LOC:
    d = L["District"]
    if d not in da: print("UNKNOWN DISTRICT", d); continue
    for r in da[d]:
        long.append(dict(location_id=L["location_id"], district=d, upazila=L["Upazila"],
                         upazila_aez="UNKNOWN (FRG-2024 gives AEZ per district only, not per upazila)",
                         district_aez_no=r["aez_no"], district_aez_name=r["aez_name"],
                         district_share_of_listed_area_pct=r["share_of_district_listed_area_pct"], rank_in_district=r["rank_in_district"],
                         note="This row is a DISTRICT fact (FRG Table 3) shown beside the upazila for lookup only. It does not say the upazila is in this AEZ."))
    docs.append(dict(id=f"location-{L['location_id'].lower()}", type="location_aez",
        text=f"Location {L['location_id']}: {L['Upazila']} upazila, {d} district ({L['Division']} division), approx. lat {L['Approx. latitude']}, lon {L['Approx. longitude']}. FRG-2024 lists {d} district in: {aez_txt(d)}. Which of these applies to {L['Upazila']} cannot be read from the guide (it has no upazila-level AEZ); the district's largest-area zone is AEZ {da[d][0]['aez_no']}.",
        metadata=dict(source="FRG-2024 + user location list", location_id=L["location_id"], district=d, upazila=L["Upazila"], aez=[int(r['aez_no']) for r in da[d]])))
with open("frg2024_location_district_aez.csv", "w", newline="", encoding="utf-8") as fh:
    w = csv.DictWriter(fh, fieldnames=list(long[0].keys())); w.writeheader(); w.writerows(long)
with open("frg2024_rag_part5.jsonl", "w", encoding="utf-8") as fh:
    for d in docs: fh.write(json.dumps(d, ensure_ascii=False) + "\n")
print(len(rows), "district-AEZ rows;", len(docs), "docs")
for L in LOC: print(L["location_id"], L["District"], [(r["aez_no"], r["share_of_district_listed_area_pct"]) for r in da[L["District"]]])
