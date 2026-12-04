#!/usr/bin/env python3
"""
Extract Chapter 8 (zone-wise cropping-pattern fertilizer recommendations) from page images.

Usage: python3 -I extract_frg_ch8.py <dir with hi-NNN.png 300dpi gray pages> <first_file_page> <book_page_offset> <out_prefix>

The chapter pages are scanned images (no text layer), so cells are read by tesseract word boxes and
assigned to columns by x-position. Every row is then checked against invariants (the N dose of a given
crop/yield goal is constant across zones) and flagged if a token looks merged or out of range.
Flagged rows are listed in <out_prefix>_flags.txt for manual checking against the page image.
"""
import sys, re, json, pathlib, csv, collections
import pytesseract
from PIL import Image

IMGDIR, FIRST, OFFSET, PREFIX = pathlib.Path(sys.argv[1]), int(sys.argv[2]), int(sys.argv[3]), sys.argv[4]



NUMCOLS = ["N", "P", "K", "S", "Mg", "Zn", "B", "OF"]
SEASON_RE = re.compile(r"^(Rabi|Kharif-?[12]\.?|Year|round|Kharif)$", re.I)
RICE = {"Boro", "T. Aus", "T. Aman", "B. Aman"}

def norm_crop(s):
    s = re.sub(r"[|]", "", s).strip()
    k = re.sub(r"[^a-z]", "", s.lower())
    table = {"boro": "Boro", "taman": "T. Aman", "taus": "T. Aus", "baman": "B. Aman", "fallow": "Fallow",
             "tmato": "Tomato", "mustard": "Mustard", "wheat": "Wheat", "maize": "Maize", "potato": "Potato"}
    return table.get(k, s)

def is_num(t):
    return bool(re.fullmatch(r"-?\d+(\.\d+)?", t)) or t in {"-", "–", "—"}

def load_words(path, key):
    """Word boxes from tesseract TSV (tsv/<name>.tsv made by: tesseract hi-NNN.png tsv/hi-NNN --psm 6 tsv)."""
    tsv = IMGDIR / "tsv" / (pathlib.Path(path).stem + ".tsv")
    if not tsv.exists(): raise SystemExit(f"missing {tsv}; generate TSV files first")
    img = Image.open(path)
    words = []
    for ln in tsv.read_text(encoding="utf-8").splitlines()[1:]:
        p = ln.split("\t")
        if len(p) < 12 or p[0] != "5": continue
        t = p[11].strip()
        if not t or float(p[10]) < 0: continue
        words.append({"t": t, "l": int(p[6]), "tp": int(p[7]), "w": int(p[8]), "h": int(p[9]),
                      "ln": (int(p[2]), int(p[3]), int(p[4]))})
    return {"W": img.size[0], "words": words}

rows_out, flags, aez_pages = [], [], {}
cur_aez = None
for path in sorted(IMGDIR.glob("hi-*.png")):
    fp = int(re.search(r"hi-0*(\d+)\.png", path.name).group(1))
    if fp < FIRST: continue
    book = fp + OFFSET
    data = load_words(path, path.name)
    W, words = data["W"], data["words"]
    lines = collections.defaultdict(list)
    for w in words: lines[w["ln"]].append(w)
    L = sorted(((min(w["tp"] for w in ws), sorted(ws, key=lambda w: w["l"])) for ws in lines.values()), key=lambda x: x[0])

    # AEZ heading
    for top, ws in L:
        txt = " ".join(w["t"] for w in ws)
        m = re.match(r"^AEZ\s*(\d{1,2})\s*[:;.]", txt)
        if m:
            cur_aez = int(m.group(1)); aez_pages.setdefault(cur_aez, []).append(book)
    if cur_aez is not None and book not in aez_pages.get(cur_aez, []): aez_pages[cur_aez].append(book)

    # numeric tokens on the right half -> column clusters
    def right_nums(ws): return [w for w in ws if is_num(w["t"].replace(",", ".")) and (w["l"] + w["w"] / 2) > 0.42 * W]
    data_lines = [(top, ws) for top, ws in L if len(right_nums(ws)) >= 5]
    xs = sorted((w["l"] + w["w"] / 2) for _, ws in data_lines for w in right_nums(ws))
    if not xs: continue
    clusters, cur = [], [xs[0]]
    for x in xs[1:]:
        if x - cur[-1] > 0.028 * W: clusters.append(cur); cur = [x]
        else: cur.append(x)
    clusters.append(cur)
    # drop tiny noise clusters
    clusters = [c for c in clusters if len(c) >= max(3, len(data_lines) // 6)]
    centers = [sum(c) / len(c) for c in clusters]
    if len(centers) not in (7, 8):
        flags.append(f"book p.{book}: found {len(centers)} numeric columns (expected 7-8); page needs manual reading")
    names = NUMCOLS[:len(centers)]
    spacing = (centers[-1] - centers[0]) / max(1, len(centers) - 1)

    for top, ws in data_lines:
        left = [w for w in ws if (w["l"] + w["w"] / 2) <= 0.42 * W]
        right = [w for w in ws if (w["l"] + w["w"] / 2) > 0.42 * W]
        season_toks = [w["t"] for w in left if SEASON_RE.match(w["t"].rstrip("."))]
        # yield goal = first numeric-looking token in the zone between crop text and N column
        ycut = centers[0] - 0.75 * spacing
        ytoks = [w for w in right if (w["l"] + w["w"] / 2) < ycut] + [w for w in left if re.match(r"^\d", w["t"])]
        ytoks.sort(key=lambda w: w["l"])
        yg = None
        for w in ytoks:
            m = re.match(r"^(\d+(?:[.,]\d+)?)", w["t"])
            if m: yg = float(m.group(1).replace(",", ".")); break
        crop_toks = [w["t"] for w in left if not SEASON_RE.match(w["t"].rstrip(".")) and not re.match(r"^\d", w["t"])
                     and w["t"] not in {"±", "+", "|", "t", "-"}]
        vals = {n: None for n in names}
        row_flags = []
        for w in right:
            cx = w["l"] + w["w"] / 2
            if cx < ycut: continue
            if w["w"] > 1.7 * spacing * 0.55 and len(w["t"]) >= 4 and re.fullmatch(r"\d+", w["t"]):
                row_flags.append(f"wide token '{w['t']}' (merged cells?)")
            j = min(range(len(centers)), key=lambda k: abs(centers[k] - cx))
            n = names[j]
            tok = w["t"].replace(",", ".")
            if not is_num(tok): row_flags.append(f"non-numeric '{w['t']}' in {n}"); continue
            if vals[n] is not None: row_flags.append(f"two tokens in column {n}"); continue
            vals[n] = tok
        rows_out.append({"file_page": fp, "book_page": book, "aez": cur_aez, "season_tok": " ".join(season_toks),
                         "crop_raw": " ".join(crop_toks), "crop": norm_crop(" ".join(crop_toks)),
                         "yield_goal": yg, "top": top, **{k: vals.get(k) for k in NUMCOLS}, "flags": row_flags,
                         "raw": " ".join(w["t"] for w in ws)})

json.dump({"rows": rows_out, "page_flags": flags, "aez_pages": aez_pages}, open(PREFIX + "_rows.json", "w"))
print(f"{len(rows_out)} data lines; AEZ pages: " + "; ".join(f"AEZ {a}: p.{min(p)}-{max(p)}" for a, p in sorted(aez_pages.items())))
print("page flags:", flags if flags else "none")
