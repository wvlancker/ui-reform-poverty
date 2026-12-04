"""
check_and_compare_rva.py
------------------------
1. Internal consistency checks on each tidy RVA file (so we know the parser read every block).
2. Compare two vintages (August vs September 2026): totals by wave, by gezinscategorie,
   and the monthly increment per wave (maturation of waves 4 and 5).
"""
import pandas as pd, numpy as np
O = "output/"
res = []

for vint in ["2026-08", "2026-09"]:
    for kind in ["category", "age"]:
        d = pd.read_csv(f"{O}rva_tidy_{kind}_{vint}.csv")
        # (a) men + women = total block, per cell
        p = d.pivot_table(index=["unit", "breakdown", "wave"], columns="sex", values="n", aggfunc="sum")
        a = (p["M"] + p["V"] - p["T"]).abs().max()
        # (b) four regions = Land
        r = d[d.unit != "BE"].groupby(["sex", "breakdown", "wave"]).n.sum()
        b = (r - d[d.unit == "BE"].set_index(["sex", "breakdown", "wave"]).n).abs().max()
        # (c) breakdown rows = 'Totaal' row
        q = d[d.breakdown != "Totaal"].groupby(["sex", "unit", "wave"]).n.sum()
        c = (q - d[d.breakdown == "Totaal"].set_index(["sex", "unit", "wave"]).n).abs().max()
        # (d) waves = 'total' column
        w = d[d.wave != "total"].groupby(["sex", "unit", "breakdown"]).n.sum()
        e = (w - d[d.wave == "total"].set_index(["sex", "unit", "breakdown"]).n).abs().max()
        print(f"{vint} {kind:8s} max abs diff: M+V-T={a:.0f}  regions-BE={b:.0f}  rows-Totaal={c:.0f}  waves-total={e:.0f}")
    # commune file: national total should match category file (where a country row exists)
    cm = pd.read_csv(f"{O}rva_tidy_commune_{vint}.csv")
    print(f"{vint} commune levels: {cm.level.value_counts().to_dict()}")

# ---------- comparison of vintages, both sexes, Belgium -------------------------------
def nat(vint, kind):
    d = pd.read_csv(f"{O}rva_tidy_{kind}_{vint}.csv")
    return d[(d.sex == "T") & (d.unit == "BE")]

order = ["w1_IS", "w1_UI", "w2", "w3", "w4", "w5", "total"]
aug, sep = nat("2026-08", "category"), nat("2026-09", "category")
t = pd.DataFrame({
    "aug": aug[aug.breakdown == "Totaal"].set_index("wave").n,
    "sep": sep[sep.breakdown == "Totaal"].set_index("wave").n}).loc[order]
t["diff"] = t.sep - t.aug
t["pct"] = (t["diff"] / t.aug * 100).round(1)
print("\nBelgium, both sexes, by wave\n", t.astype({"aug": int, "sep": int, "diff": int}))
ui_aug = t.loc["total", "aug"] - t.loc["w1_IS", "aug"]
ui_sep = t.loc["total", "sep"] - t.loc["w1_IS", "sep"]
print(f"UI only (excl. IS): aug {ui_aug:.0f}  sep {ui_sep:.0f}  diff {ui_sep-ui_aug:.0f}")

# by gezinscategorie x wave
for lab, d in [("aug", aug), ("sep", sep)]:
    pv = d[d.breakdown != "Totaal"].pivot(index="breakdown", columns="wave", values="n")[order]
    if lab == "aug": pa = pv
    else: ps = pv
print("\nIncrement Aug->Sep by gezinscategorie x wave\n", (ps - pa).astype(int))
sh = ps.div(ps.loc[["Samenwonenden", "Gezinshoofden", "Alleenwonenden"]].sum()) * 100
print("\nSept composition (% of wave, excl. 'niet van toepassing')\n",
      sh.loc[["Samenwonenden", "Gezinshoofden", "Alleenwonenden"]].round(1))
sha = pa.div(pa.loc[["Samenwonenden", "Gezinshoofden", "Alleenwonenden"]].sum()) * 100
print("\nChange in composition, pp (Sep - Aug)\n",
      (sh - sha).loc[["Samenwonenden", "Gezinshoofden", "Alleenwonenden"]].round(2))

# regions
for vint in ["2026-08", "2026-09"]:
    d = pd.read_csv(f"{O}rva_tidy_category_{vint}.csv")
    print(vint, d[(d.sex == "T") & (d.breakdown == "Totaal") & (d.wave == "total")]
          .set_index("unit").n.astype(int).to_dict())
