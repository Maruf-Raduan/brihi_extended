"""Add the full cropping pattern ("Boro - Fallow - T. Aman") to frg2024_ch8_rice_patterns.csv.

The CSV keeps only the rice rows of each Chapter 8 pattern; the other crops (fallow, mustard, potato...) are in the raw
transcription. Pattern ids are numbered exactly as extract_frg_ch8_manual.py numbers them (one per raw line, in order),
so the two files join on pattern_id.  Run from backend/:  uv run python scripts/frg/add_ch8_pattern_names.py
"""
import csv
from pathlib import Path

RAW = Path("data/raw/frg/frg2024_ch8_patterns_raw.txt")
CSV = Path("data/reference/frg/frg2024_ch8_rice_patterns.csv")

names, n = {}, 0
for line in RAW.read_text(encoding="utf-8").splitlines():
    if not line.strip() or line.startswith("#"):
        continue
    aez, pg, _of, body = line.split("|", 3)
    n += 1
    pid = f"ch8-aez{int(aez)}-p{int(pg)}-{n:03d}"
    names[pid] = " - ".join(part.split(":")[1].strip() for part in body.split(";"))

rows = list(csv.DictReader(CSV.open(encoding="utf-8-sig")))
missing = {r["pattern_id"] for r in rows} - set(names)
assert not missing, f"pattern ids not in the raw file: {sorted(missing)[:5]}"
cols = [c for c in rows[0] if c != "pattern"]
cols.insert(cols.index("pattern_id") + 1, "pattern")
for r in rows:
    r["pattern"] = names[r["pattern_id"]]
with CSV.open("w", newline="", encoding="utf-8") as fh:
    w = csv.DictWriter(fh, fieldnames=cols, lineterminator="\n")
    w.writeheader()
    w.writerows(rows)
print(f"{len(rows)} rows, {len({r['pattern_id'] for r in rows})} patterns named")
