"""
parse_rva.py
------------
Turn the RVA "uitreform" workbooks (end of entitlement under the time limit) into tidy
long-format CSV files, one row per (vintage, sex, region/commune, breakdown value, wave).

The three workbooks share one layout:
  * a title block whose line "Uitstroom tot en met <maand> <jaar>" gives the vintage;
  * blocks per sex ("Mannen", "Vrouwen", and a both-sexes block);
  * within each sex block, sub-blocks per region (category and age files) or one long list
    of communes with arrondissement/province subtotals (commune file);
  * a header row starting with '' followed by the wave labels ('Golf 1: ...', ..., 'Totaal');
  * data rows: label in column A, counts in columns B-H.

The commune file suppresses small cells as the string '<10'. We keep those as missing
(NaN) and add a flag column, so nothing is silently set to zero.

Usage:
  python parse_rva.py <workbook.xls> [<workbook.xls> ...] --out <folder>
"""
import argparse, re, sys
from pathlib import Path
import numpy as np
import pandas as pd
import xlrd

# Short wave codes. RVA splits "Golf 1" into two groups: the inschakelingsuitkering (IS)
# group and the forfait group (20+ years unemployed, UI). We keep them apart, because the
# IS group is a different benefit scheme and POD MI reports it separately.
WAVE_CODES = {
    "Golf 1: Inschakelingsuitkeringen": "w1_IS",
    "Golf 1: Forfait, 20 jaar of meer volledig werkloos": "w1_UI",
    "Golf 2: Forfait, tussen 8 en 20 jaar volledig werkloos": "w2",
    "Golf 3: Forfait, minder dan 8 jaar volledig werkloos": "w3",
    "Golf 4: 2de periode": "w4",
    "Golf 5: 1ste periode, minder dan 5 jaar beroepsverleden": "w5",
    "Golf 6": "w6",            # not yet present in the Sept 2026 vintage; kept for later files
    "Totaal": "total",
}
SEX_LABELS = {"Mannen": "M", "Vrouwen": "V", "Mannen en vrouwen": "T", "Totaal": "T"}
REGION_LABELS = {
    "Vlaams Gewest": "VL", "Brussels Hoofdst. Gewest": "BR",
    "Waals Gewest excl. Duitstalige Gemeenschap": "WA", "Duitstalige Gemeenschap": "DG",
    "Land": "BE",
}
MONTHS = {m: i + 1 for i, m in enumerate(
    ["januari", "februari", "maart", "april", "mei", "juni", "juli", "augustus",
     "september", "oktober", "november", "december"])}


def wave_code(label):
    """Map an RVA wave header to a short code; match on the 'Golf n' prefix if the text changes."""
    label = str(label).strip()
    if label in WAVE_CODES:
        return WAVE_CODES[label]
    m = re.match(r"Golf (\d)", label)
    if m:
        return f"w{m.group(1)}_new"   # unknown wave text: keep it, flag it with _new
    raise ValueError(f"Unrecognised wave header: {label!r}")


def to_number(v):
    """RVA cells are floats, '' or the suppression string '<10'."""
    if isinstance(v, (int, float)):
        return float(v), False
    s = str(v).strip()
    if s == "<10":
        return np.nan, True
    if s == "":
        return np.nan, False
    return float(s.replace(".", "").replace(",", ".")), False


def parse_workbook(path):
    book = xlrd.open_workbook(path)
    sh = book.sheet_by_index(0)
    rows = [[sh.cell_value(r, c) for c in range(sh.ncols)] for r in range(sh.nrows)]

    # --- 1. which file is this, and what vintage? -------------------------------------
    title = " ".join(str(r[0]) for r in rows[:10])
    if "gezinscategorie" in title:
        kind = "category"
    elif "leeftijdsklasse" in title:
        kind = "age"
    elif "gemeente" in title:
        kind = "commune"
    else:
        raise ValueError(f"Cannot tell which RVA file {path} is")
    m = re.search(r"tot en met (\w+) (\d{4})", title)
    vintage = f"{m.group(2)}-{MONTHS[m.group(1).lower()]:02d}"

    # --- 2. walk the rows, keeping track of the current sex and region ------------------
    out, sex, region, waves = [], None, None, None
    for r in rows[8:]:
        a = str(r[0]).strip()
        rest = r[1:]
        rest_empty = all(str(x).strip() == "" for x in rest)

        if a in SEX_LABELS and rest_empty:          # start of a sex block
            sex, region, waves = SEX_LABELS[a], None, None
            continue
        if a in REGION_LABELS and rest_empty:       # start of a region sub-block
            region = REGION_LABELS[a]
            continue
        if a == "" and str(r[1]).startswith("Golf"):  # header row with the wave labels
            waves = [wave_code(x) for x in rest]
            continue
        if a == "" or rest_empty or waves is None:  # blank separator rows
            continue

        # data row
        if kind == "commune":
            # communes, then "arr.X" and "prov.X" subtotals; a final national row may exist
            level = ("arrondissement" if a.startswith("arr.") else
                     "province" if a.startswith("prov.") else
                     "region" if a in REGION_LABELS or a.startswith("Gewest") else
                     "country" if a in ("Land", "Totaal", "België") else "commune")
            unit, label = a, None
        else:
            level, unit, label = "region", region, a

        for w, v in zip(waves, rest):
            val, suppressed = to_number(v)
            out.append(dict(vintage=vintage, file=kind, sex=sex, level=level, unit=unit,
                            breakdown=label, wave=w, n=val, suppressed=suppressed))

    df = pd.DataFrame(out)
    if sex is None or df.empty:
        raise ValueError(f"No data parsed from {path}")
    return kind, vintage, df


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("files", nargs="+")
    ap.add_argument("--out", required=True)
    args = ap.parse_args()
    outdir = Path(args.out); outdir.mkdir(parents=True, exist_ok=True)
    for f in args.files:
        kind, vintage, df = parse_workbook(f)
        target = outdir / f"rva_tidy_{kind}_{vintage}.csv"
        df.to_csv(target, index=False)
        print(f"{Path(f).name}: {kind}, vintage {vintage}, {len(df)} rows "
              f"(sexes {sorted(df.sex.unique())}) -> {target.name}")


if __name__ == "__main__":
    main()
