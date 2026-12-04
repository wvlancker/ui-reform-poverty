"""
build_workbook.py
-----------------
Step 6 of the pipeline. Builds the calculation workbook from the CSV files, with live formulas.
Checked on 3 December by Wim Van Lancker

Run from the repo root:
    python code/build_workbook.py [out.xlsx]
Default output: docs/poverty_impact_UI_time_limit.xlsx

Reads:
    output/flows_2026-09.csv            code/build_flows.py      (RVA + POD MI, Jan-Sep 2026)
    output/silc_cells.csv               code/silc_aggregates.do  (BE-SILC aggregates; no microdata)
    output/silc_waves.csv               code/silc_aggregates.do  (poverty threshold per SILC year)
    output/theta_excess.csv             code/theta_excess.py     (RVA Tab 4.1.I)
    output/bootstrap_base_persons_laplace.csv   code/bootstrap_cells.do

Five sheets: Introduction, Inputs, ShiftShare, Scenarios, Sources.
Every number on ShiftShare and Scenarios is a formula on Inputs, so the workbook recalculates
when an input changes. Formulas carry no cached values until the file is opened in Excel or
recalculated (e.g. LibreOffice headless); see the README.

Colour code (also explained on the Introduction sheet):
    blue text          a number taken from a source (Inputs) or from a published study (Scenarios)
    yellow fill        an assumption that can be changed
    black text         a formula on the same sheet
    green text         a formula that links to another sheet
"""
import sys
import pandas as pd
import openpyxl
from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
from openpyxl.utils import get_column_letter

OUT = sys.argv[1] if len(sys.argv) > 1 else "docs/poverty_impact_UI_time_limit.xlsx"
VERSION = "3 December 2026"

# ============================================================================================
# 0. Data
# ============================================================================================
flows = pd.read_csv("output/flows_2026-09.csv")
cells = pd.read_csv("output/silc_cells.csv").set_index(["spec", "cell"])
waves_silc = pd.read_csv("output/silc_waves.csv").set_index("year")
theta = pd.read_csv("output/theta_excess.csv")
boot = pd.read_csv("output/bootstrap_base_persons_laplace.csv").set_index("stat")
# bootstrap_cells.do v2.3 writes a version column; earlier runs predate the split leefloon cell
BOOT_VERSION = str(boot["version"].iloc[0]) if "version" in boot.columns else "v2.2"
BOOT_CURRENT = BOOT_VERSION >= "v2.3"

def cell(spec, name, col):
    """A SILC cell value, rounded to 4 decimals as in all earlier versions of the workbook."""
    v = cells.loc[(spec, name), col]
    return round(float(v), 4) if col not in ("npers", "nrows") else int(v)

def interval(spec, name):
    """95% interval for the poverty risk of a SILC cell, on the SAME (weighted) basis as the
    point estimate. Since 4 Dec 2026: weighted estimate +/- 1.96 x its standard error, which
    silc_aggregates.do computes with the survey weights and clustered on the person.
    Before, the workbook showed the Laplace interval on UNWEIGHTED person counts; where the
    weights move the estimate (leefloon with another earner: 40.0% weighted, 48.8% unweighted)
    the point estimate then fell outside its own interval (reviewer, 4 Dec 2026).
    Exception: a cell where everyone is poor (or no one) has standard error 0, and the
    +/- formula would give an interval of zero width. There we keep the Laplace interval
    (uniform prior, Beta(k+1, n-k+1)), as in the note and in bootstrap_cells.do."""
    p = float(cells.loc[(spec, name), "arop"])
    se = float(cells.loc[(spec, name), "arop_se"])
    if se > 0:
        lo, hi = max(0.0, p - 1.96 * se), min(1.0, p + 1.96 * se)   # clipped to [0, 1]
    else:
        lo, hi = float(cells.loc[(spec, name), "la_l_pers"]), float(cells.loc[(spec, name), "la_u_pers"])
        # At the boundary the Laplace interval never reaches the observed 100% (or 0%): its upper
        # bound for 14 poor out of 14 is 99.8%. Close it at the boundary, as Jeffreys and
        # Clopper-Pearson do, so the point estimate lies inside its interval.
        if p == 1.0:
            hi = 1.0
        if p == 0.0:
            lo = 0.0
    return round(lo, 4), round(hi, 4)

# RVA Tab 4.1.I theta (theta_excess.py): waves 1-3 observed; waves 4, 5 and the inschakeling
# group get the value pooled over waves 1-3 (sum of excess / sum of observed transitions).
th = {(r.wave, r.dest): r.theta for r in theta.itertuples()}
for dest in ("work", "sickness"):
    t = theta[theta.dest == dest]
    th[("pooled", dest)] = round(t.excess_pos.sum() / t.observed.sum(), 3)

# ============================================================================================
# 1. Styles
# ============================================================================================
F_BASE = "Arial"
def font(**kw):
    return Font(name=F_BASE, size=kw.pop("size", 10), **kw)
BLUE, BLACK, GREEN = "FF0000FF", "FF000000", "FF008000"
NAVY = PatternFill("solid", fgColor="FF1F3864")
YELLOW = PatternFill("solid", fgColor="FFFFFF00")
GREY = PatternFill("solid", fgColor="FFF2F2F2")
THIN = Side(style="thin", color="FFBFBFBF")
BOX = Border(top=THIN, bottom=THIN, left=THIN, right=THIN)
TOPLINE = Border(top=Side(style="thin", color="FF000000"))
WRAP = Alignment(wrap_text=True, vertical="top")
CENTER = Alignment(wrap_text=True, horizontal="center", vertical="center")

N0, N1, P1, P2, DEC2 = "#,##0", "#,##0.0", "0.0%", "0.00%", "0.00"

def put(ws, ref, value, kind="formula", fmt=None, bold=False, fill=None):
    """Write a value or formula with the colour of its kind: input/study (blue),
    formula (black), link (green), text (black)."""
    c = ws[ref]
    c.value = value
    color = {"input": BLUE, "formula": BLACK, "link": GREEN, "text": BLACK}[kind]
    c.font = font(color=color, bold=bold)
    if fmt:
        c.number_format = fmt
    if fill is not None:
        c.fill = fill
    return c

def header(ws, row, col0, labels, height=42):
    for j, lab in enumerate(labels):
        c = ws.cell(row, col0 + j, lab)
        c.font = font(bold=True, color="FFFFFFFF")
        c.fill = NAVY
        c.alignment = CENTER
        c.border = BOX
    ws.row_dimensions[row].height = height

def title(ws, text, sub=None):
    ws["B1"] = text
    ws["B1"].font = font(size=14, bold=True)
    if sub:
        ws["B2"] = sub
        ws["B2"].font = font(italic=True, color="FF595959")

def section(ws, row, text):
    c = ws.cell(row, 2, text)
    c.font = font(size=11, bold=True, color="FF1F3864")

def para(ws, row, text, last_col=12, chars_per_line=135, bold=False, italic=False):
    """A wrapped paragraph merged over columns B..last_col, with an estimated row height."""
    if last_col > 2:
        ws.merge_cells(start_row=row, start_column=2, end_row=row, end_column=last_col)
    c = ws.cell(row, 2, text)
    c.font = font(bold=bold, italic=italic)
    c.alignment = WRAP
    lines = sum(max(1, -(-len(part) // chars_per_line)) for part in text.split("\n"))
    ws.row_dimensions[row].height = 13.5 * lines + 3

def widths(ws, spec):
    for col, w in spec.items():
        ws.column_dimensions[col].width = w

wb = openpyxl.Workbook()
wb.remove(wb.active)
INTRO = wb.create_sheet("Introduction")
INP = wb.create_sheet("Inputs")
SS = wb.create_sheet("ShiftShare")
SC = wb.create_sheet("Scenarios")
SRC = wb.create_sheet("Sources")
for ws in wb.worksheets:
    ws.sheet_view.showGridLines = False
    ws.column_dimensions["A"].width = 2

NW = len(flows)                     # 6 rows: waves 1-5 and the inschakeling group

# ============================================================================================
# 2. Inputs
# ============================================================================================
title(INP, "Inputs",
      "Every number the calculation uses. Blue = taken from a source (the Sources sheet gives the "
      "file, the table and the script). Change them here only; all other sheets follow.")
widths(INP, {"B": 64, "C": 40, "D": 28, "E": 13, "F": 15, "G": 13, "H": 13, "I": 13, "J": 13,
             "K": 12, "L": 13, "M": 13, "N": 13, "O": 13})

# --- A. Flows per wave ----------------------------------------------------------------------
section(INP, 4, "A. Who lost the benefit and where they went (counts of people, January-September 2026)")
header(INP, 5, 2, ["Wave", "Definition (RVA)", "Benefit ends", "Lost entitlement (RVA)",
                   "Leefloon granted, incl. already receiving (POD MI)", "of which new (memo)",
                   "Leefloon refused (POD MI)", "Share to work", "Share to sickness benefit",
                   "Months of 2026 without benefit",
                   "s at risk: no other earner, people at risk",
                   "s leefloon: no other earner, leefloon recipients",
                   "s rest: no other earner, refused + no destination (derived: residual of s at risk and s leefloon)",
                   "s exit: no other earner, exits to work and sickness"], height=86)
A0 = 6                                                    # first wave row on Inputs
for i, r in enumerate(flows.itertuples()):
    row = A0 + i
    put(INP, f"B{row}", r.label, "text", bold=True)
    put(INP, f"C{row}", r.definition, "text")
    put(INP, f"D{row}", r.benefit_ends, "text")
    put(INP, f"E{row}", int(r.lost), "input", N0)
    put(INP, f"F{row}", int(r.leefloon), "input", N0)
    put(INP, f"G{row}", int(r.leefloon_new), "input", N0)
    put(INP, f"H{row}", int(r.refused), "input", N0)
    put(INP, f"I{row}", float(r.share_work), "input", P1)
    put(INP, f"J{row}", float(r.share_sick), "input", P1)
    put(INP, f"K{row}", int(r.months_2026), "input", "0")
    put(INP, f"L{row}", float(r.s_atrisk), "input", P1)
    put(INP, f"M{row}", float(r.s_leefloon), "input", P1)
    # s rest is derived, not typed: the residual of s at risk and s leefloon, so that
    # N_A*s_A = N_L*s_L + N_R*s_R holds exactly in the workbook (review, 3 Dec 2026)
    put(INP, f"N{row}", f"=($E{row}*(1-$I{row}-$J{row})*$L{row}-$F{row}*$M{row})"
                        f"/($E{row}*(1-$I{row}-$J{row})-$F{row})", "formula", P1)
    put(INP, f"O{row}", float(r.s_exit), "input", P1)
AT = A0 + NW                                              # total row
put(INP, f"B{AT}", "Total", "text", bold=True)
for col in "EFGH":
    put(INP, f"{col}{AT}", f"=SUM({col}{A0}:{col}{AT-1})", "formula", N0, bold=True)
    INP[f"{col}{AT}"].border = TOPLINE

# control totals as published by the sources themselves
section(INP, AT + 2, "Control totals published by the sources")
header(INP, AT + 3, 2, ["Published figure", "Source", "", "Published", "Workbook", "Check"], height=20)
ctrl = [
    ("People whose entitlement ended (UI and inschakeling)", "RVA, Jan-Sep 2026", 137130, f"=E{AT}"),
    ("Leefloon, UI group, incl. already receiving", "POD MI Tab 02/03", 59302, f"=SUM(F{A0}:F{AT-2})"),
    ("Leefloon, inschakeling group", "POD MI Tab 02/03", 5314, f"=F{AT-1}"),
    ("Refusals, UI group (national distinct dossiers)", "POD MI Tab 04", 12153, f"=SUM(H{A0}:H{AT-2})"),
    ("Refusals, inschakeling group", "POD MI Tab 04", 1535, f"=H{AT-1}"),
]
for k, (lab, src, pub, f) in enumerate(ctrl):
    row = AT + 4 + k
    put(INP, f"B{row}", lab, "text")
    put(INP, f"C{row}", src, "text")
    put(INP, f"E{row}", pub, "input", N0)
    put(INP, f"F{row}", f, "formula", N0)
    put(INP, f"G{row}", f'=IF(ABS(F{row}-E{row})<=1,"ok","differs")', "formula")
row = AT + 4 + len(ctrl)
para(INP, row, "Refusals are published nationally only; the UI total is split over the waves pro rata "
     "to leefloon grants. Leefloon grants with an exclusion month outside the fixed wave dates are "
     "allocated to the UI waves pro rata to the RVA counts. Shares to work and sickness are the first "
     "destination after the end of entitlement (RVA monitoring, situation 30 June 2026): observed for "
     "waves 1-3, predicted from age-specific shares for waves 4, 5 and the inschakeling group.\n"
     "The four s columns give the share of people WITHOUT another earner in the household (RVA: "
     "alleenwonenden + gezinshoofden; samenwonenden have another earner) in each group, because "
     "the poverty rates in section B differ sharply between the two. s at risk: RVA category counts "
     "minus the exits to work and sickness, spread over the categories with the category-specific "
     "exit rates of RVA monitoring Tab 4.2.II, IV and V. s leefloon: POD MI Tab 03 by category "
     "(shares only). s rest: what remains of the people at risk without another earner after the "
     "leefloon recipients are taken out. s exit: the exits themselves. All four are computed by "
     "code/build_flows.py.", last_col=15)

# --- B. Poverty rates from BE-SILC ------------------------------------------------------------
B0 = row + 3
section(INP, B0, "B. Poverty rates from BE-SILC (pooled waves 2023, 2024, 2025; income years 2022-2024)")
header(INP, B0 + 1, 2, ["Group", "Used for", "SILC variables (created)", "Poverty risk (AROP)",
                        "Poverty gap (FGT1)", "Persons", "Observations",
                        "95% interval, lower", "95% interval, upper"], height=42)
silc_rows = [
    ("Long-term unemployed, still on benefit, NO other earner", "Without the reform", "ltu_ub_ne"),
    ("Long-term unemployed, still on benefit, other earner present", "Without the reform", "ltu_ub_oe"),
    ("Long-term unemployed, no benefit at all, NO other earner", "'Nothing' group and refused", "strict_ne"),
    ("Long-term unemployed, no benefit at all, other earner present", "'Nothing' group and refused", "strict_oe"),
    ("Leefloon (social assistance in the household), NO other earner", "Leefloon destination", "socass_ne"),
    ("Leefloon (social assistance in the household), other earner present", "Leefloon destination", "socass_oe"),
    ("Leefloon, one rate for all households (used until Dec 2026)", "Scenarios only", "socass"),
    ("Leefloon AND self unemployed 6+ months, NO other earner", "Scenarios only", "socass_u_ne"),
    ("Leefloon AND self unemployed 6+ months, other earner present", "Scenarios only", "socass_u_oe"),
    ("Moved from unemployment to work during the year, NO other earner", "Scenarios only", "trans_work_ne"),
    ("Moved from unemployment to work during the year, other earner present", "Scenarios only", "trans_work_oe"),
    ("Sickness or disability benefit (all recipients)", "Scenarios only (old assumption)", "sickdisab"),
]
R = {}                                                      # SILC cell -> row on Inputs
for k, (lab, use, name) in enumerate(silc_rows):
    row = B0 + 2 + k
    R[name] = row
    put(INP, f"B{row}", lab, "text")
    put(INP, f"C{row}", use, "text")
    put(INP, f"D{row}", name, "text")
    put(INP, f"E{row}", cell("base", name, "arop"), "input", P1)
    put(INP, f"F{row}", cell("base", name, "gap"), "input", P1)
    put(INP, f"G{row}", cell("base", name, "npers"), "input", N0)
    put(INP, f"H{row}", cell("base", name, "nrows"), "input", N0)
    lo, hi = interval("base", name)                         # weighted, see interval()
    put(INP, f"I{row}", lo, "input", P1)
    put(INP, f"J{row}", hi, "input", P1)
row = B0 + 2 + len(silc_rows)
para(INP, row, "Poverty line: 60% of the median equivalised disposable income, set per SILC year; "
     "negative incomes set to zero. Persons and observations are unweighted (one person can appear in "
     "up to four SILC years). Intervals: weighted estimate plus or minus 1.96 standard errors "
     "(survey weights, clustered on the person); for the cell where all 14 persons are poor the "
     "standard error is zero, so there the Laplace lower bound (uniform prior) on persons is shown, with 100% as upper bound. The "
     "cell 'no benefit, NO other earner' has 14 persons, below Eurostat's publication threshold of 20; "
     "in the 2019-2025 pool it has 38 persons, 98% poor (section C). Leefloon: anyone in a household "
     "that received social assistance at some point in the income year, so part-year recipients with "
     "other income are included; for a full year on a leefloon the rates are probably higher.",
     last_col=12)

# reference rates, not used in the calculation (Table A2 of the note)
REF0 = row + 2
section(INP, REF0, "Reference rates from the same pool (not used in the calculation)")
header(INP, REF0 + 1, 2, ["Group", "", "SILC cell", "Poverty risk (AROP)", "Poverty gap (FGT1)",
                          "Persons", "Observations"], height=30)
for k, (lab, name) in enumerate([("Whole population", "all"), ("In work", "employed"),
                                 ("Unemployed (self-defined)", "unemployed"),
                                 ("Long-term unemployed, on benefit (both cells)", "ltu_ub"),
                                 ("Long-term unemployed, almost never worked", "ltu_never")]):
    row = REF0 + 2 + k
    put(INP, f"B{row}", lab, "text")
    put(INP, f"D{row}", name, "text")
    put(INP, f"E{row}", cell("base", name, "arop"), "input", P1)
    put(INP, f"F{row}", cell("base", name, "gap"), "input", P1)
    put(INP, f"G{row}", cell("base", name, "npers"), "input", N0)
    put(INP, f"H{row}", cell("base", name, "nrows"), "input", N0)

# --- C. Alternative SILC pools ----------------------------------------------------------------
C0 = REF0 + 2 + 5 + 2
section(INP, C0, "C. Alternative SILC pools (used only in Scenarios, section 4)")
header(INP, C0 + 1, 2, ["Group", "", "SILC cell", "2023-2025 risk", "2023-2025 gap",
                        "2019-2025 without 2021-22: risk", "without 2021-22: gap",
                        "2019-2025: risk", "2019-2025: gap"], height=42)
POOL = {}                                                   # SILC cell -> row in section C
POOLCELLS = ["ltu_ub_ne", "ltu_ub_oe", "strict_ne", "strict_oe", "socass_ne", "socass_oe"]
for k, name in enumerate(POOLCELLS):
    row = C0 + 2 + k
    POOL[name] = row
    put(INP, f"B{row}", INP[f"B{R[name]}"].value, "text")
    put(INP, f"D{row}", name, "text")
    put(INP, f"E{row}", f"=E{R[name]}", "formula", P1)      # base = section B
    put(INP, f"F{row}", f"=F{R[name]}", "formula", P1)
    put(INP, f"G{row}", cell("nocovid", name, "arop"), "input", P1)
    put(INP, f"H{row}", cell("nocovid", name, "gap"), "input", P1)
    put(INP, f"I{row}", cell("all", name, "arop"), "input", P1)
    put(INP, f"J{row}", cell("all", name, "gap"), "input", P1)
row = C0 + 2 + len(POOLCELLS)
POOL["persons"] = row
put(INP, f"B{row}", "Persons in the cell 'no benefit, NO other earner'", "text")
put(INP, f"E{row}", f"=G{R['strict_ne']}", "formula", N0)
put(INP, f"G{row}", cell("nocovid", "strict_ne", "npers"), "input", N0)
put(INP, f"I{row}", cell("all", "strict_ne", "npers"), "input", N0)
# note added by Wim Van Lancker in Excel, 2 December 2026 (kept verbatim)
para(INP, row + 1, "Note: Alternative pools means that more years are pooled to increase the sample size, at "
     "the expense of being farther away from the actual situation. \nIncluded are 'SILC years 2019-2025 "
     "and 'SILC years 2019-2025 without Covid-years 2021-2022'. The latter to avoid the estimates being "
     "distorted by the specific pandemic period (with more unemployment and lower poverty risks for the "
     "unemployed). ", last_col=4, chars_per_line=90, italic=True)

# --- D. National context ----------------------------------------------------------------------
D0 = row + 3
section(INP, D0, "D. National context")
header(INP, D0 + 1, 2, ["Item", "Source", "", "Value"], height=20)
thr = float(waves_silc.loc[2025, "threshold"])
nat = [("Belgian population (rounded)", "Statbel, population on 1 January, rounded", 11800000, N0),
       ("Belgian at-risk-of-poverty rate", "EU-SILC 2025 (income 2024), FOD Sociale Zekerheid", 0.109, P1),
       ("Poverty line, single person, EUR per year", "BE-SILC 2025, 60% of median (silc_waves.csv)",
        round(thr), N0)]
NAT = {}
for k, (lab, src, val, fmt) in enumerate(nat):
    row = D0 + 2 + k
    NAT[k] = row
    put(INP, f"B{row}", lab, "text")
    put(INP, f"C{row}", src, "text")
    put(INP, f"E{row}", val, "input", fmt)

# --- E. Bootstrap ------------------------------------------------------------------------------
E0 = D0 + 2 + len(nat) + 2
section(INP, E0, "E. Uncertainty from sampling in BE-SILC (bootstrap of the whole estimate)")
header(INP, E0 + 1, 2, ["Statistic", "Source", "", "Median", "2.5%", "97.5%"], height=20)
BOOT = {}
for k, (lab, key, fmt) in enumerate([("Extra people in poverty", "extra_poor", N0),
                                     ("Extra poverty gap, person-equivalents", "extra_gap", N0),
                                     ("Extra poverty gap, EUR m per year", "extra_eur_m", N1)]):
    row = E0 + 2 + k
    BOOT[key] = row
    put(INP, f"B{row}", lab, "text")
    put(INP, f"C{row}", f"bootstrap_cells.do {BOOT_VERSION}, 2,000 replicates"
        + ("" if BOOT_CURRENT else ": OUTDATED, run before the split leefloon cell; rerun v2.3"), "text")
    if not BOOT_CURRENT:
        INP[f"C{row}"].font = font(color="FFC00000", bold=True)
    put(INP, f"E{row}", round(float(boot.loc[key, "median"]), 1), "input", fmt)
    put(INP, f"F{row}", round(float(boot.loc[key, "p2_5"]), 1), "input", fmt)
    put(INP, f"G{row}", round(float(boot.loc[key, "p97_5"]), 1), "input", fmt)
para(INP, E0 + 5, "Clustered on the person (the SILC panel follows people for up to four years). The "
     "cell 'no benefit, NO other earner' is drawn from Beta(k+1, n-k+1) in each replicate, because a "
     "resample of 14 out of 14 poor would show no uncertainty at all. The administrative counts carry "
     "no sampling error. The bootstrap is run on the main estimate (theta = 0).", last_col=12)

def I(col, name):
    """Absolute reference to a SILC value on Inputs, e.g. I('E', 'ltu_ub_ne')."""
    return f"Inputs!${col}${R[name]}"

# ============================================================================================
# 3. ShiftShare
# ============================================================================================
title(SS, "ShiftShare: the main estimate",
      "Per wave: who went where (table 1), how many are poor with and without the reform (table 2), "
      "how deep that poverty is (table 3). Table 4 feeds the theta scenarios.")
widths(SS, {"B": 66, "C": 15, "D": 15, "E": 15, "F": 15, "G": 15, "H": 15, "I": 15, "J": 15,
            "K": 15, "L": 15, "M": 12, "N": 15})
para(SS, 3, "Extra people in poverty  =  sum over destinations of (people in that destination x its "
     "poverty rate)  minus  (people at risk x the poverty rate they would have had if they had kept "
     "their benefit). Main estimate: exits to work and to a sickness benefit are treated as exits that "
     "would have happened anyway, and are left out of both sides (theta = 0).", last_col=14, italic=True)

T1, T2, T3, T4 = 21, 32, 43, 54                              # first data row of each table
def t(table0, i):
    return table0 + i

# --- key results box (filled after the tables are defined) -----------------------------------
section(SS, 5, "Key results")
# --- table 1 ----------------------------------------------------------------------------------
section(SS, T1 - 2, "1. Where people went (counts)")
header(SS, T1 - 1, 2, ["Wave", "Lost entitlement", "To work", "To sickness benefit", "Leefloon",
                       "Leefloon refused", "No identified destination", "Check",
                       "At risk (lost minus work and sickness)",
                       "s at risk", "s leefloon", "s rest", "s exit"], height=44)
for i in range(NW):
    r, a = t(T1, i), A0 + i
    put(SS, f"B{r}", f"=Inputs!$B{a}", "link", bold=True)
    put(SS, f"C{r}", f"=Inputs!$E{a}", "link", N0)
    put(SS, f"D{r}", f"=$C{r}*Inputs!$I{a}", "link", N0)
    put(SS, f"E{r}", f"=$C{r}*Inputs!$J{a}", "link", N0)
    put(SS, f"F{r}", f"=Inputs!$F{a}", "link", N0)
    put(SS, f"G{r}", f"=Inputs!$H{a}", "link", N0)
    put(SS, f"H{r}", f"=$C{r}-$D{r}-$E{r}-$F{r}-$G{r}", "formula", N0)
    put(SS, f"I{r}", f'=IF($H{r}>=0,"ok","negative")', "formula")
    put(SS, f"J{r}", f"=$C{r}-$D{r}-$E{r}", "formula", N0)
    for col, src in zip("KLMN", "LMNO"):                    # the four compositions
        put(SS, f"{col}{r}", f"=Inputs!${src}{a}", "link", P1)
T1T = T1 + NW
put(SS, f"B{T1T}", "Total", "text", bold=True)
for col in "CDEFGHJ":
    put(SS, f"{col}{T1T}", f"=SUM({col}{T1}:{col}{T1T-1})", "formula", N0, bold=True)
    SS[f"{col}{T1T}"].border = TOPLINE

# --- table 2 ----------------------------------------------------------------------------------
section(SS, T2 - 2, "2. Headcount: people below the poverty line")
header(SS, T2 - 1, 2, ["Wave", "Poverty rate on a leefloon", "Poverty rate without the reform",
                       "Poverty rate with no benefit (r)", "Poor without the reform",
                       "Poor on leefloon", "Poor after refusal", "Poor with no destination",
                       "Poor with the reform", "EXTRA PEOPLE IN POVERTY",
                       "Poverty rate with the reform", "Months of 2026",
                       "Extra in poverty, 2026 income year"], height=58)
for i in range(NW):
    r, a, r1 = t(T2, i), A0 + i, t(T1, i)
    put(SS, f"B{r}", f"=$B{r1}", "formula", bold=True)
    put(SS, f"C{r}", f"=$L{r1}*{I('E','socass_ne')}+(1-$L{r1})*{I('E','socass_oe')}", "link", P1)
    put(SS, f"D{r}", f"=$K{r1}*{I('E','ltu_ub_ne')}+(1-$K{r1})*{I('E','ltu_ub_oe')}", "link", P1)
    put(SS, f"E{r}", f"=$M{r1}*{I('E','strict_ne')}+(1-$M{r1})*{I('E','strict_oe')}", "link", P1)
    put(SS, f"F{r}", f"=$J{r1}*$D{r}", "formula", N0)
    put(SS, f"G{r}", f"=$F{r1}*$C{r}", "formula", N0)
    put(SS, f"H{r}", f"=$G{r1}*$E{r}", "formula", N0)
    put(SS, f"I{r}", f"=$H{r1}*$E{r}", "formula", N0)
    put(SS, f"J{r}", f"=$G{r}+$H{r}+$I{r}", "formula", N0)
    put(SS, f"K{r}", f"=$J{r}-$F{r}", "formula", N0, bold=True)
    put(SS, f"L{r}", f"=$J{r}/$J{r1}", "formula", P1)
    put(SS, f"M{r}", f"=Inputs!$K{a}", "link", "0")
    put(SS, f"N{r}", f"=$K{r}*$M{r}/12", "formula", N0)
T2T = T2 + NW
put(SS, f"B{T2T}", "Total", "text", bold=True)
for col in "FGHIJKN":
    put(SS, f"{col}{T2T}", f"=SUM({col}{T2}:{col}{T2T-1})", "formula", N0, bold=True)
put(SS, f"D{T2T}", f"=$F{T2T}/$J{T1T}", "formula", P1, bold=True)
put(SS, f"L{T2T}", f"=$J{T2T}/$J{T1T}", "formula", P1, bold=True)
for col in "CDEFGHIJKLMN":
    SS[f"{col}{T2T}"].border = TOPLINE

# --- table 3 ----------------------------------------------------------------------------------
section(SS, T3 - 2, "3. Depth: the poverty gap (FGT1)")
header(SS, T3 - 1, 2, ["Wave", "Poverty gap without the reform", "Poverty gap with no benefit",
                       "Aggregate gap without the reform (person-eq.)",
                       "Aggregate gap with the reform (person-eq.)",
                       "EXTRA POVERTY GAP (person-eq.)", "FGT1 with the reform",
                       "Poverty gap on a leefloon"], height=58)
for i in range(NW):
    r, r1, r2 = t(T3, i), t(T1, i), t(T2, i)
    put(SS, f"B{r}", f"=$B{r1}", "formula", bold=True)
    put(SS, f"C{r}", f"=$K{r1}*{I('F','ltu_ub_ne')}+(1-$K{r1})*{I('F','ltu_ub_oe')}", "link", P1)
    put(SS, f"D{r}", f"=$M{r1}*{I('F','strict_ne')}+(1-$M{r1})*{I('F','strict_oe')}", "link", P1)
    put(SS, f"I{r}", f"=$L{r1}*{I('F','socass_ne')}+(1-$L{r1})*{I('F','socass_oe')}", "link", P1)
    put(SS, f"E{r}", f"=$J{r1}*$C{r}", "formula", N0)
    put(SS, f"F{r}", f"=$F{r1}*$I{r}+($G{r1}+$H{r1})*$D{r}", "formula", N0)
    put(SS, f"G{r}", f"=$F{r}-$E{r}", "formula", N0, bold=True)
    put(SS, f"H{r}", f"=$F{r}/$J{r1}", "formula", P1)
T3T = T3 + NW
put(SS, f"B{T3T}", "Total", "text", bold=True)
for col in "EFG":
    put(SS, f"{col}{T3T}", f"=SUM({col}{T3}:{col}{T3T-1})", "formula", N0, bold=True)
put(SS, f"C{T3T}", f"=$E{T3T}/$J{T1T}", "formula", P1, bold=True)
put(SS, f"H{T3T}", f"=$F{T3T}/$J{T1T}", "formula", P1, bold=True)
for col in "CDEFGH":
    SS[f"{col}{T3T}"].border = TOPLINE
para(SS, T3T + 1, "The poverty gap (FGT1) is the average shortfall below the poverty line as a share "
     "of the line, counting people above the line as zero. The aggregate gap in person-equivalents is "
     "the number of people times that share: 1 person-equivalent = one full poverty line per year.",
     last_col=14)

# --- table 4 ----------------------------------------------------------------------------------
section(SS, T4 - 2, "4. What attributing exits to the reform would change (used by the theta scenarios)")
header(SS, T4 - 1, 2, ["Wave", "Poverty rate after a move to work", "Poverty gap after a move to work",
                       "Change in extra poor if ALL exits to work are attributed",
                       "Change in extra gap if ALL exits to work are attributed",
                       "Change in extra poor if ALL sickness exits are attributed, priced at all recipients",
                       "Change in extra gap, same",
                       "Poverty rate without the reform, people who left",
                       "Poverty gap without the reform, people who left"], height=72)
for i in range(NW):
    r, r1, r2, r3 = t(T4, i), t(T1, i), t(T2, i), t(T3, i)
    put(SS, f"B{r}", f"=$B{r1}", "formula", bold=True)
    put(SS, f"C{r}", f"=$N{r1}*{I('E','trans_work_ne')}+(1-$N{r1})*{I('E','trans_work_oe')}", "link", P1)
    put(SS, f"D{r}", f"=$N{r1}*{I('F','trans_work_ne')}+(1-$N{r1})*{I('F','trans_work_oe')}", "link", P1)
    put(SS, f"I{r}", f"=$N{r1}*{I('E','ltu_ub_ne')}+(1-$N{r1})*{I('E','ltu_ub_oe')}", "link", P1)
    put(SS, f"J{r}", f"=$N{r1}*{I('F','ltu_ub_ne')}+(1-$N{r1})*{I('F','ltu_ub_oe')}", "link", P1)
    put(SS, f"E{r}", f"=$D{r1}*($C{r}-$I{r})", "formula", N0)
    put(SS, f"F{r}", f"=$D{r1}*($D{r}-$J{r})", "formula", N0)
    put(SS, f"G{r}", f"=$E{r1}*({I('E','sickdisab')}-$I{r})", "link", N0)
    put(SS, f"H{r}", f"=$E{r1}*({I('F','sickdisab')}-$J{r})", "link", N0)
T4T = T4 + NW
put(SS, f"B{T4T}", "Total", "text", bold=True)
for col in "EFGH":
    put(SS, f"{col}{T4T}", f"=SUM({col}{T4}:{col}{T4T-1})", "formula", N0, bold=True)
    SS[f"{col}{T4T}"].border = TOPLINE
para(SS, T4T + 1, "If a share theta of the exits to work is caused by the reform, those people belong "
     "in the comparison: without the reform they would have kept their benefit (rate without the "
     "reform), with it they work (rate after a move to work). The extra poor then change by theta "
     "times column E. The people who left have their own household composition (s exit, table 1) "
     "and so their own rate without the reform (column I). "
     "Exits to a sickness benefit are priced at the rate without the reform, because "
     "RIZIV pays someone who falls ill before, or within 30 days after, the end date at the level of "
     "the unemployment benefit for six months; attributing them therefore changes nothing. Columns G "
     "and H show what the older assumption (all sickness recipients) would do; see Scenarios.",
     last_col=14)

# --- key results box --------------------------------------------------------------------------
pop, arop, line = (f"Inputs!$E${NAT[0]}", f"Inputs!$E${NAT[1]}", f"Inputs!$E${NAT[2]}")
key = [
    ("Extra people below the poverty line, full year (main estimate, theta = 0)", f"=$K${T2T}", N0, "formula"),
    ("Extra people below the poverty line, 2026 income year (partial exposure)", f"=$N${T2T}", N0, "formula"),
    ("Poverty rate of the affected group: without / with the reform", f"=$D${T2T}", P1, "formula"),
    ("Poverty gap (FGT1) of the affected group: without / with the reform", f"=$C${T3T}", P1, "formula"),
    ("Belgian at-risk-of-poverty rate: before / after", f"={arop}", P2, "link"),
    ("Extra poverty gap, person-equivalents", f"=$G${T3T}", N0, "formula"),
    ("Extra poverty gap, EUR m per year (see note below)", f"=$G${T3T}*{line}/1000000", N1, "link"),
    ("Bootstrap median and 95% interval, extra people in poverty",
     f"=Inputs!$E${BOOT['extra_poor']}", N0, "link"),
]
for k, (lab, f, fmt, kind) in enumerate(key):
    row = 6 + k
    put(SS, f"B{row}", lab, "text")
    put(SS, f"C{row}", f, kind, fmt, bold=True)
    SS[f"B{row}"].fill = GREY; SS[f"C{row}"].fill = GREY; SS[f"D{row}"].fill = GREY
put(SS, "D8", f"=$L${T2T}", "formula", P1, bold=True)
put(SS, "D9", f"=$H${T3T}", "formula", P1, bold=True)
put(SS, "D10", f"=({arop}*{pop}+$K${T2T})/{pop}", "link", P2, bold=True)
put(SS, "D13", f'=TEXT(Inputs!$F${BOOT["extra_poor"]},"#,##0")&" to "&TEXT(Inputs!$G${BOOT["extra_poor"]},"#,##0")',
    "link", bold=True)
para(SS, 15, "EUR m: the aggregate shortfall of the affected households relative to the poverty line, "
     "valued at the single-person line. It is what it would cost to lift everyone exactly to the line, "
     "not a cost or a saving for the government. The lower bound for the headcount, when part of the "
     "exits to work is attributed to the reform, is on the Scenarios sheet.",
     last_col=14, italic=True)

# ============================================================================================
# 4. Scenarios
# ============================================================================================
title(SC, "Scenarios",
      "Variants on the main estimate. Yellow = an assumption you can change. Blue = a value taken "
      "from a published study (the cell shows how it was derived, rounded to two decimals).")
widths(SC, {"B": 46, "C": 12, "D": 12, "E": 12, "F": 12, "G": 12, "H": 12, "I": 12, "J": 12,
            "K": 12, "L": 12, "M": 12, "N": 12, "O": 12, "P": 12})

# --- 1. theta --------------------------------------------------------------------------------
section(SC, 4, "1. Theta: how much of the outflow to work and sickness was caused by the reform")
para(SC, 5, "The main estimate (theta = 0) treats every exit to work or sickness as one that would "
     "have happened anyway. Studies with a comparison group show that part of it was caused by the "
     "reform. Each pair of columns below is one scenario: theta for work and for sickness, per wave. "
     "The result is the main estimate plus theta times table 4 of ShiftShare.", last_col=16)
TH0 = 9                                                      # first wave row of the theta table
scen = [
    ("RVA Tab 4.1.I", "RVA monitoring, transitions before the end date vs a year earlier",
     "counterfactual",
     [(th[("w1", "work")], th[("w1", "sickness")]), (th[("w2", "work")], th[("w2", "sickness")]),
      (th[("w3", "work")], th[("w3", "sickness")])] + [(th[("pooled", "work")], th[("pooled", "sickness")])] * 3),
    ("VDAB, matched", "VDAB Ontcijfert 45, Table 2, matched; work = 3 consecutive months worked",
     "counterfactual", [("=ROUND(0.037/(0.1155+0.037),2)", "=ROUND(0.14/(0.0771+0.14),2)")] * NW),
    ("VDAB, sickness excl. Advies Welzijn", "VDAB Ontcijfert 45, Table 2, without 'advies welzijn'",
     "counterfactual", [("=ROUND(0.037/(0.1155+0.037),2)", "=ROUND(0.064/(0.0931+0.064),2)")] * NW),
    ("VDAB, unmatched", "VDAB Ontcijfert 45, Table 2, unmatched estimates",
     "counterfactual", [("=ROUND(0.062/(0.1155+0.062),2)", "=ROUND(0.14/(0.0771+0.14),2)")] * NW),
    ("Actiris, Brussels", "view.brussels Nov 2026: work >= 1 month 15.3% vs 11.6%; sickness 11.2% vs 6.0%",
     "counterfactual", [("=ROUND(0.037/0.153,2)", "=ROUND(0.052/0.112,2)")] * NW),
    ("All exits attributed", "Extreme case: every exit to work and sickness caused by the reform",
     "counterfactual", [(1, 1)] * NW),
    ("VDAB, matched, old sickness pricing", "As 'VDAB, matched', with sickness exits priced at all "
     "sickness recipients (assumption before 1 Dec 2026)", "all recipients",
     [("=ROUND(0.037/(0.1155+0.037),2)", "=ROUND(0.14/(0.0771+0.14),2)")] * NW),
]
# two-row header: scenario name over its two columns
SC.cell(TH0 - 2, 2, "Scenario")
for k, (name, _, _, _) in enumerate(scen):
    c0 = 3 + 2 * k
    SC.merge_cells(start_row=TH0 - 2, start_column=c0, end_row=TH0 - 2, end_column=c0 + 1)
    SC.cell(TH0 - 2, c0, name)
    SC.cell(TH0 - 1, c0, "work"); SC.cell(TH0 - 1, c0 + 1, "sickness")
SC.cell(TH0 - 1, 2, "Wave")
for rr in (TH0 - 2, TH0 - 1):
    for cc in range(2, 3 + 2 * len(scen)):
        c = SC.cell(rr, cc)
        c.font = font(bold=True, color="FFFFFFFF"); c.fill = NAVY; c.alignment = CENTER; c.border = BOX
SC.row_dimensions[TH0 - 2].height = 44
for i in range(NW):
    row = TH0 + i
    put(SC, f"B{row}", f"=Inputs!$B{A0+i}", "link", bold=True)
    for k, (_, _, _, vals) in enumerate(scen):
        for j, v in enumerate(vals[i]):
            col = get_column_letter(3 + 2 * k + j)
            put(SC, f"{col}{row}", float(v) if not isinstance(v, str) else v, "input", DEC2, fill=YELLOW)
PRICE = TH0 + NW
put(SC, f"B{PRICE}", "Sickness exits priced at", "text", bold=True)
for k, (_, _, price, _) in enumerate(scen):
    col = get_column_letter(4 + 2 * k)
    put(SC, f"{col}{PRICE}", price, "input", fill=YELLOW)
    SC[f"{col}{PRICE}"].alignment = Alignment(horizontal="center")

# results per scenario
RS0 = PRICE + 4
section(SC, RS0 - 2, "Results per scenario")
header(SC, RS0 - 1, 2, ["Scenario", "Extra people in poverty", "Change vs main",
                        "Extra poverty gap (person-eq.)", "Change vs main", "Extra gap, EUR m",
                        "Source"], height=44)
SC.column_dimensions["H"].width = 12
put(SC, f"B{RS0}", "Main estimate (theta = 0)", "text", bold=True)
put(SC, f"C{RS0}", f"=ShiftShare!$K${T2T}", "link", N0, bold=True)
put(SC, f"E{RS0}", f"=ShiftShare!$G${T3T}", "link", N0, bold=True)
put(SC, f"G{RS0}", f"=E{RS0}*Inputs!$E${NAT[2]}/1000000", "link", N1, bold=True)
rng = lambda col: f"ShiftShare!${col}${T4}:${col}${T4T-1}"
for k, (name, srcnote, _, _) in enumerate(scen):
    row = RS0 + 1 + k
    cw = get_column_letter(3 + 2 * k)
    cs = get_column_letter(4 + 2 * k)
    w = f"${cw}${TH0}:${cw}${TH0+NW-1}"
    s = f"${cs}${TH0}:${cs}${TH0+NW-1}"
    p = f"${cs}${PRICE}"
    put(SC, f"B{row}", name, "text")
    put(SC, f"C{row}", f"=$C${RS0}+SUMPRODUCT({w},{rng('E')})"
                       f"+IF({p}=\"all recipients\",SUMPRODUCT({s},{rng('G')}),0)", "link", N0)
    put(SC, f"D{row}", f"=C{row}/$C${RS0}-1", "formula", P1)
    put(SC, f"E{row}", f"=$E${RS0}+SUMPRODUCT({w},{rng('F')})"
                       f"+IF({p}=\"all recipients\",SUMPRODUCT({s},{rng('H')}),0)", "link", N0)
    put(SC, f"F{row}", f"=E{row}/$E${RS0}-1", "formula", P1)
    put(SC, f"G{row}", f"=E{row}*Inputs!$E${NAT[2]}/1000000", "link", N1)
    put(SC, f"H{row}", srcnote, "text")
RS_VDAB = RS0 + 2                                            # row of 'VDAB, matched'
para(SC, RS0 + len(scen) + 1, "Why sickness barely matters: with sickness exits priced at the rate "
     "without the reform (RIZIV rule), attributing them to the reform changes nothing. The last "
     "scenario shows the older assumption, which priced them at the rate of all sickness and "
     "disability recipients (18%) and so overstated the offset.", last_col=16)

# --- 2. poverty rate after a move to work ------------------------------------------------------
W0 = RS0 + len(scen) + 4
section(SC, W0, "2. How poor are people who move from unemployment to work?")
para(SC, W0 + 1, "Only matters when theta for work is above zero. The SILC transition cell (unemployed "
     "in January, working in December, at least 6 months unemployed and 3 months employed) gives "
     "17% overall, 36% without another earner; all workers have 4.8%. Theta for work below:",
     last_col=16)
put(SC, f"B{W0+2}", "Theta for work", "text", bold=True)
put(SC, f"C{W0+2}", f"=$E${TH0}", "formula", DEC2, fill=YELLOW)
header(SC, W0 + 3, 2, ["Poverty rate after a move to work", "Rate", "Extra people in poverty",
                       "Change vs main"], height=30)
wrows = [("All workers (SILC 'employed')", f"=Inputs!$E${REF0+3}"),
         ("15%", 0.15), ("25%", 0.25), ("35%", 0.35)]
for k, (lab, v) in enumerate(wrows):
    row = W0 + 4 + k
    put(SC, f"B{row}", lab, "text")
    put(SC, f"C{row}", v, "link" if isinstance(v, str) else "input", P1,
        fill=None if isinstance(v, str) else YELLOW)
    put(SC, f"D{row}", f"=ShiftShare!$K${T2T}+$C${W0+2}*($C{row}*ShiftShare!$D${T1T}"
                       f"-SUMPRODUCT(ShiftShare!$D${T1}:$D${T1T-1},ShiftShare!$I${T4}:$I${T4T-1}))",
        "link", N0)
    put(SC, f"E{row}", f"=D{row}/ShiftShare!$K${T2T}-1", "link", P1)
row = W0 + 4 + len(wrows)
put(SC, f"B{row}", "SILC transition cells, blended per wave (as in section 1)", "text", bold=True)
put(SC, f"D{row}", f"=ShiftShare!$K${T2T}+$C${W0+2}*ShiftShare!$E${T4T}", "link", N0, bold=True)
put(SC, f"E{row}", f"=D{row}/ShiftShare!$K${T2T}-1", "link", P1)

# --- 3. r -------------------------------------------------------------------------------------
R0 = row + 3
section(SC, R0, "3. How poor is the group without any benefit? (r)")
para(SC, R0 + 1, "The main estimate uses a wave-specific r from the two SILC cells (table 2 of "
     "ShiftShare, column E). Here one r is applied to every wave, to the refused and to those with no "
     "identified destination. An r below the poverty rate without the reform would mean that losing "
     "the benefit reduces poverty, which signals a measurement problem.", last_col=16)
header(SC, R0 + 2, 2, ["r", "Extra people in poverty", "Poverty rate of the affected group with the reform",
                       "Belgian poverty rate after", "Check"], height=44)
for k, r_ in enumerate([0.40, 0.45, 0.50, 0.55, 0.60, 0.65, 0.70, 0.75, 0.80, 0.85, 0.90]):
    row = R0 + 3 + k
    put(SC, f"B{row}", r_, "input", P1, fill=YELLOW)
    put(SC, f"C{row}", f"=ShiftShare!$G${T2T}+$B{row}*(ShiftShare!$G${T1T}+ShiftShare!$H${T1T})"
                       f"-ShiftShare!$F${T2T}", "link", N0)
    put(SC, f"D{row}", f"=(ShiftShare!$F${T2T}+$C{row})/ShiftShare!$J${T1T}", "link", P1)
    put(SC, f"E{row}", f"=(Inputs!$E${NAT[1]}*Inputs!$E${NAT[0]}+$C{row})/Inputs!$E${NAT[0]}", "link", P2)
    put(SC, f"F{row}", f'=IF($B{row}<ShiftShare!$D${T2T},"below the rate without the reform","ok")', "link")

# --- 4. SILC pools ----------------------------------------------------------------------------
P0 = R0 + 3 + 11 + 2
section(SC, P0, "4. Which SILC years? (all other inputs unchanged)")
header(SC, P0 + 1, 2, ["SILC pool", "Persons in the boundary cell", "Extra people in poverty",
                       "Extra poverty gap (person-eq.)", "Extra gap, EUR m"], height=44)
s_at = f"ShiftShare!$K${T1}:$K${T1T-1}"
s_ll = f"ShiftShare!$L${T1}:$L${T1T-1}"
s_re = f"ShiftShare!$M${T1}:$M${T1T-1}"
nothing = f"(ShiftShare!$G${T1}:$G${T1T-1}+ShiftShare!$H${T1}:$H${T1T-1})"
atrisk = f"ShiftShare!$J${T1}:$J${T1T-1}"
llc = f"ShiftShare!$F${T1}:$F${T1T-1}"
for k, (lab, pc, gc, nc) in enumerate([("2023-2025 (main estimate)", "E", "F", "E"),
                                       ("2019-2025 without 2021-2022", "G", "H", "G"),
                                       ("2019-2025", "I", "J", "I")]):
    row = P0 + 2 + k
    def pool(col, name):
        return f"Inputs!${col}${POOL[name]}"
    def est(c):
        return (f"={pool(c,'socass_ne')}*SUMPRODUCT({llc},{s_ll})"
                f"+{pool(c,'socass_oe')}*SUMPRODUCT({llc},1-{s_ll})"
                f"+{pool(c,'strict_ne')}*SUMPRODUCT({nothing},{s_re})"
                f"+{pool(c,'strict_oe')}*SUMPRODUCT({nothing},1-{s_re})"
                f"-{pool(c,'ltu_ub_ne')}*SUMPRODUCT({atrisk},{s_at})"
                f"-{pool(c,'ltu_ub_oe')}*SUMPRODUCT({atrisk},1-{s_at})")
    put(SC, f"B{row}", lab, "text")
    put(SC, f"C{row}", f"=Inputs!${nc}${POOL['persons']}", "link", N0)
    put(SC, f"D{row}", est(pc), "link", N0)
    put(SC, f"E{row}", est(gc), "link", N0)
    put(SC, f"F{row}", f"=E{row}*Inputs!$E${NAT[2]}/1000000", "link", N1)

# --- 5. calendar 2026 and the ruling -----------------------------------------------------------
K0 = P0 + 7
section(SC, K0, "5. Calendar 2026 and Constitutional Court ruling 96/2026 (10 September 2026)")
para(SC, K0 + 1, "The full-year effect counts twelve months without benefit. In 2026 the later waves lost "
     "their benefit during the year. The Court annulled the shorter transition for forfait recipients "
     "(waves 1-3), who keep their right until about 1 July 2026 if back-payments are made: six months "
     "of exposure in 2026. The time limit itself stands, so the full-year effect does not change.",
     last_col=16)
header(SC, K0 + 2, 2, ["Wave", "Months 2026, as legislated", "Months 2026, after the ruling",
                       "Extra poor, full year", "Extra poor 2026, as legislated",
                       "Extra poor 2026, after the ruling", "Extra gap, full year",
                       "Extra gap 2026, as legislated", "Extra gap 2026, after the ruling"], height=58)
for i in range(NW):
    row = K0 + 3 + i
    put(SC, f"B{row}", f"=Inputs!$B{A0+i}", "link", bold=True)
    put(SC, f"C{row}", f"=Inputs!$K{A0+i}", "link", "0")
    if i < 3:
        put(SC, f"D{row}", 6, "input", "0", fill=YELLOW)
    else:
        put(SC, f"D{row}", f"=$C{row}", "formula", "0")
    put(SC, f"E{row}", f"=ShiftShare!$K${T2+i}", "link", N0)
    put(SC, f"F{row}", f"=$E{row}*$C{row}/12", "formula", N0)
    put(SC, f"G{row}", f"=$E{row}*$D{row}/12", "formula", N0)
    put(SC, f"H{row}", f"=ShiftShare!$G${T3+i}", "link", N0)
    put(SC, f"I{row}", f"=$H{row}*$C{row}/12", "formula", N0)
    put(SC, f"J{row}", f"=$H{row}*$D{row}/12", "formula", N0)
KT = K0 + 3 + NW
put(SC, f"B{KT}", "Total", "text", bold=True)
for col in "EFGHIJ":
    put(SC, f"{col}{KT}", f"=SUM({col}{K0+3}:{col}{KT-1})", "formula", N0, bold=True)
    SC[f"{col}{KT}"].border = TOPLINE
put(SC, f"B{KT+1}", "Extra gap, EUR m", "text")
for col in "HIJ":
    put(SC, f"{col}{KT+1}", f"={col}{KT}*Inputs!$E${NAT[2]}/1000000", "link", N1)

# --- 6. the poverty rate on a leefloon ------------------------------------------------------------
L0 = KT + 4
section(SC, L0, "6. How poor are people on a leefloon? (all other inputs unchanged)")
para(SC, L0 + 1, "Most leefloon recipients from this reform live in a household without another earner "
     "(s leefloon, 74-88%). The main estimate therefore splits the leefloon rate by household type, "
     "like the other rates. One rate for all leefloon households (53%, used until December 2026) "
     "puts these households below their own poverty rate without the reform (69%), so that moving "
     "to a leefloon would appear to reduce poverty. The 'self unemployed' cells leave out children "
     "and pensioners in a leefloon household but rest on 39 and 63 persons.", last_col=16)
header(SC, L0 + 2, 2, ["Leefloon poverty rate", "Rate, no other earner", "Rate, other earner",
                       "Extra people in poverty", "Change vs main", "Extra poverty gap (person-eq.)",
                       "Change vs main"], height=44)
LLROW = L0 + 3
def ll_est(a_ne, a_oe, g_ne, g_oe):
    h = (f"=ShiftShare!$K${T2T}-ShiftShare!$G${T2T}+{a_ne}*SUMPRODUCT({llc},{s_ll})"
         f"+{a_oe}*SUMPRODUCT({llc},1-{s_ll})")
    g = (f"=ShiftShare!$G${T3T}-SUMPRODUCT({llc},ShiftShare!$I${T3}:$I${T3T-1})"
         f"+{g_ne}*SUMPRODUCT({llc},{s_ll})+{g_oe}*SUMPRODUCT({llc},1-{s_ll})")
    return h, g
variants = [("Split by household type (main estimate)", "socass_ne", "socass_oe"),
            ("Split, self unemployed 6+ months", "socass_u_ne", "socass_u_oe"),
            ("One rate for all leefloon households (until Dec 2026)", "socass", "socass")]
for k, (lab, cne, coe) in enumerate(variants):
    row = LLROW + k
    put(SC, f"B{row}", lab, "text", bold=(k == 0))
    put(SC, f"C{row}", f"={I('E', cne)}", "link", P1)
    put(SC, f"D{row}", f"={I('E', coe)}", "link", P1)
    h, g = ll_est(f"$C{row}", f"$D{row}", I('F', cne), I('F', coe))
    put(SC, f"E{row}", h, "link", N0, bold=(k == 0))
    put(SC, f"F{row}", f"=E{row}/ShiftShare!$K${T2T}-1", "link", P1)
    put(SC, f"G{row}", g, "link", N0, bold=(k == 0))
    put(SC, f"H{row}", f"=G{row}/ShiftShare!$G${T3T}-1", "link", P1)

# --- 7. household members (sensitivity, 4 Dec 2026) --------------------------------------------
# The main estimate counts PEOPLE WHO LOST A BENEFIT. Poverty is measured on household income, so
# when such a person falls below the line, the partner and children fall with them. Needs
# silc_aggregates.do v1.10 or later (hh_* and m_nkids* columns).
# Which household size? The extra poor are people who were NOT poor without the reform (apart from
# work, the reform raises nobody's income), so their households are those of the NON-poor in the
# counterfactual cell: (all - poor) / (1 - AROP). In the second estimate, people who move into work
# because of the reform LEAVE poverty; they were poor, so their households are those of the poor.
# The poverty gap deepens for the poor and the newly poor alike: mean household size.
# Couples who are both in the cell are counted once (the *_adj columns).
if "hh_n_adj" in cells.columns:
    H0 = LLROW + len(variants) + 3
    section(SC, H0, "7. Counting household members too (sensitivity; the main estimate counts affected people)")
    para(SC, H0 + 1, "Poverty is measured on household income. When someone who lost a benefit falls below "
         "the line, the partner and children fall with them, and the main estimate does not count them. "
         "Here the extra poor of each household type are multiplied by a household size from the BE-SILC "
         "cell 'long-term unemployed, still on benefit' (2023-2025); the household does not change when the "
         "benefit stops. The extra poor were NOT poor without the reform, so they get the size of the "
         "non-poor households; people who leave poverty through work (second estimate) get the size of the "
         "poor households; the poverty gap gets the mean size. Couples who are both long-term unemployed "
         "are counted once. No bootstrap interval.", last_col=16)
    header(SC, H0 + 2, 2, ["Household type", "Persons per extra poor person (non-poor households; used)",
                           "Persons per person leaving poverty via work (poor households)",
                           "Mean household size (used for the gap)", "Children per extra poor person",
                           "Children per person leaving poverty", "SILC cell"], height=72)
    MULT = {}
    for k, (lab, g) in enumerate([("No other earner", "ne"), ("Other earner present", "oe")]):
        row = H0 + 3 + k
        MULT[g] = row
        c = f"ltu_ub_{g}"
        v = lambda col: float(cells.loc[("base", c), col])
        a = v("arop")
        put(SC, f"B{row}", lab, "text", bold=True)
        put(SC, f"C{row}", round((v("hh_n_adj") - v("hh_poor_adj")) / (1 - a), 2), "input", DEC2, fill=YELLOW)
        put(SC, f"D{row}", round(v("hh_poor_adj") / a, 2), "input", DEC2, fill=YELLOW)
        put(SC, f"E{row}", round(v("hh_n_adj"), 2), "input", DEC2, fill=YELLOW)
        put(SC, f"F{row}", round((v("m_nkids_adj") - v("kids_poor_adj")) / (1 - a), 2), "input", DEC2)
        put(SC, f"G{row}", round(v("kids_poor_adj") / a, 2), "input", DEC2)
        put(SC, f"H{row}", c, "text")
    # per wave: the main estimate split by household type, then weighted
    HW0 = H0 + 7
    header(SC, HW0 - 1, 2, ["Wave", "Extra poor, no other earner", "Extra poor, other earner",
                            "Check: minus ShiftShare (should be 0)", "FIRST ESTIMATE incl. household",
                            "of which children", "Extra gap incl. household (person-eq.)",
                            "Theta work (second estimate, VDAB matched)", "SECOND ESTIMATE incl. household",
                            "of which children", "Extra gap incl. household, second estimate"], height=58)
    c = lambda col, g: f"${col}${MULT[g]}"
    def part(g, col, r1):
        """Extra poor (col E) or extra gap (col F) carried by one household type, one wave."""
        sw = "" if g == "ne" else "1-"
        return (f"ShiftShare!$F{r1}*({sw}ShiftShare!$L{r1})*{I(col, 'socass_' + g)}"
                f"+(ShiftShare!$G{r1}+ShiftShare!$H{r1})*({sw}ShiftShare!$M{r1})*{I(col, 'strict_' + g)}"
                f"-ShiftShare!$J{r1}*({sw}ShiftShare!$K{r1})*{I(col, 'ltu_ub_' + g)}")
    def work(g, r1, col="E"):
        """Change per unit theta of work for one household type (ShiftShare table 4, split);
        col E = poverty risk, F = poverty gap. Negative: people who leave poverty."""
        sw = "" if g == "ne" else "1-"
        return f"ShiftShare!$D{r1}*({sw}ShiftShare!$N{r1})*({I(col, 'trans_work_' + g)}-{I(col, 'ltu_ub_' + g)})"
    for i in range(NW):
        row, r1, r2 = HW0 + i, t(T1, i), t(T2, i)
        put(SC, f"B{row}", f"=ShiftShare!$B{r1}", "link", bold=True)
        put(SC, f"C{row}", "=" + part("ne", "E", r1), "link", N0)
        put(SC, f"D{row}", "=" + part("oe", "E", r1), "link", N0)
        put(SC, f"E{row}", f"=ROUND($C{row}+$D{row}-ShiftShare!$K{r2},6)", "link", N0)
        put(SC, f"F{row}", f"=$C{row}*{c('C','ne')}+$D{row}*{c('C','oe')}", "formula", N0)
        put(SC, f"G{row}", f"=$C{row}*{c('F','ne')}+$D{row}*{c('F','oe')}", "formula", N0)
        put(SC, f"H{row}", f"=({part('ne', 'F', r1)})*{c('E','ne')}+({part('oe', 'F', r1)})*{c('E','oe')}", "link", N0)
        put(SC, f"I{row}", f"=$E${TH0 + i}", "link", DEC2)
        put(SC, f"J{row}", f"=$F{row}+$I{row}*({work('ne', r1)}*{c('D','ne')}+{work('oe', r1)}*{c('D','oe')})", "link", N0)
        put(SC, f"K{row}", f"=$G{row}+$I{row}*({work('ne', r1)}*{c('G','ne')}+{work('oe', r1)}*{c('G','oe')})", "link", N0)
        put(SC, f"L{row}", f"=$H{row}+$I{row}*({work('ne', r1, 'F')}*{c('E','ne')}+{work('oe', r1, 'F')}*{c('E','oe')})", "link", N0)
    HWT = HW0 + NW
    put(SC, f"B{HWT}", "Total", "text", bold=True)
    for col in "CDEFGHJKL":
        put(SC, f"{col}{HWT}", f"=SUM({col}{HW0}:{col}{HWT-1})", "formula", N0, bold=True)
        SC[f"{col}{HWT}"].border = TOPLINE
    put(SC, f"B{HWT+1}", "Belgian at-risk-of-poverty rate, incl. household members", "text")
    put(SC, f"F{HWT+1}", f"=Inputs!$E${NAT[1]}+F{HWT}/Inputs!$E${NAT[0]}", "link", P2)
    put(SC, f"J{HWT+1}", f"=Inputs!$E${NAT[1]}+J{HWT}/Inputs!$E${NAT[0]}", "link", P2)
    put(SC, f"B{HWT+2}", "Upper variant: newly poor households as large as the mean (first estimate)", "text")
    put(SC, f"F{HWT+2}", f"=$C${HWT}*{c('E','ne')}+$D${HWT}*{c('E','oe')}", "formula", N0)
    para(SC, HWT + 3, "Yellow: the household sizes used; change them to test. The upper variant gives the "
         "newly poor the mean household size instead of that of the non-poor. "
         "code/sensitivity_household_duration.py gives the same numbers.", last_col=16)

# ============================================================================================
# 5. Sources
# ============================================================================================
title(SRC, "Sources", "Where every input comes from, where to find it, and which script reads it.")
widths(SRC, {"B": 6, "C": 34, "D": 18, "E": 40, "F": 22, "G": 34, "H": 44, "I": 18, "J": 22, "K": 40})
header(SRC, 4, 2, ["ID", "Source", "Publisher", "What is used", "Used in", "File in repository (sources/)",
                   "Where to find it", "Reference period", "Read by", "Notes"], height=30)
POD_URL = "https://www.mi-is.be/nl/studies-publicaties-statistieken/uitsluiting-van-werkloosheid"
srcs = [
    ("S1", "Einde recht per golf: uitreform-cat-nl, -age-nl, -commune-nl", "RVA / ONEM",
     "People whose entitlement ended, per wave (Belgium, total)", "Inputs E",
     "uitreform-cat-nl_2026-09.xls (and -age-, -commune-)",
     "https://www.rva.be/statistieken/hervorming-van-de-werkloosheidsreglementering-cijfers",
     "Jan-Sep 2026", "parse_rva.py, build_flows.py",
     "Per-wave xls files on the RVA statistics page; rva.be blocks automated downloads, so download by hand."),
    ("S2", "Leefloon by month of exclusion: Tab 03 LL Cumul_Datum uitsluiting", "POD Maatschappelijke Integratie",
     "Leefloon grants per wave, total and new", "Inputs F, G",
     "Tab 03. LL Cumul_Datum uitsluiting_4.xlsx (sheet BELGIE)", POD_URL, "Jan-Sep 2026", "build_flows.py",
     "Counts from the file WITHOUT category split (the CAT version double counts category changes). "
     "Household composition of the grants (s leefloon) from 'Tab 03. LL CAT Cumul_Datum "
     "uitsluiting_5.xlsx', shares only."),
    ("S3", "Refusals: Tab 04 Weigeringen om een leefloon", "POD Maatschappelijke Integratie",
     "Refused leefloon requests (national distinct dossiers)", "Inputs H",
     "Tab 04. ... Weigeringen om een leefloon_4.xlsx (sheet BE NL)", POD_URL, "Jan-Sep 2026",
     "build_flows.py", "Dossier counts do not sum across OCMWs; use the national total."),
    ("S4", "Leefloon totals: Tab 02 LL Cumul", "POD Maatschappelijke Integratie",
     "Control totals (59,302 total, 54,300 new; inschakeling 5,314 / 4,789)", "Inputs control totals",
     "Tab 02. LL Cumul_6.xlsx", POD_URL, "Jan-Sep 2026", "build_flows.py (asserts)", ""),
    ("S5", "Monitoring beperking in de tijd van het recht, situatie 30 juni 2026", "RVA / ONEM",
     "Shares to work and sickness (Tab 4.2.II-VII, 4.5.1.V); the same by household category for "
     "s at risk and s exit (Tab 4.2.II, IV, V); transitions before the end date (Tab 4.1.I)",
     "Inputs I, J; Scenarios theta 'RVA Tab 4.1.I'", "Not included (report): see link",
     "https://www.onem.be/nieuws/2026/09/18/derde-monitoring-rva-inzicht-in-uitstroom-uit-werkloosheid-na-hervorming",
     "situation 30 June 2026", "build_flows.py (typed), theta_excess.py (typed)",
     "PDF tables; values typed into the scripts with the table number."),
    ("S6", "BE-SILC 2019-2025 microdata", "Statbel",
     "All poverty rates and gaps (two-cell estimates, transition cells, reference rates), poverty line",
     "Inputs sections B, C, D (line); bootstrap in E", "NOT included: licensed microdata",
     "https://statbel.fgov.be (microdata on request, under contract)", "SILC 2019-2025 (income 2018-2024)",
     "silc_aggregates.do -> output/silc_cells.csv, silc_waves.csv; bootstrap_cells.do",
     "The repository holds the aggregates only, with cells under 5 persons suppressed."),
    ("S7", "De beperking van de werkloosheidsuitkering in de tijd: een eerste impactevaluatie (Ontcijfert 45)",
     "VDAB", "Difference-in-differences effects on work and sickness (Table 2)", "Scenarios theta 'VDAB'",
     "Not included (report): see link", "https://www.vdab.be/trends-en-cijfers/beperking-werkloosheidsuitkering",
     "Jul 2025-Aug 2026", "typed in build_workbook.py", "Flanders only."),
    ("S8", "Impact van de beperking van de werkloosheidsuitkeringen in de tijd", "view.brussels (Actiris)",
     "Cohort comparison: work, leefloon, sickness after 12 months", "Scenarios theta 'Actiris'",
     "Not included (report): see link", "https://view.brussels (publications; exact URL to be added)", "Jul 2025-Jun 2026",
     "typed in build_workbook.py", "Brussels only."),
    ("S9", "Arbeidsongeschiktheidsuitkering voor werklozen; beperking in de tijd", "RIZIV / INAMI",
     "Rule: benefit = unemployment benefit for 6 months; no right if ill more than 30 days after the end date",
     "Pricing of sickness exits (ShiftShare table 4)", "-",
     "https://www.inami.fgov.be/nl/thema-s/arbeidsongeschiktheid/werknemers-en-werklozen/de-arbeidsongeschiktheidsuitkering",
     "rules in force 2026", "-",
     "See also .../beperking-van-werkloosheid-in-de-tijd-impact-op-uw-recht-op-arbeidsongeschiktheids-of-moederschapsuitkeringen"),
    ("S10", "Arrest nr. 96/2026", "Grondwettelijk Hof",
     "Annulment of the shorter transition for forfait recipients (waves 1-3)", "Scenarios section 5", "-",
     "https://nl.const-court.be/96/2026.pdf", "10 September 2026", "-", ""),
    ("S11", "EU-SILC 2025 results for Belgium", "FOD Sociale Zekerheid / Statbel",
     "Belgian at-risk-of-poverty rate (10.9%)", "Inputs section D", "-",
     "https://socialsecurity.belgium.be/sites/default/files/content/docs/en/publications/silc/"
     "silc-analysis-social-situation-and-protection-belgium-2025-results-en.pdf",
     "SILC 2025 (income 2024)", "-", "Population (11.8 million) is a rounded Statbel figure."),
    ("S12", "Monitoring policy brief, October 2026", "RVA / ONEM", "Context only; no numbers used",
     "-", "Not included (report): see link", "https://www.rva.be", "situation 30 June 2026", "-",
     "Summary of S5 in English."),
    ("S13", "Leefloon by month of exclusion and household category: Tab 03 LL CAT Cumul_Datum uitsluiting",
     "POD Maatschappelijke Integratie",
     "Share of leefloon recipients without another earner, per wave (s leefloon)", "Inputs A (s leefloon)",
     "Tab 03. LL CAT Cumul_Datum uitsluiting_5.xlsx", POD_URL, "Jan-Sep 2026", "build_flows.py",
     "Shares only; counts come from S2. POD MI classifies by the actual living situation (social inquiry), "
     "RVA (S1) by the national register. For alleenwonenden in waves 1-2 the shares to leefloon, work and "
     "sickness therefore sum to more than 100%. The categories are used only to split people with and "
     "without another earner, where the mismatch largely cancels; the composition of the refused and "
     "no-destination group remains a derived quantity."),
]
for k, rec in enumerate(srcs):
    row = 5 + k
    for j, v in enumerate(rec):
        c = SRC.cell(row, 2 + j, v)
        c.font = font(bold=(j == 0)); c.alignment = WRAP; c.border = BOX
    SRC.row_dimensions[row].height = 58

# pipeline
PL = 5 + len(srcs) + 2
section(SRC, PL, "How to reproduce the workbook (run from the repository root)")
header(SRC, PL + 1, 2, ["Step", "Script", "Language", "Reads", "", "Writes", "", "", "", "Notes"], height=20)
steps = [
    ("1", "code/parse_rva.py", "Python", "sources/uitreform-*-nl_2026-09.xls", "output/rva_tidy_*_2026-09.csv",
     "Cells shown as '<10' become missing, with a flag."),
    ("2", "code/check_and_compare_rva.py", "Python", "output/rva_tidy_*.csv", "log only",
     "Consistency checks; compares vintages."),
    ("3", "code/silc_aggregates.do", "Stata", "BE-SILC microdata (outside the repository)",
     "output/silc_cells.csv, output/silc_waves.csv", "Set the global SILC to your microdata folder."),
    ("4", "code/build_flows.py", "Python", "output/rva_tidy_category_2026-09.csv; POD MI Tab 03 (with and "
     "without category), Tab 04", "output/flows_2026-09.csv",
     "Asserts the published control totals; computes the four household compositions (s)."),
    ("5", "code/theta_excess.py", "Python", "RVA Tab 4.1.I (typed in the script)", "output/theta_excess.csv", ""),
    ("6", "code/bootstrap_cells.do", "Stata", "pooled SILC file from step 3",
     "output/bootstrap_base_persons_laplace.csv", "2,000 replicates; about an hour."),
    ("7", "code/build_workbook.py", "Python", "output/flows_2026-09.csv, silc_cells.csv, silc_waves.csv, "
     "theta_excess.csv, bootstrap csv", "docs/poverty_impact_UI_time_limit.xlsx",
     "Formulas have no cached values until opened in Excel or recalculated (LibreOffice)."),
    ("8", "code/make_pdf.py", "Python", "docs/nota-armoede-impact.md", "docs/VanLancker-nota-armoede-impact.pdf",
     "The policy note (Dutch)."),
]
for k, (n, scr, lang, reads, writes, note) in enumerate(steps):
    row = PL + 2 + k
    vals = {2: n, 3: scr, 4: lang, 5: reads, 7: writes, 11: note}
    SRC.merge_cells(start_row=row, start_column=5, end_row=row, end_column=6)
    SRC.merge_cells(start_row=row, start_column=7, end_row=row, end_column=10)
    for col, v in vals.items():
        c = SRC.cell(row, col, v); c.font = font(bold=(col == 2)); c.alignment = WRAP
    SRC.row_dimensions[row].height = 30

# ============================================================================================
# 6. Introduction
# ============================================================================================
title(INTRO, "Poverty impact of the Belgian time limit on unemployment benefits",
      f"Calculation workbook. Version {VERSION}. Wim Van Lancker, KU Leuven (ReSPOND).")
widths(INTRO, {"B": 105, "C": 17, "D": 17})
# Text of this sheet as edited by Wim Van Lancker in Excel on 2 December 2026 (two typos fixed,
# heading 'decomposition' -> 'analysis', as agreed).
rows = []
def block(head, *texts, gap=True):
    """A heading followed by one or more paragraphs; the last paragraph is followed by a blank
    row unless gap=False."""
    rows.append(("head", head, True))
    for k, text in enumerate(texts):
        rows.append(("para", text, gap if k == len(texts) - 1 else False))

block("Context and acknowledgment",
      "Since 1 January 2026 Belgium limits unemployment benefits in time. People who had been on a "
      "benefit for a long time lose it in waves between January 2026 and July 2027. This workbook "
      "estimates how many of them end up below the poverty line because of it, and how much deeper "
      "their poverty becomes. It is the calculation behind the policy note 'Armoede-impact van de "
      "beperking van de werkloosheidsuitkering in de tijd' (in Dutch).",
      "All codes and source files (with the exception of the BE-SILC microdata) are available on Github: "
      "XX . The python and Stata do-files have been created with the help of Anthropic Claude's Opus 5.5 "
      "model; micro data was never touched by external AI-models. All codes have been amended (where "
      "necessary) and double checked, and the responsibility for the results solely lies with Wim Van "
      "Lancker. ",
      "Questions: wim.vanlancker@kuleuven.be ", gap=False)
block("How the shift-share analysis works",
      "1. For each wave, the administrative data tell us how many people lost their benefit and where "
      "they went: a leefloon, a refused leefloon, work, a sickness benefit, or no identified destination "
      "(sheet Inputs, section A).\n"
      "2. BE-SILC tells us how poor people are in each of those situations, and how poor the same people "
      "would have been had they kept their benefit (Inputs, section B). The rates are estimated "
      "separately for people with and without another earner in the household, and mixed per wave "
      "according to the household composition (s) of each group: the people at risk, the leefloon "
      "recipients, and the refused and those with no identified destination.\n"
      "3. Multiplying the counts by the rates and adding up gives the number of poor with the reform; "
      "doing the same with the benefit kept gives the number without it. The difference is the effect "
      "(sheet ShiftShare). The same is done for the depth of poverty (the poverty gap, FGT1).")
block("Main choices, and why",
      "For the main results, exits to work and to a sickness benefit are left out of both sides (theta = 0): "
      "they are treated as exits that would have happened anyway. This is an upper bound estimation. \n"
      "Studies with a comparison group (VDAB, Actiris) find that about a quarter of the exits to work was "
      "caused by the reform; counting those lowers the headcount (sheet Scenarios). These scenarios are "
      "reported as a lower bound estimation, since poverty rates associated with only temporary or low "
      "quality work are usually higher.\n"
      "Every poverty rate, including the one for leefloon recipients, is split by whether there is another "
      "earner in the household, because that is a key factor that determines a household's poverty risk. \n"
      "Sickness exits are given the same poverty risk as the risk without the reform, because in the "
      "majority of cases the sickness benefit of an unemployed person equals the unemployment benefit for "
      "six months (according to RIZIV documentation).\n"
      "The result is a full-year effect, once everyone has been without a benefit for a whole year. The "
      "results thus cannot be translated into an effect for the 'year 2026', since the later waves lost "
      "their benefit during the year.")

r = 4
for kind, text, gap in rows:
    if kind == "head":
        section(INTRO, r, text); r += 1
    else:
        para(INTRO, r, text, last_col=2, chars_per_line=110); r += 2 if gap else 1

section(INTRO, r, "Key results (live: they follow the inputs)"); r += 1
header(INTRO, r, 2, ["", "Without the reform", "With the reform"], height=30); r += 1
kr = [
    ("Extra people below the poverty line, full year (main estimate)", None, f"=ShiftShare!$K${T2T}", N0),
    ("Lower variant: a quarter of the exits to work caused by the reform (VDAB)", None,
     f"=Scenarios!$C${RS_VDAB}", N0),
    ("Extra people below the poverty line, 2026 income year", None, f"=ShiftShare!$N${T2T}", N0),
    ("Poverty rate of the affected group", f"=ShiftShare!$D${T2T}", f"=ShiftShare!$L${T2T}", P1),
    ("Poverty gap (FGT1) of the affected group", f"=ShiftShare!$C${T3T}", f"=ShiftShare!$H${T3T}", P1),
    ("Belgian at-risk-of-poverty rate", f"=Inputs!$E${NAT[1]}", "=ShiftShare!$D$10", P2),
]
for lab, a, b, fmt in kr:
    put(INTRO, f"B{r}", lab, "text")
    if a:
        put(INTRO, f"C{r}", a, "link", fmt, bold=True)
    put(INTRO, f"D{r}", b, "link", fmt, bold=True)
    for col in "BCD":
        INTRO[f"{col}{r}"].fill = GREY
    r += 1
r += 1
section(INTRO, r, "Sheets"); r += 1
for name, what in [("Inputs", "Every number the calculation uses, with control totals against the published figures."),
                   ("ShiftShare", "The main estimate, wave by wave: counts, headcount, depth, and the "
                                  "building blocks for the theta scenarios."),
                   ("Scenarios", "Theta from RVA, VDAB and Actiris; the poverty rate after a move to work; "
                                 "the poverty rate of the group without a benefit; other SILC years; "
                                 "calendar 2026 and the Constitutional Court ruling; the leefloon rate."),
                   ("Sources", "Every source, where to find it, and the scripts that turn it into the inputs.")]:
    put(INTRO, f"B{r}", name, "text", bold=True)
    r += 1
    para(INTRO, r, what, last_col=2, chars_per_line=110)
    r += 1
r += 1
section(INTRO, r, "Colour code"); r += 1
for txt_, color, fill in [("Blue: a number taken from a source or a published study", BLUE, None),
                          ("Yellow fill: an assumption you are invited to change", BLACK, YELLOW),
                          ("Black: a formula on the same sheet", BLACK, None),
                          ("Green: a formula that links to another sheet", GREEN, None)]:
    c = INTRO.cell(r, 2, txt_); c.font = font(color=color)
    if fill:
        c.fill = fill
    r += 1
r += 1
section(INTRO, r, "Limits worth knowing"); r += 1
para(INTRO, r, "The poverty rates come from BE-SILC, a survey, and describe situations similar to, not "
     "identical with, losing a benefit under this reform. The group with no benefit and no other earner "
     "has only 14 persons in the main SILC pool (38 in 2019-2025, 98% poor). The household composition "
     "per wave (s) and the shares to work and sickness for waves 4 and 5 are not yet observed directly. "
     "Behavioural responses (household splitting, partner labour supply, displacement of other job "
     "seekers) are not modelled. Wave 5 runs until July 2027 and is barely in the data.",
     last_col=2, chars_per_line=110)
r += 2
section(INTRO, r, "Reproducing it"); r += 1
para(INTRO, r, "The Sources sheet lists every source and the scripts, in order. With the source files "
     "in sources/ and the SILC aggregates in output/, 'python code/build_flows.py' followed by "
     "'python code/build_workbook.py' rebuilds this file. The BE-SILC microdata are licensed by Statbel "
     "and are not part of the repository; the repository holds only the aggregates the Stata scripts "
     "produce.", last_col=2, chars_per_line=110)

for ws in wb.worksheets:
    ws.page_setup.orientation = "landscape" if ws is not INTRO else "portrait"
    ws.page_setup.paperSize = ws.PAPERSIZE_A4
    ws.sheet_properties.pageSetUpPr.fitToPage = True
    ws.page_setup.fitToWidth = 1
    ws.page_setup.fitToHeight = 0
    ws.print_options.horizontalCentered = False
    ws.page_margins.left = ws.page_margins.right = 0.4
SS.freeze_panes = "C4"
wb.active = 0
wb.save(OUT)
print("saved", OUT)
