"""
build_flows.py
--------------
Step 4 of the pipeline. Builds the per-wave flow table that the workbook uses:
who lost the benefit (RVA), how many got a leefloon or were refused one (POD MI),
and which shares went to work or to a sickness benefit (RVA monitoring).

Inputs (run from the repo root):
  output/rva_tidy_category_2026-09.csv                      from code/parse_rva.py
  sources/Tab 03. LL Cumul_Datum uitsluiting_4.xlsx          POD MI, Jan-Sep 2026, sheet BELGIE
  sources/Tab 04. ... Weigeringen om een leefloon_4.xlsx     POD MI, Jan-Sep 2026, sheet BE NL
  sources/Tab 03. LL CAT Cumul_Datum uitsluiting_5.xlsx      POD MI, same table by household
                                                             category (used for SHARES only)

Output:
  output/flows_2026-09.csv    one row per wave: A, leefloon, refused, shares, months, and four
                              household compositions (s_atrisk, s_leefloon, s_rest, s_exit)

Usage:
  python code/build_flows.py [sources_dir]

The allocation rules are the same as in the September workbook (build_sept_inputs.py, now
archived), so the numbers are identical:
  * Leefloon per wave from Tab 03 WITHOUT the category split. The CAT version counts people
    who changed category more than once (61,374 UI recipients against 59,302 here and in Tab 02).
  * Leefloon grants with an exclusion month outside the four fixed wave dates (Feb, May, Jun,
    Aug, Sep) are allocated to the UI waves pro rata to the RVA counts.
  * Refusals are published nationally only; the UI total is split over the waves pro rata to
    the leefloon grants.

Household composition (section 5, new on 2 December 2026). BE-SILC gives poverty rates for two
kinds of household: NO other earner (RVA: alleenwonenden + gezinshoofden) and another earner
present (RVA: samenwonenden). Each group in the shift-share gets its own mix of the two:
  s_atrisk    the people at risk (lost minus work and sickness): weights the rate WITHOUT reform
  s_leefloon  the leefloon recipients (POD MI by category):        weights the leefloon rate
  s_rest      refused + no identified destination (the residual):  weights r
  s_exit      the exits to work and sickness:                       used by the theta scenarios
Until December the workbook used one s (the residual composition, derived by hand in August) for
everything. That put the leefloon recipients, who are mostly households without another earner,
at the poverty rate of the residual group in the counterfactual, and understated it.
"""
import sys
import pandas as pd
import openpyxl

SRC = (sys.argv[1] if len(sys.argv) > 1 else "sources").rstrip("/") + "/"
UI_WAVES = ["w1", "w2", "w3", "w4", "w5"]

# ---------------------------------------------------------------------------------------------
# 1. RVA: number of people whose entitlement ended, per wave (Belgium, both sexes, 'Totaal' row)
# ---------------------------------------------------------------------------------------------
r = pd.read_csv("output/rva_tidy_category_2026-09.csv")
r = r[(r.sex == "T") & (r.unit == "BE") & (r.breakdown == "Totaal")].set_index("wave").n
lost = {"w1": r["w1_UI"], "w2": r["w2"], "w3": r["w3"], "w4": r["w4"], "w5": r["w5"],
        "IS": r["w1_IS"]}                       # IS = end of the inschakelingsuitkering

# ---------------------------------------------------------------------------------------------
# 2. POD MI Tab 03: leefloon grants by month of exclusion (total incl. people already receiving
#    one, and the 'new' subset), separately for the UI and the inschakeling group
# ---------------------------------------------------------------------------------------------
ws = openpyxl.load_workbook(SRC + "Tab 03. LL Cumul_Datum uitsluiting_4.xlsx",
                            read_only=True, data_only=True)["BELGIE"]
t3 = pd.DataFrame([dict(month=int(x[1]), ui_tot=x[2] or 0, is_tot=x[3] or 0,
                        ui_new=x[5] or 0, is_new=x[6] or 0)
                   for x in ws.iter_rows(min_row=5, values_only=True) if x[1]]).set_index("month")

fixed = {"w1": 202601, "w2": 202603, "w3": 202604, "w4": 202607}   # the four fixed wave dates
ll_tot = {w: float(t3.loc[m, "ui_tot"]) for w, m in fixed.items()}
ll_new = {w: float(t3.loc[m, "ui_new"]) for w, m in fixed.items()}
ll_tot["w5"] = ll_new["w5"] = 0.0

# grants with an exclusion month outside the fixed dates: pro rata to the RVA counts
other = t3.drop(index=list(fixed.values()))
lost_ui = sum(lost[w] for w in UI_WAVES)
for w in UI_WAVES:
    ll_tot[w] += other.ui_tot.sum() * lost[w] / lost_ui
    ll_new[w] += other.ui_new.sum() * lost[w] / lost_ui
ll_tot["IS"], ll_new["IS"] = float(t3.is_tot.sum()), float(t3.is_new.sum())

# ---------------------------------------------------------------------------------------------
# 3. POD MI Tab 04: refusals (national distinct dossier counts), split pro rata to grants
# ---------------------------------------------------------------------------------------------
ws4 = openpyxl.load_workbook(SRC + "Tab 04. Uitgesloten werkloosheids- of inschakelingsuitkeringen "
                             "-Weigeringen om een leefloon_4.xlsx", read_only=True,
                             data_only=True)["BE NL"]
tot = [x for x in ws4.iter_rows(values_only=True) if x[0] in ("Grand Totaal", "Totaal")][0]
ref_ui, ref_is = float(tot[3]), float(tot[4])
ll_ui = sum(ll_tot[w] for w in UI_WAVES)
refused = {w: ref_ui * ll_tot[w] / ll_ui for w in UI_WAVES}
refused["IS"] = ref_is

# checks against the totals the sources publish themselves
assert round(sum(lost.values())) == 137130, "RVA total changed"
assert round(ll_ui) == 59302 and round(sum(ll_new[w] for w in UI_WAVES)) == 54300
assert round(ll_tot["IS"]) == 5314 and round(ll_new["IS"]) == 4789
assert round(ref_ui) == 12153 and round(ref_is) == 1535

# ---------------------------------------------------------------------------------------------
# 4. Values that are not read from a machine-readable source (typed, with their origin)
# ---------------------------------------------------------------------------------------------
# Shares to work (employee + self-employed) and to sickness benefit at the first destination
# after the end of entitlement: RVA 'Monitoring beperking in de tijd van het recht', situation
# 30 June 2026 (sources/monitoringnl202606.pdf). Waves 1-3 observed (Tab 4.2.II-VII); waves 4,
# 5 and IS predicted from the age-specific shares of Tab 4.5.1.V applied to each wave's age mix.
share_work = {"w1": 0.058, "w2": 0.100, "w3": 0.180, "w4": 0.124, "w5": 0.165, "IS": 0.219}
share_sick = {"w1": 0.120, "w2": 0.090, "w3": 0.055, "w4": 0.085, "w5": 0.062, "IS": 0.043}
# Months of 2026 after the legislated end date (for the 2026 income-year effect)
months = {"w1": 12, "w2": 10, "w3": 9, "w4": 6, "w5": 5, "IS": 12}


# ---------------------------------------------------------------------------------------------
# 5. Household composition per wave: NO other earner (alleenwonend + gezinshoofd) vs samenwonend
# ---------------------------------------------------------------------------------------------
NE, OE = ["Alleenwonenden", "Gezinshoofden"], ["Samenwonenden"]
rc = pd.read_csv("output/rva_tidy_category_2026-09.csv")
rc = rc[(rc.sex == "T") & (rc.unit == "BE")].pivot_table(index="wave", columns="breakdown",
                                                          values="n", aggfunc="sum")
RVA_WAVE = {"w1": "w1_UI", "w2": "w2", "w3": "w3", "w4": "w4", "w5": "w5", "IS": "w1_IS"}

# 5a. Exits to work (employee + self-employed) and sickness BY CATEGORY. Typed from the RVA
#     monitoring (situation 30 June 2026), Tab 4.2.II (202601 = wave 1), 4.2.IV (202603 = wave 2)
#     and 4.2.V (202604 = wave 3), rows 'Gezinscategorie'. Columns: (work, sickness, total).
#     'Alleenstaanden' in the monitoring = 'Alleenwonenden' in the RVA files.
EXITS = {
    "w1": {"Gezinshoofden": (169 + 26, 419, 3031), "Alleenwonenden": (175 + 21, 435, 4070),
           "Samenwonenden": (115 + 13, 219, 1809)},
    "w2": {"Gezinshoofden": (1199 + 76, 1392, 13974), "Alleenwonenden": (1063 + 48, 1065, 12719),
           "Samenwonenden": (1169 + 63, 786, 9260)},
    "w3": {"Gezinshoofden": (1652 + 174, 834, 13282), "Alleenwonenden": (2071 + 154, 574, 11947),
           "Samenwonenden": (3017 + 260, 814, 15402)},
}
# exit propensity (work + sickness) per category; waves 4, 5 and IS have no category table yet,
# so they get the propensity pooled over waves 1-3
prop = {w: {c: (a + b) / n for c, (a, b, n) in d.items()} for w, d in EXITS.items()}
pooled = {c: sum(EXITS[w][c][0] + EXITS[w][c][1] for w in EXITS) / sum(EXITS[w][c][2] for w in EXITS)
          for c in NE + OE}
for w in ("w4", "w5", "IS"):
    prop[w] = pooled

# 5b. Leefloon grants by category: POD MI Tab 03 CAT. Used for SHARES only, because the CAT file
#     counts people who changed category more than once. Same allocation as the counts: the
#     fixed wave month at its own share, the other months at their pooled share.
CATMAP = {"1.": "ne", "3.": "ne", "2.": "oe"}   # 1. Alleenstaande, 3. Gezin ten laste, 2. Samenwonende
wc = openpyxl.load_workbook(SRC + "Tab 03. LL CAT Cumul_Datum uitsluiting_5.xlsx",
                            read_only=True, data_only=True)["BELGIE"]
cat = pd.DataFrame([dict(grp=CATMAP[str(x[1])[:2]], month=int(x[2]), ui=x[3] or 0, is_=x[4] or 0)
                    for x in wc.iter_rows(min_row=5, values_only=True) if x[2]])
def ne_share(d, col):
    g = d.groupby("grp")[col].sum()
    return g.get("ne", 0) / g.sum()
sh_month = {m: ne_share(cat[cat.month == m], "ui") for m in fixed.values()}
sh_other = ne_share(cat[~cat.month.isin(fixed.values())], "ui")
sh_is = ne_share(cat, "is_")

comp = {}
for w in UI_WAVES + ["IS"]:
    n = rc.loc[RVA_WAVE[w]]
    A = lost[w]
    K, L = A * share_work[w], A * share_sick[w]          # exits as used in the workbook
    at_risk, F = A - K - L, ll_tot[w]
    # exits spread over the categories by propensity, scaled to the wave's observed exits
    raw = {c: n[c] * prop[w][c] for c in NE + OE}
    ex = {c: (K + L) * raw[c] / sum(raw.values()) for c in NE + OE}
    ar = {c: n[c] - ex[c] for c in NE + OE}
    scale = at_risk / sum(ar.values())                   # absorbs the few 'Niet van toepassing'
    ar_ne = scale * sum(ar[c] for c in NE)
    # leefloon recipients without another earner
    if w == "IS":
        ll_ne = F * sh_is
    else:
        F_fixed = float(t3.loc[fixed[w], "ui_tot"]) if w in fixed else 0.0
        ll_ne = F_fixed * sh_month.get(fixed.get(w), 0) + (F - F_fixed) * sh_other
    rest = at_risk - F                                   # refused + no identified destination
    rest_ne = ar_ne - ll_ne
    # The RVA (population register) and POD MI (social inquiry) classify households differently.
    # Collapsed to 'no other earner' the difference largely cancels; if a residual still turned
    # negative it is set to zero and reported, never silently.
    if rest_ne < 0 or rest_ne > rest:
        print(f"WARNING {w}: residual without other earner = {rest_ne:,.0f} of {rest:,.0f}; clipped")
        rest_ne = min(max(rest_ne, 0), rest)
    comp[w] = dict(s_atrisk=ar_ne / at_risk, s_leefloon=ll_ne / F if F else 0.0,
                   s_rest=rest_ne / rest,
                   s_exit=sum(ex[c] for c in NE) / (K + L))

labels = {
    "w1": ("Wave 1", "Forfait, 20 years or more fully unemployed", "1 Jan 2026"),
    "w2": ("Wave 2", "Forfait, 8 to 20 years unemployed", "1 Mar 2026"),
    "w3": ("Wave 3", "Forfait, under 8 years unemployed", "1 Apr 2026"),
    "w4": ("Wave 4", "Second compensation period", "1 Jul 2026"),
    "w5": ("Wave 5", "First period, under 5 years of work history", "Jul 2026 - Jul 2027, staggered"),
    "IS": ("Inschakeling", "End of the inschakelingsuitkering (one-year limit)", "from 1 Jan 2026"),
}

rows = []
for w in UI_WAVES + ["IS"]:
    name, definition, ends = labels[w]
    rows.append(dict(wave=w, label=name, definition=definition, benefit_ends=ends,
                     lost=int(lost[w]), leefloon=round(ll_tot[w]), leefloon_new=round(ll_new[w]),
                     refused=round(refused[w]), share_work=share_work[w],
                     share_sick=share_sick[w], months_2026=months[w],
                     **{k: round(v, 8) for k, v in comp[w].items()}))   # 8 decimals: rounding to 4 broke the
                     # identity N_A*s_A = N_L*s_L + N_R*s_R by a fraction of a person (review, 3 Dec 2026)
pd.DataFrame(rows).to_csv("output/flows_2026-09.csv", index=False)
print(pd.DataFrame(rows)[["wave", "lost", "leefloon", "refused", "s_atrisk", "s_leefloon", "s_rest",
                         "s_exit"]].to_string(index=False))
print("written output/flows_2026-09.csv")
