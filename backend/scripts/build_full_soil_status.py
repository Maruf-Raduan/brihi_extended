"""Build a complete AEZ x land-type nutrient status table from the BARC FRG-2024 extracts.

Guide rows are kept as-is (status_source='guide'). Rice land types that the guide lists in
Table 3 (extent) but gives no status row for are filled from the nearest land type in the
same AEZ along the flood-depth order HL < MHL < MLL < LL < VLL (status_source='inferred').
Ties go to the neighbour with the larger extent_pct.

Usage: python -I build_full_soil_status.py <frag_dataset_dir> <output_csv>
"""
import sys
import pandas as pd

ORDER = ["HL", "MHL", "MLL", "LL", "VLL"]
NUTRIENTS = ["OM", "N", "P", "K", "S", "Ca", "Mg", "Zn", "B"]


def main(src: str, out: str) -> None:
    status = pd.read_csv(f"{src}/frg2024_aez_soil_status.csv")
    ltypes = pd.read_csv(f"{src}/frg2024_aez_land_types.csv")
    ltypes = ltypes[ltypes.land_type.isin(ORDER)]

    rows = []
    for aez, g in status.groupby("aez_no"):
        for _, r in g.iterrows():
            rows.append({**r.to_dict(), "status_source": "guide", "inferred_from": "", "caveat": r.get("note", "")})

    have = {(r["aez_no"], r["land_type"]) for r in rows}
    for _, lt in ltypes.iterrows():
        key = (lt.aez_no, lt.land_type)
        if key in have:
            continue
        donors = status[status.aez_no == lt.aez_no].copy()
        if donors.empty:
            continue  # no status anywhere in this AEZ; nothing to infer from
        pos = ORDER.index(lt.land_type)
        donors["dist"] = donors.land_type.map(lambda x: abs(ORDER.index(x) - pos))
        donors = donors.sort_values(["dist", "extent_pct"], ascending=[True, False])
        d = donors.iloc[0]
        row = {c: d[c] for c in status.columns}
        row.update(
            land_type=lt.land_type,
            extent_pct=lt.extent_pct,
            source_book_page=d.source_book_page,
            status_source="inferred",
            inferred_from=d.land_type,
            caveat=f"No guide row for {lt.land_type}; copied from {d.land_type} (distance {int(d.dist)} step(s))",
        )
        rows.append(row)

    df = pd.DataFrame(rows)
    # AEZ 15: the guide labels its 13% row MHL but Table 3 lists MLL 13% - flag, don't silently fix.
    m = (df.aez_no == 15) & (df.land_type == "MLL") & (df.status_source == "inferred")
    df.loc[m, "caveat"] += "; guide labels the 13% row MHL but Table 3 says MLL - likely the same land type"

    df["land_type"] = pd.Categorical(df.land_type, ORDER, ordered=True)
    df = df.sort_values(["aez_no", "land_type"]).reset_index(drop=True)
    df["land_type"] = df.land_type.astype(str)
    keep = ["aez_no", "aez_name", "land_type", "extent_pct", "status_source", "inferred_from",
            "soil_ph_range"] + NUTRIENTS + ["source_book_page", "caveat"]
    df[keep].to_csv(out, index=False)

    n_guide = (df.status_source == "guide").sum()
    n_inf = (df.status_source == "inferred").sum()
    area_inf = df.loc[df.status_source == "inferred", "extent_pct"].sum()
    area_all = df.extent_pct.sum()
    print(f"guide rows: {n_guide}, inferred rows: {n_inf}")
    print(f"inferred share of listed rice land (sum of extent_pct): {area_inf / area_all:.1%}")
    print(f"AEZs: {df.aez_no.nunique()}")


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
