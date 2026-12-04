import os
import json
import math
import pandas as pd

OUTPUT_DIR = "data/processed"
os.makedirs(OUTPUT_DIR, exist_ok=True)

# 1. Appendix-10 Conversion Multipliers (BARC FRG-2024, Page 220)
CONVERSION_FACTORS = {
    "N_to_Urea": 2.17,
    "P_to_TSP_or_DAP": 5.0,
    "K_to_MoP": 2.0,
    "S_to_Gypsum": 5.6,
    "Zn_to_ZnSO4_hepta": 4.76,  # ZnSO4.7H2O (21% Zn)
    "ha_to_decimal_g": 4.047    # 1 kg/ha = 4.047 g/decimal (1 ha = 247.1 decimals)
}

# 2. BARC FRG-2024 Section 3.3: AEZ + Land Type Specific Nutrient Status
# Covers all 10 distinct AEZs present across the 48 Upazilas of Mymensingh, Sylhet, Rangpur, Khulna, and Feni
AEZ_LAND_TYPE_PROFILES = {
    3: {
        "aez_name": "Tista Meander Floodplain",
        "land_type_pct": {"HL": 35, "MHL": 51, "MLL": 4, "Other": 10},
        "default_land_type": "MHL",
        "soil_texture": "Rapidly permeable olive-brown loamy ridges; grey silty clay loam basins",
        "pH_range": "4.1-6.8",
        "liming_required": True,
        "special_rule": "Split MoP (K) 50% basal + 50% top-dress on light-textured loamy ridges.",
        "by_land_type": {
            "HL":  {"N": "VL-L", "P": "L-M", "K": "VL-L", "S": "VL-L", "Zn": "VL-L", "B": "VL-L"},
            "MHL": {"N": "VL-L", "P": "L-M", "K": "L-M",  "S": "VL-L", "Zn": "VL-L", "B": "VL-L"},
            "MLL": {"N": "VL-L", "P": "L-M", "K": "L-M",  "S": "L-M",  "Zn": "VL-L", "B": "L-M"}
        }
    },
    9: {
        "aez_name": "Old Brahmaputra Floodplain",
        "land_type_pct": {"HL": 28, "MHL": 35, "MLL": 20, "LL": 7, "Other": 10},
        "default_land_type": "MHL",
        "soil_texture": "Silt loams to silty clay loams on ridges; dark grey clay in basins",
        "pH_range": "4.3-7.5",
        "liming_required": True,
        "special_rule": "Acidic basin clays; apply Dololime (4-8 kg/dec) if pH < 5.5.",
        "by_land_type": {
            "HL":  {"N": "VL-L", "P": "VL-L", "K": "VL-L", "S": "VL-L", "Zn": "VL-L", "B": "VL-L"},
            "MHL": {"N": "VL-L", "P": "VL-L", "K": "VL-L", "S": "VL-L", "Zn": "VL-L", "B": "VL-L"},
            "MLL": {"N": "VL-L", "P": "VL-L", "K": "L-M",  "S": "VL-L", "Zn": "VL-L", "B": "L-M"},
            "LL":  {"N": "L-M",  "P": "VL-L", "K": "L-M",  "S": "L-M",  "Zn": "VL-L", "B": "L-M"}
        }
    },
    13: {
        "aez_name": "Ganges Tidal Floodplain",
        "land_type_pct": {"HL": 2, "MHL": 78, "MLL": 2, "Other": 18},
        "default_land_type": "MHL",
        "soil_texture": "Non-calcareous heavy silty clays to clays",
        "pH_range": "5.1-7.9",
        "liming_required": False,
        "special_rule": "Dry-season coastal salinity (EC > 4 dS/m in Mar-Apr); naturally rich in S and B.",
        "by_land_type": {
            "HL":  {"N": "VL-L", "P": "VL-L", "K": "L-M",   "S": "Opt-H", "Zn": "VL-L", "B": "M-Opt"},
            "MHL": {"N": "VL-L", "P": "VL-L", "K": "L-M",   "S": "Opt-H", "Zn": "VL-L", "B": "M-Opt"},
            "MLL": {"N": "VL-L", "P": "VL-L", "K": "M-Opt", "S": "Opt-H", "Zn": "VL-L", "B": "Opt-H"}
        }
    },
    14: {
        "aez_name": "Gopalganj-Khulna Bils",
        "land_type_pct": {"HL": 3, "MHL": 13, "MLL": 41, "LL": 28, "VLL": 11, "Other": 4},
        "default_land_type": "MLL",
        "soil_texture": "Heavy basin clays and organic peat soils",
        "pH_range": "4.5-6.5",
        "liming_required": False,
        "special_rule": "High organic matter in peat basins reduces Nitrogen requirement; acute Zinc deficiency.",
        "by_land_type": {
            "MHL": {"N": "VL-L", "P": "VL-L", "K": "L-M", "S": "M-Opt", "Zn": "VL-L", "B": "L-M"},
            "MLL": {"N": "L-M",  "P": "VL-L", "K": "L-M", "S": "Opt-H", "Zn": "VL-L", "B": "L-M"},
            "LL":  {"N": "L-M",  "P": "VL-L", "K": "L-M", "S": "Opt-H", "Zn": "VL-L", "B": "L-M"}
        }
    },
    19: {
        "aez_name": "Old Meghna Estuarine Floodplain",
        "land_type_pct": {"HL": 2, "MHL": 24, "MLL": 33, "LL": 21, "Other": 20},
        "default_land_type": "MLL",
        "soil_texture": "Deep silt loams to silty clay loams",
        "pH_range": "4.2-7.6",
        "liming_required": False,
        "special_rule": "Tidal/estuarine silt loams; mild coastal salinity in southern pockets.",
        "by_land_type": {
            "MHL": {"N": "VL-L", "P": "VL-L", "K": "VL-L", "S": "L-M",  "Zn": "L-M", "B": "L-M"},
            "MLL": {"N": "VL-L", "P": "VL-L", "K": "L-M",  "S": "M-Opt","Zn": "L-M", "B": "L-M"},
            "LL":  {"N": "L-M",  "P": "VL-L", "K": "L-M",  "S": "M-Opt","Zn": "L-M", "B": "L-M"}
        }
    },
    20: {
        "aez_name": "Eastern Surma-Kushiyara Floodplain",
        "land_type_pct": {"HL": 5, "MHL": 25, "MLL": 20, "LL": 36, "Other": 14},
        "default_land_type": "MHL",
        "soil_texture": "Grey heavy silty clay loams on ridges and acid basin clays",
        "pH_range": "3.5-6.6",
        "liming_required": True,
        "special_rule": "Strongly acidic soils; Lowland (LL) basins have higher organic matter (N = L-M).",
        "by_land_type": {
            "HL":  {"N": "VL-L", "P": "VL-L", "K": "VL-L", "S": "L-M",  "Zn": "L-M", "B": "VL-L"},
            "MHL": {"N": "VL-L", "P": "VL-L", "K": "L-M",  "S": "L-M",  "Zn": "L-M", "B": "L-M"},
            "MLL": {"N": "VL-L", "P": "VL-L", "K": "L-M",  "S": "L-M",  "Zn": "L-M", "B": "L-M"},
            "LL":  {"N": "L-M",  "P": "VL-L", "K": "L-M",  "S": "M-Opt","Zn": "L-M", "B": "L-M"}
        }
    },
    21: {
        "aez_name": "Sylhet Basin (Haor)",
        "land_type_pct": {"MHL": 4, "MLL": 19, "LL": 43, "VLL": 23, "Other": 11},
        "default_land_type": "LL",
        "soil_texture": "Heavy acid basin clays",
        "pH_range": "4.2-5.5",
        "liming_required": True,
        "special_rule": "Single-crop Boro Haor region; high organic matter in LL/VLL reduces N dose to L-M tier. Harvest before mid-April flash floods.",
        "by_land_type": {
            "MHL": {"N": "VL-L", "P": "VL-L", "K": "L-M", "S": "L-M",   "Zn": "L-M", "B": "L-M"},
            "MLL": {"N": "L-M",  "P": "VL-L", "K": "L-M", "S": "M-Opt", "Zn": "L-M", "B": "L-M"},
            "LL":  {"N": "L-M",  "P": "VL-L", "K": "L-M", "S": "M-Opt", "Zn": "L-M", "B": "L-M"}
        }
    },
    22: {
        "aez_name": "Northern and Eastern Piedmont Plains",
        "land_type_pct": {"HL": 33, "MHL": 31, "MLL": 16, "LL": 9, "Other": 11},
        "default_land_type": "HL",
        "soil_texture": "Sandy loam to silty clay piedmont soils (flash-flood prone)",
        "pH_range": "4.5-5.6",
        "liming_required": True,
        "special_rule": "Coarse piedmont apron; strongly acidic and deficient in P and K.",
        "by_land_type": {
            "HL":  {"N": "VL-L", "P": "VL-L", "K": "VL-L", "S": "VL-L", "Zn": "L-M", "B": "VL-L"},
            "MHL": {"N": "VL-L", "P": "VL-L", "K": "VL-L", "S": "L-M",  "Zn": "L-M", "B": "L-M"},
            "MLL": {"N": "VL-L", "P": "VL-L", "K": "L-M",  "S": "L-M",  "Zn": "L-M", "B": "L-M"}
        }
    },
    23: {
        "aez_name": "Chittagong Coastal Plain",
        "land_type_pct": {"HL": 17, "MHL": 43, "MLL": 13, "Other": 27},
        "default_land_type": "MHL",
        "soil_texture": "Grey silt loams and silty clay loams",
        "pH_range": "4.2-6.4",
        "liming_required": True,
        "special_rule": "Non-saline ridges are acidic; coastal tidal pockets experience seasonal salinity.",
        "by_land_type": {
            "HL":  {"N": "VL-L", "P": "VL-L", "K": "VL-L", "S": "L-M", "Zn": "L-M", "B": "L-M"},
            "MHL": {"N": "VL-L", "P": "VL-L", "K": "L-M",  "S": "L-M", "Zn": "L-M", "B": "L-M"},
            "MLL": {"N": "VL-L", "P": "VL-L", "K": "L-M",  "S": "M-Opt","Zn": "L-M", "B": "L-M"}
        }
    },
    27: {
        "aez_name": "North-Eastern Barind Tract",
        "land_type_pct": {"HL": 36, "MHL": 56, "Other": 8},
        "default_land_type": "MHL",
        "soil_texture": "Deep red-brown and grey terrace silty clay loams",
        "pH_range": "4.8-5.8",
        "liming_required": True,
        "special_rule": "Terrace clay soils with low organic matter and strong phosphorus fixation.",
        "by_land_type": {
            "HL":  {"N": "VL-L", "P": "VL-L", "K": "VL-L", "S": "VL-L", "Zn": "VL-L", "B": "VL-L"},
            "MHL": {"N": "VL-L", "P": "VL-L", "K": "L-M",  "S": "VL-L", "Zn": "VL-L", "B": "VL-L"}
        }
    },
    28: {
        "aez_name": "Madhupur Tract",
        "land_type_pct": {"HL": 56, "MHL": 18, "MLL": 7, "LL": 9, "Other": 10},
        "default_land_type": "HL",
        "soil_texture": "Red-brown terrace clay loams and acidic valley clays (Chala & Baid)",
        "pH_range": "4.5-5.6",
        "liming_required": True,
        "special_rule": "Highland (Chala) and Medium Highland/Valleys (Baid) have strong P-fixation; apply Dololime.",
        "by_land_type": {
            "HL":  {"N": "VL-L", "P": "VL-L", "K": "VL-L", "S": "VL-L", "Zn": "VL-L", "B": "VL-L"},
            "MHL": {"N": "VL-L", "P": "VL-L", "K": "VL-L", "S": "VL-L", "Zn": "VL-L", "B": "VL-L"},
            "MLL": {"N": "VL-L", "P": "VL-L", "K": "L-M",  "S": "L-M",  "Zn": "VL-L", "B": "L-M"}
        }
    }
}

# 3. True Upazila-to-AEZ Directory (Separates intra-district AEZ variations!)
UPAZILA_DIRECTORY = [
    # --- MYMENSINGH (BD-MYM-01) ---
    {"upazila": "Mymensingh Sadar", "district": "Mymensingh", "region_id": "BD-MYM-01", "lat": 24.7471, "lon": 90.4203, "primary_aez": 9,  "secondary_aezs": []},
    {"upazila": "Trishal",          "district": "Mymensingh", "region_id": "BD-MYM-01", "lat": 24.5817, "lon": 90.3944, "primary_aez": 9,  "secondary_aezs": [28]},
    {"upazila": "Bhaluka",          "district": "Mymensingh", "region_id": "BD-MYM-01", "lat": 24.3750, "lon": 90.3778, "primary_aez": 28, "secondary_aezs": [9]},
    {"upazila": "Muktagachha",      "district": "Mymensingh", "region_id": "BD-MYM-01", "lat": 24.7583, "lon": 90.2667, "primary_aez": 9,  "secondary_aezs": [28]},
    {"upazila": "Fulbaria",         "district": "Mymensingh", "region_id": "BD-MYM-01", "lat": 24.6333, "lon": 90.2667, "primary_aez": 9,  "secondary_aezs": [28]},
    {"upazila": "Gafargaon",        "district": "Mymensingh", "region_id": "BD-MYM-01", "lat": 24.4333, "lon": 90.5500, "primary_aez": 9,  "secondary_aezs": []},
    {"upazila": "Gauripur",         "district": "Mymensingh", "region_id": "BD-MYM-01", "lat": 24.7583, "lon": 90.5750, "primary_aez": 9,  "secondary_aezs": []},
    {"upazila": "Ishwarganj",       "district": "Mymensingh", "region_id": "BD-MYM-01", "lat": 24.6833, "lon": 90.6000, "primary_aez": 9,  "secondary_aezs": []},
    {"upazila": "Nandail",          "district": "Mymensingh", "region_id": "BD-MYM-01", "lat": 24.5667, "lon": 90.6833, "primary_aez": 9,  "secondary_aezs": []},
    {"upazila": "Phulpur",          "district": "Mymensingh", "region_id": "BD-MYM-01", "lat": 24.9500, "lon": 90.3500, "primary_aez": 9,  "secondary_aezs": [22]},
    {"upazila": "Tarakanda",        "district": "Mymensingh", "region_id": "BD-MYM-01", "lat": 24.8500, "lon": 90.3800, "primary_aez": 9,  "secondary_aezs": []},
    {"upazila": "Haluaghat",        "district": "Mymensingh", "region_id": "BD-MYM-01", "lat": 25.1250, "lon": 90.3500, "primary_aez": 22, "secondary_aezs": [9]},
    {"upazila": "Dhobaura",         "district": "Mymensingh", "region_id": "BD-MYM-01", "lat": 25.0917, "lon": 90.5333, "primary_aez": 22, "secondary_aezs": [9]},

    # --- SYLHET (BD-SYL-01) ---
    {"upazila": "Sylhet Sadar",     "district": "Sylhet",     "region_id": "BD-SYL-01", "lat": 24.8917, "lon": 91.8833, "primary_aez": 20, "secondary_aezs": [22]},
    {"upazila": "Beanibazar",       "district": "Sylhet",     "region_id": "BD-SYL-01", "lat": 24.8250, "lon": 92.1625, "primary_aez": 20, "secondary_aezs": []},
    {"upazila": "Bishwanath",       "district": "Sylhet",     "region_id": "BD-SYL-01", "lat": 24.7833, "lon": 91.7639, "primary_aez": 20, "secondary_aezs": [21]},
    {"upazila": "Fenchuganj",       "district": "Sylhet",     "region_id": "BD-SYL-01", "lat": 24.7000, "lon": 91.9444, "primary_aez": 20, "secondary_aezs": [21]},
    {"upazila": "Golapganj",        "district": "Sylhet",     "region_id": "BD-SYL-01", "lat": 24.8500, "lon": 92.0167, "primary_aez": 20, "secondary_aezs": []},
    {"upazila": "Osmani Nagar",     "district": "Sylhet",     "region_id": "BD-SYL-01", "lat": 24.7083, "lon": 91.7750, "primary_aez": 20, "secondary_aezs": [21]},
    {"upazila": "Balaganj",         "district": "Sylhet",     "region_id": "BD-SYL-01", "lat": 24.6583, "lon": 91.8333, "primary_aez": 20, "secondary_aezs": [21]},
    {"upazila": "Dakshin Surma",    "district": "Sylhet",     "region_id": "BD-SYL-01", "lat": 24.8450, "lon": 91.8600, "primary_aez": 20, "secondary_aezs": []},
    {"upazila": "Zakiganj",         "district": "Sylhet",     "region_id": "BD-SYL-01", "lat": 24.8750, "lon": 92.3667, "primary_aez": 20, "secondary_aezs": []},
    {"upazila": "Companiganj",      "district": "Sylhet",     "region_id": "BD-SYL-01", "lat": 25.0789, "lon": 91.7533, "primary_aez": 21, "secondary_aezs": [22]},
    {"upazila": "Gowainghat",       "district": "Sylhet",     "region_id": "BD-SYL-01", "lat": 25.1028, "lon": 91.9833, "primary_aez": 22, "secondary_aezs": [21]},
    {"upazila": "Jaintiapur",       "district": "Sylhet",     "region_id": "BD-SYL-01", "lat": 25.1333, "lon": 92.1250, "primary_aez": 22, "secondary_aezs": [20]},
    {"upazila": "Kanaighat",        "district": "Sylhet",     "region_id": "BD-SYL-01", "lat": 25.0083, "lon": 92.2569, "primary_aez": 20, "secondary_aezs": [22]},

    # --- RANGPUR (BD-RNG-01) ---
    {"upazila": "Rangpur Sadar",    "district": "Rangpur",    "region_id": "BD-RNG-01", "lat": 25.7500, "lon": 89.2444, "primary_aez": 3,  "secondary_aezs": []},
    {"upazila": "Badarganj",        "district": "Rangpur",    "region_id": "BD-RNG-01", "lat": 25.6750, "lon": 89.0556, "primary_aez": 3,  "secondary_aezs": [27]},
    {"upazila": "Gangachara",       "district": "Rangpur",    "region_id": "BD-RNG-01", "lat": 25.8500, "lon": 89.2167, "primary_aez": 3,  "secondary_aezs": [2]},
    {"upazila": "Kaunia",           "district": "Rangpur",    "region_id": "BD-RNG-01", "lat": 25.7722, "lon": 89.4167, "primary_aez": 3,  "secondary_aezs": [2]},
    {"upazila": "Mithapukur",       "district": "Rangpur",    "region_id": "BD-RNG-01", "lat": 25.5736, "lon": 89.2833, "primary_aez": 3,  "secondary_aezs": [27]},
    {"upazila": "Pirgachha",        "district": "Rangpur",    "region_id": "BD-RNG-01", "lat": 25.6667, "lon": 89.3833, "primary_aez": 3,  "secondary_aezs": []},
    {"upazila": "Taraganj",         "district": "Rangpur",    "region_id": "BD-RNG-01", "lat": 25.8167, "lon": 89.0167, "primary_aez": 3,  "secondary_aezs": []},
    {"upazila": "Pirganj",          "district": "Rangpur",    "region_id": "BD-RNG-01", "lat": 25.4111, "lon": 89.3167, "primary_aez": 27, "secondary_aezs": [3]},

    # --- KHULNA (BD-KHL-01) ---
    {"upazila": "Khulna Sadar",     "district": "Khulna",     "region_id": "BD-KHL-01", "lat": 22.8167, "lon": 89.5500, "primary_aez": 13, "secondary_aezs": []},
    {"upazila": "Batiaghata",       "district": "Khulna",     "region_id": "BD-KHL-01", "lat": 22.7417, "lon": 89.5167, "primary_aez": 13, "secondary_aezs": []},
    {"upazila": "Dacope",           "district": "Khulna",     "region_id": "BD-KHL-01", "lat": 22.5722, "lon": 89.5111, "primary_aez": 13, "secondary_aezs": []},
    {"upazila": "Dumuria",          "district": "Khulna",     "region_id": "BD-KHL-01", "lat": 22.8083, "lon": 89.4250, "primary_aez": 13, "secondary_aezs": [14]},
    {"upazila": "Koyra",            "district": "Khulna",     "region_id": "BD-KHL-01", "lat": 22.3417, "lon": 89.3000, "primary_aez": 13, "secondary_aezs": []},
    {"upazila": "Paikgachha",       "district": "Khulna",     "region_id": "BD-KHL-01", "lat": 22.5889, "lon": 89.3361, "primary_aez": 13, "secondary_aezs": []},
    {"upazila": "Rupsa",            "district": "Khulna",     "region_id": "BD-KHL-01", "lat": 22.8333, "lon": 89.6250, "primary_aez": 13, "secondary_aezs": []},
    {"upazila": "Dighalia",         "district": "Khulna",     "region_id": "BD-KHL-01", "lat": 22.9000, "lon": 89.5333, "primary_aez": 13, "secondary_aezs": [14]},
    {"upazila": "Phultala",         "district": "Khulna",     "region_id": "BD-KHL-01", "lat": 22.9750, "lon": 89.4583, "primary_aez": 14, "secondary_aezs": [13]},
    {"upazila": "Terokhada",        "district": "Khulna",     "region_id": "BD-KHL-01", "lat": 22.9417, "lon": 89.6694, "primary_aez": 14, "secondary_aezs": [13]},

    # --- FENI (BD-FEN-01) ---
    {"upazila": "Feni Sadar",       "district": "Feni",       "region_id": "BD-FEN-01", "lat": 23.0159, "lon": 91.3976, "primary_aez": 23, "secondary_aezs": [19]},
    {"upazila": "Daganbhuiyan",     "district": "Feni",       "region_id": "BD-FEN-01", "lat": 22.9375, "lon": 91.3083, "primary_aez": 19, "secondary_aezs": [23]},
    {"upazila": "Sonagazi",         "district": "Feni",       "region_id": "BD-FEN-01", "lat": 22.8500, "lon": 91.3917, "primary_aez": 19, "secondary_aezs": [23]},
    {"upazila": "Chhagalnaiya",     "district": "Feni",       "region_id": "BD-FEN-01", "lat": 23.0389, "lon": 91.5139, "primary_aez": 23, "secondary_aezs": [22]},
    {"upazila": "Parshuram",        "district": "Feni",       "region_id": "BD-FEN-01", "lat": 23.2139, "lon": 91.4417, "primary_aez": 22, "secondary_aezs": [23]},
    {"upazila": "Fulgazi",          "district": "Feni",       "region_id": "BD-FEN-01", "lat": 23.1333, "lon": 91.4333, "primary_aez": 22, "secondary_aezs": [23]}
]

# 4. BARC FRG-2024 Section 7.1 Rice Nutrient Lookup Table (Elemental kg/ha by Soil Status)
RICE_CROP_TIERS = [
    {
        "season": "Boro", "tier_name": "Boro_HYV_7.5t", "yield_goal_t_ha": 7.5,
        "representative_varieties": "BRRI dhan29, BRRI dhan58, BRRI dhan89, BRRI dhan92, BRRI dhan96, Bangabandhu dhan100, BRRI dhan102, Binadhan-14, Binadhan-24, Binadhan-25",
        "organic_manure_t_ha": 2.0,
        "rates_by_status": {
            "N":  {"VL-L": 174.0, "L-M": 116.0, "M-Opt": 58.0, "Opt-H": 30.0},
            "P":  {"VL-L": 18.0,  "L-M": 12.0,  "M-Opt": 6.0,  "Opt-H": 3.0},
            "K":  {"VL-L": 120.0, "L-M": 80.0,  "M-Opt": 40.0, "Opt-H": 20.0},
            "S":  {"VL-L": 18.0,  "L-M": 12.0,  "M-Opt": 6.0,  "Opt-H": 6.0},
            "Zn": {"VL-L": 2.6,   "L-M": 1.3,   "M-Opt": 0.6,  "Opt-H": 0.0}
        }
    },
    {
        "season": "Boro", "tier_name": "Boro_HYV_6.0t", "yield_goal_t_ha": 6.0,
        "representative_varieties": "BRRI dhan28, BRRI dhan50, BRRI dhan63, BRRI dhan67, BRRI dhan81, BRRI dhan84, BRRI dhan86, BRRI dhan88, Binadhan-8, Binadhan-10",
        "organic_manure_t_ha": 2.0,
        "rates_by_status": {
            "N":  {"VL-L": 138.0, "L-M": 92.0, "M-Opt": 46.0, "Opt-H": 23.0},
            "P":  {"VL-L": 15.0,  "L-M": 10.0, "M-Opt": 5.0,  "Opt-H": 2.0},
            "K":  {"VL-L": 96.0,  "L-M": 64.0, "M-Opt": 32.0, "Opt-H": 16.0},
            "S":  {"VL-L": 15.0,  "L-M": 10.0, "M-Opt": 5.0,  "Opt-H": 5.0},
            "Zn": {"VL-L": 2.0,   "L-M": 1.0,  "M-Opt": 0.5,  "Opt-H": 0.0}
        }
    },
    {
        "season": "T. Aman", "tier_name": "T_Aman_HYV_6.0t", "yield_goal_t_ha": 6.0,
        "representative_varieties": "BRRI dhan72, BRRI dhan73, BRRI dhan87, BRRI dhan93, BRRI dhan94, BRRI dhan95, BRRI dhan103, Binadhan-16, Binadhan-17, Binadhan-22, Binadhan-23",
        "organic_manure_t_ha": 0.0,
        "rates_by_status": {
            "N":  {"VL-L": 90.0, "L-M": 60.0, "M-Opt": 30.0, "Opt-H": 15.0},
            "P":  {"VL-L": 15.0, "L-M": 10.0, "M-Opt": 5.0,  "Opt-H": 2.5},
            "K":  {"VL-L": 81.0, "L-M": 54.0, "M-Opt": 27.0, "Opt-H": 14.0},
            "S":  {"VL-L": 12.0, "L-M": 8.0,  "M-Opt": 4.0,  "Opt-H": 4.0},
            "Zn": {"VL-L": 1.8,  "L-M": 0.9,  "M-Opt": 0.4,  "Opt-H": 0.0}
        }
    },
    {
        "season": "T. Aman", "tier_name": "T_Aman_HYV_5.0t", "yield_goal_t_ha": 5.0,
        "representative_varieties": "BR22, BR23, BRRI dhan30, BRRI dhan33, BRRI dhan46, BRRI dhan49, BRRI dhan51, BRRI dhan52, BRRI dhan62, BRRI dhan70, BRRI dhan71, BRRI dhan75, BRRI dhan79, Binadhan-7, Binadhan-11",
        "organic_manure_t_ha": 0.0,
        "rates_by_status": {
            "N":  {"VL-L": 72.0, "L-M": 48.0, "M-Opt": 24.0, "Opt-H": 12.0},
            "P":  {"VL-L": 12.0, "L-M": 8.0,  "M-Opt": 4.0,  "Opt-H": 2.0},
            "K":  {"VL-L": 66.0, "L-M": 44.0, "M-Opt": 22.0, "Opt-H": 11.0},
            "S":  {"VL-L": 9.0,  "L-M": 6.0,  "M-Opt": 3.0,  "Opt-H": 3.0},
            "Zn": {"VL-L": 1.4,  "L-M": 0.7,  "M-Opt": 0.3,  "Opt-H": 0.0}
        }
    },
    {
        "season": "Aus", "tier_name": "Aus_HYV_5.0t", "yield_goal_t_ha": 5.0,
        "representative_varieties": "BRRI dhan48, BRRI dhan82, BRRI dhan85, BRRI dhan98, BRRI dhan106, Binadhan-21",
        "organic_manure_t_ha": 0.0,
        "rates_by_status": {
            "N":  {"VL-L": 72.0, "L-M": 48.0, "M-Opt": 24.0, "Opt-H": 12.0},
            "P":  {"VL-L": 12.0, "L-M": 8.0,  "M-Opt": 4.0,  "Opt-H": 2.0},
            "K":  {"VL-L": 66.0, "L-M": 44.0, "M-Opt": 22.0, "Opt-H": 11.0},
            "S":  {"VL-L": 9.0,  "L-M": 6.0,  "M-Opt": 3.0,  "Opt-H": 3.0},
            "Zn": {"VL-L": 1.4,  "L-M": 0.7,  "M-Opt": 0.3,  "Opt-H": 0.0}
        }
    }
]

def build_upazila_and_aez_files():
    # 1. Build Upazila-to-AEZ Lookup JSON
    upazila_lookup = {}
    for item in UPAZILA_DIRECTORY:
        aez_id = item["primary_aez"]
        aez_meta = AEZ_LAND_TYPE_PROFILES[aez_id]
        key = item["upazila"].strip().lower()
        upazila_lookup[key] = {
            **item,
            "aez_name": aez_meta["aez_name"],
            "default_land_type": aez_meta["default_land_type"],
            "available_land_types": list(aez_meta["by_land_type"].keys()),
            "land_type_distribution_pct": aez_meta["land_type_pct"],
            "soil_texture": aez_meta["soil_texture"],
            "pH_range": aez_meta["pH_range"],
            "liming_required": aez_meta["liming_required"],
            "special_rule": aez_meta["special_rule"],
            "nutrient_status_by_land_type": aez_meta["by_land_type"]
        }

    with open(f"{OUTPUT_DIR}/upazila_aez_soil_lookup.json", "w", encoding="utf-8") as f:
        json.dump(upazila_lookup, f, indent=2, ensure_ascii=False)

    # 2. Build (AEZ_ID, Land_Type, Crop_Tier) Prescription Matrix CSV
    guideline_rows = []
    soil_rows = []

    for aez_id, aez_meta in AEZ_LAND_TYPE_PROFILES.items():
        for land_type, status_dict in aez_meta["by_land_type"].items():
            soil_rows.append({
                "aez_id": aez_id,
                "aez_name": aez_meta["aez_name"],
                "land_type": land_type,
                "is_dominant_land_type": (land_type == aez_meta["default_land_type"]),
                "soil_texture": aez_meta["soil_texture"],
                "pH_range": aez_meta["pH_range"],
                "liming_required": aez_meta["liming_required"],
                "N_status": status_dict["N"], "P_status": status_dict["P"],
                "K_status": status_dict["K"], "S_status": status_dict["S"],
                "Zn_status": status_dict["Zn"], "B_status": status_dict["B"],
                "special_rule": aez_meta["special_rule"]
            })

            for tier in RICE_CROP_TIERS:
                N_kg  = tier["rates_by_status"]["N"][status_dict["N"]]
                P_kg  = tier["rates_by_status"]["P"][status_dict["P"]]
                K_kg  = tier["rates_by_status"]["K"][status_dict["K"]]
                S_kg  = tier["rates_by_status"]["S"][status_dict["S"]]
                Zn_kg = tier["rates_by_status"]["Zn"][status_dict["Zn"]]

                urea_kg_ha   = round(N_kg * CONVERSION_FACTORS["N_to_Urea"], 1)
                tsp_kg_ha    = round(P_kg * CONVERSION_FACTORS["P_to_TSP_or_DAP"], 1)
                mop_kg_ha    = round(K_kg * CONVERSION_FACTORS["K_to_MoP"], 1)
                gypsum_kg_ha = round(S_kg * CONVERSION_FACTORS["S_to_Gypsum"], 1)
                znso4_kg_ha  = round(Zn_kg * CONVERSION_FACTORS["Zn_to_ZnSO4_hepta"], 1)

                c_dec = CONVERSION_FACTORS["ha_to_decimal_g"]
                urea_g_dec   = round(urea_kg_ha * c_dec)
                tsp_g_dec    = round(tsp_kg_ha * c_dec)
                mop_g_dec    = round(mop_kg_ha * c_dec)
                gypsum_g_dec = round(gypsum_kg_ha * c_dec)
                znso4_g_dec  = round(znso4_kg_ha * c_dec)

                guideline_rows.append({
                    "aez_id": aez_id,
                    "aez_name": aez_meta["aez_name"],
                    "land_type": land_type,
                    "season": tier["season"],
                    "crop_tier": tier["tier_name"],
                    "yield_goal_t_ha": tier["yield_goal_t_ha"],
                    "varieties": tier["representative_varieties"],
                    "N_kg_ha": N_kg, "P_kg_ha": P_kg, "K_kg_ha": K_kg, "S_kg_ha": S_kg, "Zn_kg_ha": Zn_kg,
                    "Urea_kg_ha": urea_kg_ha, "TSP_kg_ha": tsp_kg_ha, "MoP_kg_ha": mop_kg_ha,
                    "Gypsum_kg_ha": gypsum_kg_ha, "ZnSO4_hepta_kg_ha": znso4_kg_ha,
                    "Urea_g_per_decimal": urea_g_dec, "TSP_g_per_decimal": tsp_g_dec,
                    "MoP_g_per_decimal": mop_g_dec, "Gypsum_g_per_decimal": gypsum_g_dec,
                    "ZnSO4_g_per_decimal": znso4_g_dec,
                    "Urea_split_1_basal_g_dec": round(urea_g_dec / 3.0),
                    "Urea_split_2_tillering_g_dec": round(urea_g_dec / 3.0),
                    "Urea_split_3_pre_PI_g_dec": urea_g_dec - 2 * round(urea_g_dec / 3.0),
                    "organic_manure_t_ha": tier["organic_manure_t_ha"]
                })

    pd.DataFrame(soil_rows).to_csv(f"{OUTPUT_DIR}/regional_soil_profiles.csv", index=False)
    pd.DataFrame(guideline_rows).to_csv(f"{OUTPUT_DIR}/fertilizer_guidelines.csv", index=False)

    print(f"Saved {len(upazila_lookup)} Upazilas -> {OUTPUT_DIR}/upazila_aez_soil_lookup.json")
    print(f"Saved {len(soil_rows)} (AEZ, Land_Type) profiles -> {OUTPUT_DIR}/regional_soil_profiles.csv")
    print(f"Saved {len(guideline_rows)} prescriptions -> {OUTPUT_DIR}/fertilizer_guidelines.csv")

if __name__ == "__main__":
    build_upazila_and_aez_files()