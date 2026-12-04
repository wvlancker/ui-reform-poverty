"""Two sensitivity analyses on the main estimate (theta = 0), added 4 December 2026 after a review.

Run from the repository root:  python code/sensitivity_household_duration.py

Reads  output/flows_2026-09.csv   (build_flows.py: RVA + POD MI, per wave)
       output/silc_cells.csv      (silc_aggregates.do v1.7 or later: needs the hh_* and dur_* columns)
Prints the results; writes nothing.

1. HOUSEHOLD MEMBERS. Poverty is measured on household income. When someone who loses a benefit
   falls below the line, the rest of the household falls with them. The main estimate counts only
   the people who lost a benefit. Here the extra poor of each household type (with and without
   another earner) are multiplied by a household size from the BE-SILC cell 'long-term unemployed,
   still on benefit' (the household does not change when the benefit stops):
     - the extra poor were NOT poor without the reform (apart from work, the reform raises nobody's
       income): household size of the NON-poor in the cell, (all - poor) / (1 - AROP);
     - second estimate: people who move into work because of the reform LEAVE poverty; they were
       poor: household size of the POOR in the cell;
     - the poverty gap deepens for the poor and the newly poor alike: mean household size.
   Couples who are both long-term unemployed are counted once (the *_adj columns, v1.10).
   Children: the same, with the number of children under 18 in the household.

2. DURATION. The main estimate gives every wave the same poverty rates within a household type;
   only the household composition differs between waves. But the waves also differ in how long
   people were unemployed. BE-SILC follows people for up to four years, so it can tell 'long-term
   unemployed this year AND last year' (dur_long, about two years or more) from 'this year only'
   (dur_short). Mapping to the waves (an inference, the RVA does not publish duration per wave):
   waves 1-3 (forfait, years of unemployment) = long; wave 5 and the inschakelingsuitkering =
   short; wave 4 (second compensation period) is run both ways.
     Variant A: only the poverty rate WITHOUT the reform depends on duration.
     Variant B: duration moves the rates after the reform (leefloon, no benefit) by the same
                factor, capped at 100%.
   A is the extreme case (long-term unemployment matters only while still on benefit); B assumes
   it weighs the same on both sides.
   Run twice: with the panel measure (dur_long / dur_short) and with PL200, years since age 18 not
   in paid work (nw8p = 8 years or more, nw8m = less; 8 years is also the RVA line between waves 2
   and 3, so waves 1-2 get nw8p and the others nw8m).
"""
import pandas as pd

F = pd.read_csv("output/flows_2026-09.csv").set_index("wave")
C = pd.read_csv("output/silc_cells.csv").set_index(["spec", "cell"])
POPULATION = 11_800_000          # Statbel, rounded, as on the Inputs sheet of the workbook


def rate(cell, col="arop", spec="base"):
    """A SILC cell value, rounded to 4 decimals as in the workbook (so the main estimate matches)."""
    return round(float(C.loc[(spec, cell), col]), 4)


def raw(cell, col, spec="base"):
    """A SILC cell value, unrounded."""
    return float(C.loc[(spec, cell), col])


def base_rates(col="arop", spec="base"):
    """The six rates of the main estimate, the same for every wave.
    ub = on benefit (without the reform), sa = leefloon, st = no benefit at all; _ne / _oe = without /
    with another earner in the household."""
    r = dict(ub_ne=rate("ltu_ub_ne", col, spec), ub_oe=rate("ltu_ub_oe", col, spec),
             sa_ne=rate("socass_ne", col, spec), sa_oe=rate("socass_oe", col, spec),
             st_ne=rate("strict_ne", col, spec), st_oe=rate("strict_oe", col, spec))
    return {w: dict(r) for w in F.index}


def shiftshare(rates):
    """The ShiftShare sheet of the workbook, wave by wave, split by household type.
    Extra poor = leefloon x its rate + (refused and no destination) x the no-benefit rate
                 - at risk x the rate without the reform,
    each rate blended by the share without another earner (s) of that group."""
    rows = []
    for w, f in F.iterrows():
        A = f.lost * (1 - f.share_work - f.share_sick)   # at risk: exits to work/sickness left out
        L = f.leefloon                                  # on a leefloon
        R = A - L                                       # refused or no identified destination
        r = rates[w]
        x_ne = (L * f.s_leefloon * r["sa_ne"] + R * f.s_rest * r["st_ne"]
                - A * f.s_atrisk * r["ub_ne"])
        x_oe = (L * (1 - f.s_leefloon) * r["sa_oe"] + R * (1 - f.s_rest) * r["st_oe"]
                - A * (1 - f.s_atrisk) * r["ub_oe"])
        rows.append(dict(wave=w, at_risk=A, x_ne=x_ne, x_oe=x_oe, extra=x_ne + x_oe))
    return pd.DataFrame(rows).set_index("wave")


def per_wave(df):
    return {w: int(round(v)) for w, v in df.extra.items()}


# ---------------------------------------------------------------- main estimate (check) ------
head, gap = shiftshare(base_rates("arop")), shiftshare(base_rates("gap"))
print(f"Main estimate: {head.extra.sum():,.0f} extra people in poverty (workbook: 14,284), "
      f"gap {gap.extra.sum():,.0f} person-equivalents (workbook: 10,015)")
print(f"  carried by people without another earner {head.x_ne.sum():,.0f}, with one {head.x_oe.sum():,.0f}")

# ---------------------------------------------------------------- 1. household members ------
TH_WORK = 0.24          # second estimate: a quarter of the exits to work caused by the reform (VDAB matched)

def theta_work(col):
    """Second-estimate term per household type: people who move into work because of the reform.
    Negative: they leave poverty."""
    ne = oe = 0.0
    for w, f in F.iterrows():
        W = f.lost * f.share_work
        ne += TH_WORK * W * f.s_exit * (rate("trans_work_ne", col) - rate("ltu_ub_ne", col))
        oe += TH_WORK * W * (1 - f.s_exit) * (rate("trans_work_oe", col) - rate("ltu_ub_oe", col))
    return {"ne": ne, "oe": oe}

M = {}
for g in ("ne", "oe"):
    c, a = f"ltu_ub_{g}", raw(f"ltu_ub_{g}", "arop")
    # rounded to 2 decimals, as on the Scenarios sheet of the workbook
    M[g] = dict(nonpoor=round((raw(c, "hh_n_adj") - raw(c, "hh_poor_adj")) / (1 - a), 2),
                poor=round(raw(c, "hh_poor_adj") / a, 2),
                mean=round(raw(c, "hh_n_adj"), 2),
                kids_nonpoor=round((raw(c, "m_nkids_adj") - raw(c, "kids_poor_adj")) / (1 - a), 2),
                kids_poor=round(raw(c, "kids_poor_adj") / a, 2))

print("\n1. HOUSEHOLD MEMBERS (household sizes from the cell 'long-term unemployed, on benefit')")
for g, lab in (("ne", "no other earner"), ("oe", "other earner present")):
    m = M[g]
    print(f"  {lab:21s} non-poor {m['nonpoor']:.2f}  poor {m['poor']:.2f}  mean {m['mean']:.2f}  "
          f"children: non-poor {m['kids_nonpoor']:.2f}, poor {m['kids_poor']:.2f}")
x = {"ne": head.x_ne.sum(), "oe": head.x_oe.sum()}
xg = {"ne": gap.x_ne.sum(), "oe": gap.x_oe.sum()}
tw, twg = theta_work("arop"), theta_work("gap")
first = sum(x[g] * M[g]["nonpoor"] for g in M)
first_kids = sum(x[g] * M[g]["kids_nonpoor"] for g in M)
first_gap = sum(xg[g] * M[g]["mean"] for g in M)
second = first + sum(tw[g] * M[g]["poor"] for g in M)
second_kids = first_kids + sum(tw[g] * M[g]["kids_poor"] for g in M)
second_gap = first_gap + sum(twg[g] * M[g]["mean"] for g in M)
upper = sum(x[g] * M[g]["mean"] for g in M)
print(f"  first estimate : {head.extra.sum():7,.0f} affected -> {first:7,.0f} incl. household "
      f"(x{first / head.extra.sum():.2f}), children {first_kids:6,.0f}, gap {first_gap:6,.0f} person-eq, "
      f"national AROP +{first / POPULATION * 100:.2f} pp")
print(f"  second estimate: {head.extra.sum() + sum(tw.values()):7,.0f} affected -> {second:7,.0f} incl. household, "
      f"children {second_kids:6,.0f}, gap {second_gap:6,.0f} person-eq, national AROP +{second / POPULATION * 100:.2f} pp")
print(f"  upper variant (newly poor households as large as the mean): {upper:,.0f}")

# poverty rate of the affected group counted in persons rather than in affected people
pers = poor0 = 0.0
for w, f in F.iterrows():
    A = f.lost * (1 - f.share_work - f.share_sick)
    for g, s_ in (("ne", f.s_atrisk), ("oe", 1 - f.s_atrisk)):
        pers += A * s_ * raw(f"ltu_ub_{g}", "hh_n_adj")
        poor0 += A * s_ * raw(f"ltu_ub_{g}", "hh_poor_adj")
print(f"  poverty rate of the affected group, in persons ({pers:,.0f}): {poor0 / pers:.1%} -> "
      f"{(poor0 + first) / pers:.1%} (in affected people: 54.0% -> 67.3%)")

# ---------------------------------------------------------------- 2. duration ----------------
def duration_rates(spec, measure, wave4, variant_b, col):
    """measure 'panel': dur_long / dur_short; 'pl200': nw8p / nw8m."""
    out = base_rates(col, spec)
    for w in F.index:
        if measure == "panel":
            d = "long" if w in ("w1", "w2", "w3") else ("short" if w in ("w5", "IS") else wave4)
            cell = lambda g: f"dur_{d}_{g}"
        else:
            d = "p" if w in ("w1", "w2") else "m"
            cell = lambda g: f"nw8{d}_{g}"
        for g in ("ne", "oe"):
            new, old = raw(cell(g), col, spec), raw(f"ltu_ub_{g}", col, spec)
            out[w][f"ub_{g}"] = new
            if variant_b:
                for k in (f"sa_{g}", f"st_{g}"):
                    out[w][k] = min(1.0, out[w][k] * new / old)
    return out

print("\n2. DURATION (counterfactual rate by duration; A = only without the reform, B = both sides)")
for spec in ("base", "all"):
    h0, g0 = shiftshare(base_rates("arop", spec)), shiftshare(base_rates("gap", spec))
    print(f"  pool {spec}: main {h0.extra.sum():,.0f}, gap {g0.extra.sum():,.0f}; per wave {per_wave(h0)}")
    runs = [("panel", "long"), ("panel", "short"), ("pl200", None)]
    for measure, wave4 in runs:
        for vb in (False, True):
            h = shiftshare(duration_rates(spec, measure, wave4, vb, "arop"))
            q = shiftshare(duration_rates(spec, measure, wave4, vb, "gap"))
            lab = f"{measure}" + (f", wave 4 {wave4}" if wave4 else "")
            print(f"    {lab:20s} variant {'B' if vb else 'A'}: {h.extra.sum():7,.0f} "
                  f"({h.extra.sum() / h0.extra.sum() - 1:+.0%}), gap {q.extra.sum():6,.0f} "
                  f"({q.extra.sum() / g0.extra.sum() - 1:+.0%}); per wave {per_wave(h)}")
