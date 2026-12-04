"""
=============================================================================
BRRI Rice Variety Scraper & Multi-Dataset Generator
=============================================================================
Source: BRRI Rice Profile (https://riceprofile.brri.gov.bd/varieties)

Generates 3 structured, relational datasets in `data/raw/`:
  1. rice_varieties.csv           - General variety traits (ID, name, maturity, yield, height)
  2. variety_seasons.csv          - Seasonality, agro-ecological suitability, and planting windows
  3. rice_crop_coefficients.csv   - FAO-56 crop coefficients (Kc) and growth stage durations

Also preserves:
  4. brri_rice_varieties_raw.csv  - Complete raw Bengali text extraction for RAG/LLM search.

Features:
  - Robust scraping with caching (skips already fetched pages unless --force)
  - Accurate HTML parsing (<dl> metadata, <h1> titles, <h3>/<h4> sections)
  - Bengali-to-English digit conversion and variety name standardization
  - Sowing/transplanting window and seedling age extraction from cultivation text
  - FAO-56 Table 12 single crop coefficient curve calculation
=============================================================================
"""

import os
import re
import sys
import time
import json
import argparse
import requests
import pandas as pd
from bs4 import BeautifulSoup

# Ensure UTF-8 output on Windows terminal
if sys.stdout.encoding != "utf-8":
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass

# =============================================================================
# CONSTANTS & CONFIGURATION
# =============================================================================
BASE_LIST_URL = "https://riceprofile.brri.gov.bd/varieties"
_ROOT         = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA_DIR      = os.path.join(_ROOT, "data", "reference", "brri")   # processed CSVs
RAW_DIR       = os.path.join(_ROOT, "data", "raw", "brri")         # cache + raw dump
CACHE_FILE    = os.path.join(RAW_DIR, ".brri_cache.json")
HEADERS       = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
                  "(KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
}
BN_TO_EN = str.maketrans("০১২৩৪৫৬৭৮৯", "0123456789")

# FAO-56 Stage Ratios & Kc values for Rice (Paddy / Flooded)
# Source: FAO Irrigation and Drainage Paper No. 56, Tables 11 & 12
FAO56_RICE_KC = {
    "initial":     {"kc": 1.05, "ratio": 0.20, "desc": "Seedling / establishment"},
    "development": {"kc": 1.15, "ratio": 0.25, "desc": "Tillering & stem elongation"},
    "mid":         {"kc": 1.20, "ratio": 0.35, "desc": "Panicle initiation, flowering, grain filling"},
    "late":        {"kc": 0.90, "ratio": 0.20, "desc": "Ripening & harvest"},
}


# =============================================================================
# MODULE 1: TEXT CLEANING & EXTRACTION UTILITIES
# =============================================================================
def bn_to_float(text: str):
    """Converts Bengali numerals in a string to a Python float."""
    if not text:
        return None
    en_text = text.translate(BN_TO_EN)
    matches = re.findall(r"\d+(?:\.\d+)?", en_text)
    return float(matches[0]) if matches else None


def clean_text(text: str) -> str:
    """Normalizes whitespace and removes trailing punctuation."""
    if not text:
        return ""
    text = re.sub(r"[\r\n\t]+", " ", text)
    text = re.sub(r"\s+", " ", text)
    return text.strip()


def clean_variety_mentions(text: str) -> str:
    """
    Strips out mentions of variety names (e.g. 'ব্রি ধান২৮', 'বি আর১৭', 'বিনা ধান৭')
    so that their numerical digits are not accidentally matched as yields or heights.
    """
    if not text:
        return ""
    # Remove Bengali/English variety mentions with numbers
    t = re.sub(r"(?:ব্রি\s*(?:হাইব্রিড\s*)?ধান|বি\s*আর|বিআর|বিনা\s*ধান|BRRI\s*dhan|BR|BINA\s*dhan)\s*[০-৯0-9]+", "", text)
    return t


def normalize_numbers(text: str) -> str:
    """
    Converts Bengali numerals to English and cleans spaces around decimal dots.
    e.g. '৩ . ৯৩ - ৫ . ৯৫ টন' -> '3.93 - 5.95 টন'
    """
    if not text:
        return ""
    en = text.translate(BN_TO_EN)
    en = re.sub(r"(\d+)\s*\.\s*(\d+)", r"\1.\2", en)
    return en


def parse_yield(yield_text: str):
    """
    Extracts yield in metric tons per hectare (t/ha).
    Handles spaced decimals, ranges (averages min and max), and avoids variety numbers.
    """
    if not yield_text:
        return None
    cleaned = normalize_numbers(clean_variety_mentions(yield_text))

    # 1. Check for range near 'টন': e.g. '3.93 - 5.95 টন'
    m_range = re.search(r"(\d+(?:\.\d+)?)\s*[-–]\s*(\d+(?:\.\d+)?)\s*টন", cleaned)
    if m_range:
        v1, v2 = float(m_range.group(1)), float(m_range.group(2))
        if 1.0 <= v1 <= 15.0 and 1.0 <= v2 <= 15.0:
            return round((v1 + v2) / 2.0, 2)

    # 2. Check for single value near 'টন': e.g. '৭.৩ টন' or '৪.০ টন/হে'
    m_single = re.search(r"(\d+(?:\.\d+)?)\s*টন", cleaned)
    if m_single:
        val = float(m_single.group(1))
        if 1.0 <= val <= 15.0:
            return val

    # 3. Fallback: find any number in realistic rice yield range (1.0 to 12.0 t/ha)
    nums = [float(n) for n in re.findall(r"\d+(?:\.\d+)?", cleaned)]
    valid = [n for n in nums if 1.0 <= n <= 12.0]
    return valid[0] if valid else None


def parse_maturity(duration_text: str):
    """
    Extracts total crop maturity duration in days.
    Handles 'দিন', 'দিনে', ranges, and filters to realistic rice maturity (70 to 220 days).
    """
    if not duration_text:
        return None
    cleaned = normalize_numbers(clean_variety_mentions(duration_text))

    # 1. Check for range near দিন / দিনে
    m_range = re.search(r"(\d+)\s*[-–]\s*(\d+)\s*দিন[েো]?", cleaned)
    if m_range:
        v1, v2 = float(m_range.group(1)), float(m_range.group(2))
        if 70 <= v1 <= 220 and 70 <= v2 <= 220:
            return round((v1 + v2) / 2.0, 1)

    # 2. Look for single value near দিন / দিনে in realistic range
    matches = re.finditer(r"(\d+)\s*দিন[েো]?", cleaned)
    valid_matches = []
    for m in matches:
        val = float(m.group(1))
        if 70 <= val <= 220:
            valid_matches.append(val)
    if valid_matches:
        return valid_matches[0]

    # 3. Fallback: find any number in realistic maturity range (70 to 220 days)
    nums = [float(n) for n in re.findall(r"\d+", cleaned)]
    valid = [n for n in nums if 70 <= n <= 220]
    return valid[0] if valid else None


def parse_plant_height(chars_text: str):
    """
    Extracts plant height in centimeters (cm).
    Only extracts when explicitly referenced with 'উচ্চতা' or 'সেমি/সে.মি.'.
    Returns None if not documented in the official profile.
    """
    if not chars_text:
        return None
    cleaned = normalize_numbers(clean_variety_mentions(chars_text))

    # 1. Explicitly after 'উচ্চতা': e.g. 'উচ্চতা ৯৭ সে. মি.' or 'উচ্চতা ১০০-১০৫ সেমি'
    m_range = re.search(r"উচ্চতা\s*(?:প্রায়)?\s*(\d+(?:\.\d+)?)\s*[-–]\s*(\d+(?:\.\d+)?)\s*সে", cleaned)
    if m_range:
        v1, v2 = float(m_range.group(1)), float(m_range.group(2))
        if 50.0 <= v1 <= 200.0 and 50.0 <= v2 <= 200.0:
            return round((v1 + v2) / 2.0, 1)

    m_h = re.search(r"উচ্চতা\s*(?:প্রায়)?\s*(\d+(?:\.\d+)?)\s*সে", cleaned)
    if m_h:
        val = float(m_h.group(1))
        if 50.0 <= val <= 200.0:
            return val

    # 2. Look for measurement with 'সে.মি.' or 'সেমি' in realistic range (50-200 cm)
    m_cm = re.search(r"(\d+(?:\.\d+)?)\s*সে\.?\s*মি", cleaned)
    if m_cm:
        val = float(m_cm.group(1))
        if 50.0 <= val <= 200.0:
            return val

    # Strict compliance: if not found, leave None (do NOT guess)
    return None



def standardize_variety(bn_name: str, url_id: str):

    """
    Standardizes variety names from Bengali to English convention:
      'ব্রি ধান৬৮'            -> ('BRRI dhan68', 'BRRI_068')
      'বি আর১৭'               -> ('BR17', 'BR_017')
      'ব্রি হাইব্রিড ধান১'    -> ('BRRI hybrid dhan1', 'BRRI_H01')
      'বঙ্গবন্ধু ধান১০০'      -> ('BRRI dhan100 (Bangabandhu dhan100)', 'BRRI_100')
    """
    en_str = bn_name.translate(BN_TO_EN)
    m = re.findall(r"\d+", en_str)
    num = int(m[0]) if m else None

    if "হাইব্রিড" in bn_name:
        if num is not None:
            return f"BRRI hybrid dhan{num}", f"BRRI_H{num:02d}"
        return f"BRRI hybrid {bn_name}", f"BRRI_H_{url_id}"
    elif "বি আর" in bn_name or "বিআর" in bn_name or "বি. আর" in bn_name:
        if num is not None:
            return f"BR{num}", f"BR_{num:02d}"
        return f"BR {bn_name}", f"BR_{url_id}"
    elif "ব্রি ধান" in bn_name:
        if num is not None:
            display_name = f"BRRI dhan{num}"
            if "বঙ্গবন্ধু" in bn_name:
                display_name += " (Bangabandhu dhan100)"
            return display_name, f"BRRI_{num:03d}"
        return f"BRRI dhan {bn_name}", f"BRRI_{url_id}"
    else:
        if num is not None:
            return f"BRRI dhan{num}", f"BRRI_{num:03d}"
        clean = clean_text(bn_name)
        return clean if clean else f"BRRI Variety {url_id}", f"BRRI_{url_id}"


def standardize_season(season_bn: str) -> str:
    """Translates Bengali season names into standard English."""
    if not season_bn:
        return ""
    s = season_bn.strip()
    seasons = []
    if "বোরো" in s or "বোরো" in s:
        seasons.append("Boro")
    if "আমন" in s:
        seasons.append("Aman")
    if "আউশ" in s:
        seasons.append("Aus")
    return ", ".join(seasons) if seasons else clean_text(season_bn)


def extract_cultivation_details(cultivation_text: str):
    """
    Extracts structured cultivation details from Bengali text:
      - Sowing window (বীজ বপন)
      - Seedling age in days (চারা বয়স)
      - Transplanting window (চারা রোপণের সময়)
    """
    sowing_window = ""
    transplanting_window = ""
    seedling_age = ""

    # Sowing window: look after বীজ বপন until next numbered section or newline
    m_sow = re.search(r"বপন[ঃ:]?\s*(.*?)(?=[২-৯]\s*[\.:]|\n|\r|$)", cultivation_text)
    if m_sow:
        raw_sow = m_sow.group(1).split("(")[0]
        sowing_window = clean_text(raw_sow)

    # Seedling age: look for চারা বয়স
    en_cult = cultivation_text.translate(BN_TO_EN)
    m_age = re.search(r"চারা(?:র)?\s*বয়স.*?(\d+\s*[-–]\s*\d+|\d+)\s*দিন", en_cult)
    if m_age:
        seedling_age = m_age.group(1).replace(" ", "")

    # Transplanting window: look specifically for রোপণের সময় / রোপণকাল
    m_trans = re.search(r"রোপণ(?:ের\s*সময়|\s*কাল)[ঃ:]?\s*(.*?)(?=[৪-৯]\s*[\.:]|\n|\r|$)", cultivation_text)
    if not m_trans:
        m_trans = re.search(r"৩\s*[\.:]\s*[^৪]*?রোপণ[^৪]*?[ঃ:]?\s*(.*?)(?=[৪-৯]\s*[\.:]|\n|\r|$)", cultivation_text)
    if m_trans:
        raw_trans = m_trans.group(1).split("(")[0]
        transplanting_window = clean_text(raw_trans)

    # Combined planting window summary
    parts = []
    if sowing_window:
        parts.append(f"বপন: {sowing_window}")
    if transplanting_window:
        parts.append(f"রোপণ: {transplanting_window}")
    if seedling_age:
        parts.append(f"চারা বয়স: {seedling_age} দিন")

    summary = " | ".join(parts) if parts else clean_text(cultivation_text[:80])
    return sowing_window, transplanting_window, seedling_age, summary


# =============================================================================
# MODULE 2: SCRAPING & HTML PARSING
# =============================================================================
def get_all_variety_urls(max_pages=10) -> list:
    """Discovers all variety detail URLs by paging through BRRI Rice Profile."""
    variety_urls = []
    print(f"Scanning BRRI Rice Profile pages (up to {max_pages} pages)...")
    for page in range(1, max_pages + 1):
        url = f"{BASE_LIST_URL}?page={page}"
        try:
            res = requests.get(url, headers=HEADERS, timeout=20)
            if res.status_code != 200:
                break
            soup = BeautifulSoup(res.text, "html.parser")
            page_urls = []
            for a in soup.find_all("a", href=True):
                href = a["href"]
                if "/varieties/" in href and href not in variety_urls and href not in page_urls:
                    page_urls.append(href)
            if not page_urls:
                break
            variety_urls.extend(page_urls)
            print(f"  Page {page}: found {len(page_urls)} varieties (total: {len(variety_urls)})")
            time.sleep(0.3)
        except Exception as e:
            print(f"  Warning: failed to read page {page}: {e}")
            break
    print(f"Found {len(variety_urls)} unique variety URLs in total.\n")
    return variety_urls


def parse_variety_page(url: str, session: requests.Session) -> dict:
    """Fetches and parses a single BRRI variety detail page."""
    res = session.get(url, headers=HEADERS, timeout=20)
    res.raise_for_status()
    soup = BeautifulSoup(res.text, "html.parser")

    url_id = url.rstrip("/").split("/")[-1]

    # 1. Variety Name
    h1 = soup.find("h1")
    variety_name_bn = clean_text(h1.get_text()) if h1 else ""
    if not variety_name_bn:
        h2 = soup.find("h2")
        variety_name_bn = clean_text(h2.get_text()) if h2 else f"BRRI_{url_id}"

    variety_name_en, variety_id = standardize_variety(variety_name_bn, url_id)

    # 2. Metadata definition list (<dl><dt>...<dd>...)
    meta = {}
    dl = soup.find("dl")
    if dl:
        for dt, dd in zip(dl.find_all("dt"), dl.find_all("dd")):
            k = clean_text(dt.get_text())
            v = clean_text(dd.get_text())
            meta[k] = v

    # 3. Main content sections from <h3> / <h4> headings
    sections = {}
    for h in soup.find_all(["h3", "h4"]):
        heading = clean_text(h.get_text())
        nxt = h.find_next_sibling()
        texts = []
        while nxt and nxt.name not in ["h3", "h4"]:
            txt = clean_text(nxt.get_text(" ", strip=True))
            if txt:
                texts.append(txt)
            nxt = nxt.find_next_sibling()
        sections[heading] = " ".join(texts).strip()

    characteristics_bn = sections.get("জাতের বৈশিষ্ট্য", "")
    duration_text_bn    = sections.get("জীবনকাল", "")
    yield_text_bn       = sections.get("ফলন", "")
    cultivation_text_bn = sections.get("চাষাবাদ পদ্ধতি", "")
    special_req_bn      = sections.get("বিশেষ প্রয়োজনীয়তা", "")
    intro_bn            = sections.get("জাত পরিচিতি", "")
    amylose_bn          = sections.get("অ্যামিলোজ", "")

    maturity_days = parse_maturity(duration_text_bn)
    yield_t_ha    = parse_yield(yield_text_bn)
    height_cm     = parse_plant_height(characteristics_bn)

    season_bn = meta.get("মৌসুম", "")
    season_en = standardize_season(season_bn)
    suitable_area = meta.get("উপযুক্ত এলাকা", "")
    land_type = meta.get("জমির ধরন", "")
    cropping_pattern = meta.get("শস্য বিন্যাস", "")

    sow_win, trans_win, seedling_age, planting_window = extract_cultivation_details(cultivation_text_bn)

    return {
        "variety_id": variety_id,
        "variety_name": variety_name_en,
        "variety_name_bn": variety_name_bn,
        "season": season_en,
        "season_bn": season_bn,
        "maturity_days": maturity_days,
        "duration_text_bn": duration_text_bn,
        "yield_t_ha": yield_t_ha,
        "yield_text_bn": yield_text_bn,
        "plant_height_cm": height_cm,
        "plant_height_m": round(height_cm / 100.0, 2) if height_cm else None,
        "suitable_area": suitable_area,
        "land_type": land_type,
        "cropping_pattern": cropping_pattern,
        "sowing_window": sow_win,
        "transplanting_window": trans_win,
        "seedling_age_days": seedling_age,
        "planting_window": planting_window,
        "amylose_percent": bn_to_float(amylose_bn),
        "characteristics_bn": characteristics_bn,
        "cultivation_and_irrigation_text_bn": cultivation_text_bn,
        "special_requirements_bn": special_req_bn,
        "intro_bn": intro_bn,
        "source_url": url,
    }



# =============================================================================
# MODULE 3: DATASET GENERATION (STEP 1 & STEP 3)
# =============================================================================
def generate_datasets(records: list):
    """
    Splits the parsed records into the 3 modular CSV datasets + raw CSV.
    """
    os.makedirs(DATA_DIR, exist_ok=True)
    os.makedirs(RAW_DIR, exist_ok=True)

    df_master = pd.DataFrame(records)

    # -------------------------------------------------------------------------
    # Dataset A: rice_varieties.csv
    # Contains unique variety general traits
    # -------------------------------------------------------------------------
    cols_a = [
        "variety_id",
        "variety_name",
        "variety_name_bn",
        "season",
        "maturity_days",
        "yield_t_ha",
        "plant_height_cm",
        "source_url"
    ]
    df_varieties = df_master[cols_a].drop_duplicates(subset=["variety_id"]).copy()
    varieties_csv = os.path.join(DATA_DIR, "rice_varieties.csv")
    df_varieties.to_csv(varieties_csv, index=False, encoding="utf-8-sig")

    # -------------------------------------------------------------------------
    # Dataset B: variety_seasons.csv
    # Variety-season links, suitability, planting windows, and cropping pattern
    # -------------------------------------------------------------------------
    cols_b = [
        "variety_id",
        "variety_name",
        "season",
        "suitable_area",
        "planting_window",
        "sowing_window",
        "transplanting_window",
        "seedling_age_days",
        "land_type",
        "cropping_pattern",
        "source_url"
    ]
    df_seasons = df_master[cols_b].copy()
    seasons_csv = os.path.join(DATA_DIR, "variety_seasons.csv")
    df_seasons.to_csv(seasons_csv, index=False, encoding="utf-8-sig")

    # -------------------------------------------------------------------------
    # Dataset C: rice_crop_coefficients.csv
    # FAO-56 Table 12 single Kc values and variety-specific stage lengths (days)
    # -------------------------------------------------------------------------
    kc_rows = []
    for _, row in df_master.iterrows():
        v_id = row["variety_id"]
        v_name = row["variety_name"]
        maturity = row["maturity_days"]
        url = row["source_url"]

        # Default maturity if missing from web page (average rice maturity ~135d)
        eff_maturity = int(maturity) if pd.notnull(maturity) and maturity > 0 else 135

        # Calculate integer days per stage that sum exactly to maturity
        # Initial: 20%, Dev: 25%, Mid: 35%, Late: 20%
        d_ini = round(eff_maturity * FAO56_RICE_KC["initial"]["ratio"])
        d_dev = round(eff_maturity * FAO56_RICE_KC["development"]["ratio"])
        d_mid = round(eff_maturity * FAO56_RICE_KC["mid"]["ratio"])
        d_late = eff_maturity - (d_ini + d_dev + d_mid)  # balances to exact total

        stage_allocations = [
            ("initial",     FAO56_RICE_KC["initial"]["kc"],     d_ini),
            ("development", FAO56_RICE_KC["development"]["kc"], d_dev),
            ("mid",         FAO56_RICE_KC["mid"]["kc"],         d_mid),
            ("late",        FAO56_RICE_KC["late"]["kc"],        d_late),
        ]

        for stage_name, kc_val, stage_len in stage_allocations:
            kc_rows.append({
                "variety_id": v_id,
                "variety_name": v_name,
                "stage": stage_name,
                "kc_value": kc_val,
                "stage_length_days": stage_len,
                "source_url": url,
                "source_type": "FAO-56 Paper Table 12 & BRRI Official Profile",
            })

    df_kc = pd.DataFrame(kc_rows)
    kc_csv = os.path.join(DATA_DIR, "rice_crop_coefficients.csv")
    df_kc.to_csv(kc_csv, index=False, encoding="utf-8-sig")

    # -------------------------------------------------------------------------
    # Dataset D: brri_rice_varieties_raw.csv
    # Complete raw extraction with full Bengali text (for RAG / LLM search)
    # -------------------------------------------------------------------------
    raw_csv = os.path.join(RAW_DIR, "brri_rice_varieties_raw.csv")
    df_master.to_csv(raw_csv, index=False, encoding="utf-8-sig")

    return {
        "varieties_csv": varieties_csv,
        "seasons_csv": seasons_csv,
        "kc_csv": kc_csv,
        "raw_csv": raw_csv,
        "total_varieties": len(df_varieties),
        "total_kc_rows": len(df_kc),
    }


# =============================================================================
# MODULE 4: PILOT SUBSET FILTER (FOR THE 5 STUDY REGIONS)
# =============================================================================
PILOT_TARGET_IDS = [
    # Boro season key varieties (High adoption in Mymensingh, Rangpur, Sylhet haor, Coastal Khulna)
    "BRRI_028", "BRRI_029", "BRRI_068", "BRRI_088", "BRRI_089", "BRRI_092",
    # Coastal Saline tolerant (Khulna & Feni)
    "BRRI_047", "BRRI_067", "BRRI_097",
    # Aman season (Transplanted Aman / Ropa Aman - across all regions)
    "BRRI_049", "BRRI_051", "BRRI_052", "BRRI_087", "BRRI_095",
    # Drought tolerant Aman (Rangpur)
    "BRRI_056", "BRRI_071",
    # Aus season (Pre-monsoon - Mymensingh, Rangpur)
    "BRRI_048", "BRRI_082", "BRRI_085",
]


# =============================================================================
# MAIN EXECUTION
# =============================================================================
def main():
    parser = argparse.ArgumentParser(
        description="Scrape BRRI Rice Profile and build modular FAO-56 irrigation datasets."
    )
    parser.add_argument(
        "--pilot", action="store_true",
        help="Scrape only 15-20 key source-verified pilot varieties for the 5 study regions."
    )
    parser.add_argument(
        "--force", action="store_true",
        help="Re-scrape all pages from the website, ignoring the local cache."
    )
    parser.add_argument(
        "--max-pages", type=int, default=10,
        help="Maximum list pages to scrape (default: 10, covering all ~99 varieties)."
    )
    args = parser.parse_args()

    os.makedirs(DATA_DIR, exist_ok=True)
    os.makedirs(RAW_DIR, exist_ok=True)
    records = []

    # Check cache
    if os.path.exists(CACHE_FILE) and not args.force:
        print(f"Loading cached variety records from {CACHE_FILE}...")
        with open(CACHE_FILE, "r", encoding="utf-8") as f:
            records = json.load(f)
        print(f"Loaded {len(records)} records from cache. Re-applying verified extraction rules...")
        for r in records:
            if "yield_text_bn" in r:
                r["yield_t_ha"] = parse_yield(r["yield_text_bn"])
            if "duration_text_bn" in r:
                r["maturity_days"] = parse_maturity(r["duration_text_bn"])
            if "characteristics_bn" in r:
                r["plant_height_cm"] = parse_plant_height(r["characteristics_bn"])
                r["plant_height_m"] = round(r["plant_height_cm"] / 100.0, 2) if r["plant_height_cm"] else None
            if "cultivation_and_irrigation_text_bn" in r:
                sow_win, trans_win, s_age, p_win = extract_cultivation_details(r["cultivation_and_irrigation_text_bn"])
                r["sowing_window"] = sow_win
                r["transplanting_window"] = trans_win
                r["seedling_age_days"] = s_age
                r["planting_window"] = p_win
    else:
        urls = get_all_variety_urls(max_pages=args.max_pages)
        session = requests.Session()

        print(f"Scraping detail pages for {len(urls)} varieties...")
        for i, u in enumerate(urls, 1):
            try:
                rec = parse_variety_page(u, session)
                records.append(rec)
                print(f"[{i:02d}/{len(urls)}] Scraped: {rec['variety_name']} "
                      f"({rec['season']}) | Maturity: {rec['maturity_days']}d | "
                      f"Yield: {rec['yield_t_ha']} t/ha")
            except Exception as e:
                print(f"[{i:02d}/{len(urls)}] Failed {u}: {e}")
            time.sleep(0.3)

        # Save cache
        with open(CACHE_FILE, "w", encoding="utf-8") as f:
            json.dump(records, f, ensure_ascii=False, indent=2)
        print(f"\nSaved raw cache to {CACHE_FILE}")

    # If pilot mode is requested, filter records
    if args.pilot:
        print(f"\nFiltering to pilot varieties for the 5 study regions...")
        records = [
            r for r in records
            if r["variety_id"] in PILOT_TARGET_IDS or r["variety_name"] in PILOT_TARGET_IDS
        ]
        print(f"Selected {len(records)} pilot varieties.")

    # Generate the 3 CSV datasets
    summary = generate_datasets(records)

    print("\n" + "=" * 70)
    print("DATASET GENERATION COMPLETE")
    print("=" * 70)
    print(f"Total Varieties Processed : {summary['total_varieties']}")
    print(f"Total Kc Growth Rows      : {summary['total_kc_rows']}")
    print(f"\nCreated Files in '{DATA_DIR}':")
    print(f"  1. rice_varieties.csv          ({os.path.getsize(summary['varieties_csv']):,} bytes)")
    print(f"  2. variety_seasons.csv         ({os.path.getsize(summary['seasons_csv']):,} bytes)")
    print(f"  3. rice_crop_coefficients.csv  ({os.path.getsize(summary['kc_csv']):,} bytes)")
    print(f"  4. brri_rice_varieties_raw.csv ({os.path.getsize(summary['raw_csv']):,} bytes)")

    # Display sample data from each CSV
    print("\n" + "-" * 70)
    print("SAMPLE: rice_varieties.csv (First 5 varieties)")
    print("-" * 70)
    df_v = pd.read_csv(summary["varieties_csv"])
    print(df_v[["variety_id", "variety_name", "season", "maturity_days", "yield_t_ha"]].head(5).to_string(index=False))

    print("\n" + "-" * 70)
    print("SAMPLE: rice_crop_coefficients.csv (BRRI dhan68 & BRRI dhan28)")
    print("-" * 70)
    df_kc = pd.read_csv(summary["kc_csv"])
    sample_kc = df_kc[df_kc["variety_id"].isin(["BRRI_068", "BRRI_028"])]
    print(sample_kc[["variety_id", "variety_name", "stage", "kc_value", "stage_length_days"]].to_string(index=False))
    print("=" * 70)


if __name__ == "__main__":
    main()
