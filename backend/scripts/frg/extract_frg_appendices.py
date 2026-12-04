#!/usr/bin/env python3
"""Appendices 2, 4-6, 8, 9, 10 of FRG-2024 (book p.212-220). Text-layer tables transcribed from pdftotext output; regression
equations read from the page image (book p.219). Checks: class ranges contiguous; Method-1 worked example re-computed;
rice regression intercepts compared with the maximum (Very low) doses of the rice dose tables."""
import csv, json, re, sys
out = {}
def wcsv(name, fields, rows):
    with open(name, "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=fields); w.writeheader(); w.writerows(rows)
docs = []
def add(id_, typ, text, **meta): docs.append(dict(id=id_, type=typ, text=text, metadata=dict(source="FRG-2024", **meta)))
problems = []

# ---------------- Appendix 8 (book p.215): interpretation of soil test values
CL = ["Very low", "Low", "Medium", "Optimum", "High", "Very high"]
MAC = {  # nutrient: (unit, applies_to, [ranges per class as printed])
 ("N", "%", "all crops"): ["<0.09", "0.091-0.18", "0.181-0.27", "0.271-0.36", "0.361-0.45", ">0.45"],
 ("P", "ug/g", "upland crops"): ["<9.0", "9.10-18.0", "18.1-27.0", "27.1-36.0", "36.1-45", ">45.0"],
 ("P", "ug/g", "wetland rice"): ["<7.5", "7.6-15.0", "15.1-22.5", "22.6-30.0", "30.1-37.5", ">37.5"],
 ("K", "meq/100g", "all crops"): ["<0.09", "0.091-0.18", "0.181-0.27", "0.271-0.36", "0.361-0.45", ">0.45"],
 ("Mg", "meq/100g", "all crops"): ["<0.40", "0.41-0.80", "0.81-1.20", "1.21-1.60", "1.61-2.00", ">2.00"],
 ("S", "ug/g", "all crops"): ["<10.8", "10.9-21.6", "21.7-32.4", "32.5-43.2", "43.3-54.0", ">54.0"],
 ("Ca", "meq/100g", "all crops"): ["<1.5", "1.51-3.0", "3.1-4.5", "4.51-6.0", "6.1-7.5", ">7.5"],
 ("Cu", "ug/g", "all crops"): ["<0.15", "0.16-0.3", "0.31-0.45", "0.46-0.6", "0.61-0.75", ">0.75"],
 ("Zn", "ug/g", "all crops"): ["<0.54", "0.55-1.08", "1.09-1.62", "1.63-2.16", "2.17-2.70", ">2.70"],
 ("Fe", "ug/g", "all crops"): ["<3.0", "3.1-6.0", "6.1-9.0", "9.1-12.0", "12.1-15.0", ">15.0"],
 ("Mn", "ug/g", "all crops"): ["<0.75", "0.756-1.5", "1.51-2.25", "2.256-3.0", "3.1-3.75", ">3.75"],
 ("B", "ug/g", "all crops"): ["<0.203", "0.204-0.406", "0.407-0.609", "0.610-0.812", "0.813-1.015", ">1.015"],
 ("Mo", "ug/g", "all crops"): ["<0.075", "0.076-0.15", "0.151-0.225", "0.226-0.30", "0.31-0.375", ">0.375"],
}
rows = []
for (nut, unit, app), rngs in MAC.items():
    prev_hi = None
    for cls, r in zip(CL, rngs):
        if r.startswith("<"): lo, hi = None, float(r[1:])
        elif r.startswith(">"): lo, hi = float(r[1:]), None
        else: lo, hi = map(float, r.split("-"))
        if prev_hi is not None and lo is not None and not r.startswith('>'):
            gap = round(lo - prev_hi, 4)
            if not (0 < gap <= 0.1 * max(1, prev_hi) and gap <= 1.0): problems.append(f"App8 {nut} {app} {cls}: gap {gap}")
        prev_hi = hi if hi is not None else prev_hi
        rows.append(dict(nutrient=nut, applies_to=app, unit=unit, soil_class=cls, lower=lo, upper=hi, as_printed=r,
                         source_book_page=215, note=("open-ended: '<' upper bound exclusive" if lo is None else ("open-ended: '>'" if hi is None else ""))))
wcsv("frg2024_soil_test_interpretation.csv", list(rows[0].keys()), rows)
CRIT = [("N","%",0.12,"Kjeldahl method"),("Organic C","%","C:N=10:1","Wet oxidation method"),("P (upland crops)","ug/g",12,"Olsen method"),
 ("P (wetland rice)","ug/g",10,"Olsen method"),("S","ug/g",14.4,"Calcium dihydrogen phosphate extraction"),("K","meq/100g",0.12,"N NH4OAc method"),
 ("Ca","meq/100g",2.0,"N NH4OAc method"),("Mg","meq/100g",0.55,"N NH4OAc method"),("Zn","ug/g",0.72,"DTPA extraction"),("Cu","ug/g",0.2,"DTPA extraction"),
 ("Fe","ug/g",4.0,"DTPA extraction"),("Mn","ug/g",1.0,"DTPA extraction"),("B","ug/g",0.27,"Calcium chloride extraction"),("Mo","ug/g",0.1,"NH4-oxalate extraction")]
wcsv("frg2024_critical_limits.csv", ["nutrient","unit","critical_limit","extraction_method","source_book_page"],
     [dict(nutrient=a,unit=b,critical_limit=c,extraction_method=d,source_book_page=215) for a,b,c,d in CRIT])
by = {}
for r in rows: by.setdefault((r["nutrient"], r["applies_to"]), []).append(r)
def fmt(k): return "; ".join(f"{r['soil_class']} {r['as_printed']}" for r in by[k])
add("app8-macro", "soil_test_interpretation",
    "FRG-2024 Appendix 8 (book p.215): interpretation of soil test values for macronutrients. Class order Very low < Low < Medium < Optimum < High < Very high. "
    + " | ".join(f"{n} ({u}, {a}): {fmt((n,a))}" for (n,u,a) in MAC if n in ("N","P","K","Mg","S","Ca")), appendix=8, book_pages=[215])
add("app8-micro", "soil_test_interpretation",
    "FRG-2024 Appendix 8 (book p.215): interpretation of soil test values for micronutrients (ug/g). "
    + " | ".join(f"{n}: {fmt((n,a))}" for (n,u,a) in MAC if n in ("Cu","Zn","Fe","Mn","B","Mo")), appendix=8, book_pages=[215])
add("app8-critical", "soil_test_interpretation",
    "FRG-2024 Appendix 8 (book p.215): critical limits and extraction methods. " + "; ".join(f"{a} {c} {b} ({d})" for a,b,c,d in CRIT), appendix=8, book_pages=[215])

# ---------------- Appendix 2 (book p.212): nutrient composition of fertilizers (%)
EL = ["N","P","K","S","Zn","Mn","Ca","Mg","B","Mo"]
FERT = [("Urea","CO(NH2)2",{"N":46}),("Ammonium sulphate","(NH4)2SO4",{"N":21.1,"S":23.5}),("Triple super phosphate (TSP)","Ca(H2PO4)2",{"P":20,"S":1.3,"Ca":14}),
 ("Monoammonium phosphate","NH4H2PO4",{"N":11,"P":20}),("Diammonium phosphate (DAP)","(NH4)2HPO4",{"N":18,"P":20}),("Potassium chloride (MoP)","KCl",{"K":50}),
 ("Potassium sulphate","K2SO4",{"K":42,"S":17}),("Gypsum","CaSO4.2H2O",{"S":18,"Ca":20}),("Magnesium sulphate","MgSO4.H2O",{"S":12.5,"Mg":9.5}),
 ("Zinc sulphate monohydrate","ZnSO4.H2O",{"S":17.5,"Zn":36}),("Zinc sulphate heptahydrate","ZnSO4.7H2O",{"S":10.5,"Zn":21}),("Zinc oxide","ZnO",{"Zn":78}),
 ("Boric acid","H3BO3",{"B":17}),("Solubor","Na2B8O13.4H2O",{"B":20}),("Manganese sulphate","MnSO4.H2O",{"S":21,"Mn":36}),
 ("Ammonium molybdate","(NH4)6Mo7O24.2H2O",{"N":6.8,"Mo":54}),("Sodium molybdate","Na2MoO4.2H2O",{"Mo":39})]
wcsv("frg2024_fertilizer_composition.csv", ["fertilizer","formula"]+[e+"_pct" for e in EL]+["source_book_page"],
     [dict(fertilizer=n,formula=f,**{e+"_pct":c.get(e) for e in EL},source_book_page=212) for n,f,c in FERT])
add("app2-composition", "fertilizer_composition", "FRG-2024 Appendix 2 (book p.212): nutrient composition (%) of common chemical fertilizers. "
    + "; ".join(f"{n} [{f}]: " + ", ".join(f"{e} {v:g}%" for e,v in c.items()) for n,f,c in FERT), appendix=2, book_pages=[212])

# ---------------- Appendix 10 (book p.220): nutrient -> fertilizer factors
CONV = [("N",2.17,"Urea"),("P",5.0,"TSP or DAP"),("K",2.0,"MOP"),("Mg",10.5,"MgSO4.H2O"),("S",5.6,"Gypsum"),("Zn",4.76,"ZnSO4.7H2O"),("Zn",2.78,"ZnSO4.H2O"),
        ("Zn",10.0,"Chelated zinc"),("B",5.88,"Boric acid"),("B",5.0,"Solubor"),("B",6.1,"Granubor (printed 'Granuor nature')"),("B",6.67,"Fertibor")]
wcsv("frg2024_conversion_factors.csv", ["nutrient","multiply_by","fertilizer","source_book_page","note"],
     [dict(nutrient=n,multiply_by=m,fertilizer=f,source_book_page=220,note=("Appendix 10 factor; worked example in Appendix 9 prints 5.00/4.75/10.52/5.55 for some" if n in("P","K","Mg","S","Zn") else "")) for n,m,f in CONV])
add("app10-conversion", "conversion_factors", "FRG-2024 Appendix 10 (book p.220): multiply the nutrient dose (kg/ha) by the factor to get fertilizer (kg/ha). "
    + "; ".join(f"{n} x {m:g} = {f}" for n,m,f in CONV) + ". Appendix 2 gives the nutrient contents these factors derive from (e.g. urea 46% N, TSP 20% P, MoP 50% K).", appendix=10, book_pages=[220])
# consistency: factor ~ 100/content
chk = {("N","Urea"):46,("P","TSP or DAP"):20,("K","MOP"):50,("Mg","MgSO4.H2O"):9.5,("S","Gypsum"):18,("Zn","ZnSO4.7H2O"):21,("Zn","ZnSO4.H2O"):36,("B","Boric acid"):17,("B","Solubor"):20}
for n,m,f in CONV:
    if (n,f) in chk and abs(100/chk[(n,f)]-m)/m > 0.05: problems.append(f"factor {n}->{f}: {m} vs 100/{chk[(n,f)]}={100/chk[(n,f)]:.2f}")

# ---------------- Appendices 4-6 (book p.213-214): organic materials
ORG4 = [("Cowdung (decomposed)","35±3.5","1.0±0.1","0.3±0.03","0.46±0.05"),("Farmyard manure","67±6.7","1.6±0.16","0.83±0.08","1.7±0.17"),
 ("Poultry manure (decomposed)","35±3.5","1.25±0.13","0.70±0.07","0.95±0.10"),("Bio-slurry (cowdung)","20±2.0","1.10±0.01","0.59±0.06","0.28±0.03"),
 ("Bio-slurry (poultry manure)","20±2.0","1.48±0.01","0.69±0.07","0.36±0.04"),("Compost (rural)","40±4.0","0.75±0.07","0.6±0.06","1.0±0.1"),
 ("Compost (urban)","40±4.0","1.5±0.15","0.6±0.06","1.5±0.5"),("Compost (water hyacinth)","70±7.0","1.5±0.15","0.8±0.08","3.0±0.3"),
 ("Mustard oilcake","15±1.5","5.0±0.5","1.8±0.18","1.2±0.12"),("Linseed oilcake","15±1.5","5.5±0.55","1.4±0.14","1.2±0.12"),("Sesame oilcake","15±1.5","6.2±0.62","2.0±0.2","1.2±0.12"),
 ("Pressmud","55±5.5","1.85±0.18","0.13±0.02","0.54±0.05"),("Bone meal (raw)","8±0.8","3.5±0.35","9±0.9","NA"),("Bone meal (steamed)","7±0.7","1.5±0.15","10±1.0","NA"),
 ("Dried blood","10±1.0","11±1.1","1.1±0.11","0.7±0.07"),("Fishmeal","10±1.0","7±0.70","3.5±0.35","1.0±0.10")]
ORG5 = [("Dhaincha (Sesbania)","80±8","0.7±0.07","0.4±0.04","0.4±0.04","0.2±0.02"),("Mungbean","70±7","0.8±0.08","0.2±0.02","0.5±0.05","0.3±0.03"),
 ("Blackgram","70±7","0.8±0.08","0.2±0.02","0.5±0.05","0.3±0.03"),("Cowpea","70±7","0.7±0.07","0.15±0.01","0.5±0.05","-"),("Sunhemp","70±7","0.7±0.07","0.12±0.01","0.5±0.05","-"),
 ("Rice straw","30±3","0.4±0.04","0.1±0.01","1.5±0.15","-"),("Wheat straw","20±2","0.5±0.05","0.3±0.03","0.9±0.09","-"),("Sugarcane leaves","20±2","1.0±0.1","0.5±0.05","1.4±0.14","-")]
ORG6 = [("Cowdung (decomposed)",5.0,1.5,2.3),("Farmyard manure",3.0,0.7,2.5),("Poultry manure (decomposed)",6.0,3.5,4.8),("Compost (rural)",2.5,1.0,3.0),
 ("Mustard oilcake",25.5,4.0,5.0),("Linseed oilcake",28.0,3.0,5.0),("Sesame oilcake",31.5,4.5,5.0),("Groundnut oilcake",36.0,3.5,5.5),("Bone meal",19.5,52.0,None),
 ("Dried blood",59.5,2.5,3.0),("Dhaincha (Sesbania)",2.5,0.3,2.0),("Mungbean residues",4.5,0.5,4.5),("Rice straw",2.0,0.5,6.5),("Wheat straw",3.0,0.5,5.5)]
wcsv("frg2024_organic_manure_composition.csv", ["appendix","material","moisture_pct","N_pct","P_pct","K_pct","S_pct","source_book_page"],
     [dict(appendix=4,material=a,moisture_pct=b,N_pct=c,P_pct=d,K_pct=e,S_pct="",source_book_page=213) for a,b,c,d,e in ORG4] +
     [dict(appendix=5,material=a,moisture_pct=b,N_pct=c,P_pct=d,K_pct=e,S_pct=g,source_book_page=214) for a,b,c,d,e,g in ORG5])
wcsv("frg2024_organic_nutrient_supply.csv", ["material","N_kg_per_t","P_kg_per_t","K_kg_per_t","source_book_page"],
     [dict(material=a,N_kg_per_t=b,P_kg_per_t=c,K_kg_per_t=d,source_book_page=214) for a,b,c,d in ORG6])
add("app4-5-organic-composition", "organic_composition", "FRG-2024 Appendix 4-5 (book p.213-214): nutrient concentration (% fresh weight, as printed) of organic manures and green manure/crop residues. "
    + "; ".join(f"{a}: moisture {b}%, N {c}, P {d}, K {e}" for a,b,c,d,e in ORG4) + ". Green manures/residues: " + "; ".join(f"{a}: moisture {b}%, N {c}, P {d}, K {e}, S {g}" for a,b,c,d,e,g in ORG5), appendix="4-5", book_pages=[213,214])
add("app6-organic-supply", "organic_supply", "FRG-2024 Appendix 6 (book p.214): nutrient supplied (kg) from 1 tonne of organic material, after mineralization. "
    + "; ".join(f"{a}: N {b:g}, P {c:g}, K {'NA' if d is None else format(d,'g')}" for a,b,c,d in ORG6), appendix=6, book_pages=[214])

# ---------------- Appendix 9 (book p.216-219): computation methods
EQ = {"Boro rice":{"N":(232.2,642.3),"P":(24.0,0.79),"K":(160.13,442.9),"S":(23.99,0.553),"Zn":(3.89,2.385)},
      "T. Aus rice":{"N":(96.0,265.8),"P":(16.0,0.53),"K":(88.07,243.6),"S":(11.99,0.277),"Zn":(2.09,1.284)},
      "T. Aman rice":{"N":(120.1,332.2),"P":(20.0,0.66),"K":(108.0,299.0),"S":(15.99,0.369),"Zn":(2.69,1.651)}}
wcsv("frg2024_regression_equations_rice.csv", ["crop","nutrient","intercept_a","slope_b","equation_as_printed","source_book_page","note"],
     [dict(crop=c,nutrient=n,intercept_a=a,slope_b=b,equation_as_printed=f"{a:g}-{b:g}x",source_book_page=219,
           note=("printed '299.ox'; read as 299.0 (consistent with 108.0/0.36)" if (c,n)==("T. Aman rice","K") else "") ) for c,d in EQ.items() for n,(a,b) in d.items()])
add("app9-method3-rice", "calc_method", "FRG-2024 Appendix 9 Method 3 (book p.219): statistical method. Nutrient requirement Y (kg/ha) = a - b*x where x is the soil test value (units as in Appendix 8; P wetland rice ug/g Olsen, K meq/100g, S ug/g, Zn ug/g, N %). "
    + "; ".join(f"{c}: " + ", ".join(f"{n} {a:g}-{b:g}x" for n,(a,b) in d.items()) for c,d in EQ.items())
    + ". The book states that the equations differ between nutrients and between crops. Equations for wheat, maize, jute, cauliflower, mustard, potato, tomato, onion and sugarcane are also printed on the page but are not rice and are not transcribed here.", appendix=9, book_pages=[219])
add("app9-method1", "calc_method", "FRG-2024 Appendix 9 Method 1 (book p.216-218): NR = MRN - (MRN / Opt-or-Med) x STV, where NR is the nutrient requirement from the soil test value (STV), MRN the maximum recommended nutrient dose for the target yield (Chapter 7), "
    "Opt the highest STV of class Optimum (macronutrients) and Med the highest STV of class Medium (Mg and micronutrients), from Appendix 8. Mg is used for wheat, potato, sweet potato, mustard and sunflower. Worked example, wheat 4.5 +/- 0.45 t/ha (MRN N 160, P 40, K 120, Mg 12, S 20, Zn 3.9, B 3): "
    "N = 160 - 160/0.36 x 0.1 = 116 kg/ha (urea 252); P = 40 - 40/36 x 20 = 17.8 (TSP/DAP 89); K = 120 - 120/0.36 x 0.15 = 70 (MOP 140); Mg = 12 - 12/1.20 x 0.80 = 4.0 (MgSO4 42.1); S = 20 - 20/43.2 x 15 = 13.1 (gypsum 73); "
    "Zn = 3.9 - 3.9/1.62 x 1.2 = 1.01 (ZnSO4.7H2O 4.86); B = 3 - 3/0.609 x 0.21 = 1.97 (boric acid 11.6). When MgSO4 and ZnSO4.7H2O are applied they also supply S (12.5% in MgSO4.H2O, 10.5% in ZnSO4.7H2O as used in the example), so the gypsum S requirement is reduced (example: 13.1 - (5.26+0.51) kg S/ha).", appendix=9, book_pages=[216,217,218])
add("app9-method2", "calc_method", "FRG-2024 Appendix 9 Method 2 (book p.218): NR = Uf - (Ci/Cs) x (St - Ls), where Uf is the upper limit of the recommended nutrient for the respective soil-test class, Ci the units of class intervals used for the nutrient recommendation, Cs the units of class intervals used for the soil-test class, St the soil test value and Ls the lower limit of the soil test values within the class. "
    "The page gives the example input only (Total N 0.10 Low 0.091-0.18; P 20 Medium 18.1-27.0; K 0.15 Low; Mg 0.80 Low; S 15 Low; Zn 1.20 Medium; B 0.21 Low). The worked calculation for Method 2 is not in the supplied pages 201-260 (the page that follows goes directly to Method 3).", appendix=9, book_pages=[218])

# ---------------- Appendix 18 (book p.223-225): soil sampling method
add("app18-soil-sampling", "soil_sampling", "FRG-2024 Appendix 18 (book p.223-225): method of soil sample collection. Why: correct soil sampling is essential for judging the field's soil status and adjusting the fertilizer recommendation. "
 "Step 1 equipment: country spade, shovel, push auger, weeding tools or Dutch auger (any one); plastic bucket or polyethylene sheet; thick poly bag and thread ball; tag, pencil or pen, towel, permanent marker. "
 "Step 2: leave 1.0-1.5 m from the 4 field boundaries (ails) and mark at least 9 sampling spots irrespective of plot size; more samples give more precise results. "
 "Step 3: find the ploughing depth by digging a hole; avoid the plough pan, which generally lies just beneath the plough layer (within 8-10 cm depth). "
 "Step 4: dig a V-shaped hole up to the plough pan, take a slice of soil about 7-8 cm thick from one side, trim excess soil from both sides and the plough pan at the bottom, put the slice in the bucket or on the plastic sheet; collect sub-samples from all spots the same way with about the same volume. "
 "Step 5: mix the sub-samples thoroughly into one composite sample per field, free from stubble, grass, rubbish, roots and stems. "
 "Step 6: divide the composite sample into 4 parts on a plastic sheet, discard two opposite parts, mix the remaining two and repeat until about 400-500 g remain. "
 "Step 7: put 400-500 g in a plastic bag, dry in a shady place and pulverize with a wooden hammer. "
 "Step 8: tie the bag with thread, place it inside a second plastic bag with an information sheet (tag) between the bags, tie again, tie another tag at the neck, and send to the laboratory immediately. "
 "Note: do not sample near roads or embankments, brick fields, compost or cowdung heaps, straw-burned areas, or very recently fertilized land; do not remove grass from the sampling spot surface before collecting; collect only topsoil. "
 "The information sheet asks for farmer's name, parents' names, village/mouza, union/block, upazila and district, date of collection, soil sample no., land type, flooding depth (cm), soil series, existing cropping pattern, crops to be cultivated and lab code no.", appendix=18, book_pages=[223,224,225])
# Method 1 re-computation
ex = [("N",160,0.36,0.1,116),("P",40,36,20,17.8),("K",120,0.36,0.15,70),("Mg",12,1.20,0.80,4.0),("S",20,43.2,15,13.1),("Zn",3.9,1.62,1.2,1.01),("B",3,0.609,0.21,1.97)]
for n,mrn,ref,stv,pr in ex:
    v = mrn - mrn/ref*stv
    if abs(v-pr) > 0.06*max(1,pr)*0.1+0.1: problems.append(f"App9 ex {n}: computed {v:.2f} vs printed {pr}")
# rice regression intercept vs Very low max dose in rice tables
import collections
vl = {}
for r in csv.DictReader(open("frg2024_rice_dose_table.csv", encoding="utf-8")):
    if r["soil_class"].lower().startswith("very low"):
        vl[(r["table_id"], r["nutrient"])] = float(r["dose_max_kg_ha"]) if r["dose_max_kg_ha"] else None
pairs = [("Boro rice","boro-7.5"),("T. Aus rice","aus-5.0"),("T. Aman rice","taman-6.0")]
cmp_rows = []
for c,t in pairs:
    for n,(a,b) in EQ[c].items():
        d = vl.get((t,n)); cmp_rows.append((c,n,a,d))
        if d is None or abs(a-d) > 0.8: problems.append(f"regression intercept {c} {n}: {a} vs Very-low max dose {d}")
print("rice intercept vs very-low max dose:", [(c[:6],n,a,d) for c,n,a,d in cmp_rows])
print("problems:", problems)
with open("frg2024_rag_part4.jsonl","w",encoding="utf-8") as fh:
    for d in docs: fh.write(json.dumps(d,ensure_ascii=False)+"\n")
print(len(docs), "appendix docs")
