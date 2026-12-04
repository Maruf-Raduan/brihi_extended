# FRG-2024 rice dataset (BARC Fertilizer Recommendation Guide 2024)
Source pages used: book p.1-225 (PDF pages 1-240). Every value is from the guide with a book-page reference; nothing is invented. Exception: which AEZ a place is in comes from the BARC AEZ map (aez_map/), not from the guide text (see LIMITATIONS.md L01-L03, L15-L16).
| file | content | source |
|---|---|---|
| frg2024_aez.csv, frg2024_aez_land_types.csv, frg2024_aez_soil_status.csv, frg2024_soil_classes.csv | 30 AEZs, land types, soil status | Ch.2-3 |
| frg2024_locations.csv | your 5 start locations (user list). The zone is not stored: it is computed on demand with aez_lookup.py | user list |
| aez_map/aez_polygons.geojson, aez_lookup.py, build_aez_map.py | latitude/longitude -> AEZ (needs shapely>=2, pyproj). Gives a zone only inside zones 1-30; flags near-boundary, urban/water/forest and outside-map points | BARC major_aez shapefile (user-supplied) |
| _archive_district_based/ | earlier district -> AEZ files (Table 3), kept for reference, not used by the RAG | FRG Table 3 |
| frg2024_rice_dose_table.csv, frg2024_rice_varieties.csv | rice doses by soil-test class, yield goal, variety group (p.72-75) | Ch.7 |
| frg2024_ch8_rice_patterns.csv | location-specific (AEZ) doses for every rice-containing cropping pattern, AEZ 1,2,3,7-14,18-30 | Ch.8 p.160-201 |
| frg2024_soil_test_interpretation.csv, frg2024_critical_limits.csv | soil-test value -> class | App.8 p.215 |
| frg2024_conversion_factors.csv, frg2024_fertilizer_composition.csv | nutrient -> fertilizer | App.10 p.220, App.2 p.212 |
| frg2024_regression_equations_rice.csv | Method 3 equations, rice | App.9 p.219 |
| frg2024_organic_*.csv | manure composition and nutrient supply | App.4-6 p.213-214 |
| frg2024_rag_all.jsonl | all RAG chunks (id, type, text, metadata) | all |
Not covered: AEZ 4,5,6,15,16,17 rice patterns (not the zones of the 5 start locations: AEZ 9, 20, 3, 13, 19), non-rice crops' doses, maps (App.19-35), App.12-13, Method 2 worked calculation (absent from the supplied pages).
Known printed anomalies are listed in each chunk and in the `note` fields.
- LIMITATIONS.md, frg2024_limitations.csv: known limits (also in RAG as type=limitation / answering_policy)
