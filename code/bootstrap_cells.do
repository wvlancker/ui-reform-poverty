*! bootstrap_cells.do -- v2.4, 2 Dec 2026
*!   v2.4: also bootstraps the LOWER VARIANT, in which a share theta of the
*!         exits to work is attributed to the reform (VDAB, matched: 0.24;
*!         Actiris gives the same). In every replicate the same resample feeds
*!         both the main estimate and the variant, so the two intervals are
*!         directly comparable. Exits to sickness add nothing: they are priced
*!         at the rate without the reform (RIZIV pays the unemployment level for
*!         six months), so their term is zero whatever theta for sickness is.
*!         Also reports the extra gap in percentage points of FGT1 for the
*!         affected group (extra person-equivalents / people at risk), the
*!         unit the note uses now that euro figures are dropped.
*!   v2.3: follows the main estimate of 2 Dec 2026.
*!         - The leefloon rate is split by other earner (socass_ne / socass_oe),
*!           like every other rate. Needs silc_aggregates.do v1.5 or later.
*!         - Each group has its own household composition: s_atrisk for the
*!           rate without the reform, s_leefloon for the leefloon rate, s_rest
*!           for r. One s for all groups (v2.2 and earlier) understated the
*!           counterfactual for the leefloon recipients.
*!         - The administrative inputs are READ from output/flows_2026-09.csv
*!           (code/build_flows.py) instead of typed, so they cannot drift.
*!         - A point estimate on the full sample is printed first; it must
*!           equal the workbook's main estimate (cell C6 of ShiftShare).
*!         - The output csv carries a 'version' column.
*!   v2.2: the prior for the boundary cell is a setting (global PRIOR). Default is
*!         now the uniform prior (Laplace): Beta(k+1, n-k+1), i.e. add one poor and
*!         one non-poor person. Jeffreys, Beta(k+0.5, n-k+0.5), is kept as a
*!         sensitivity run. Reason: Laplace is the more familiar choice, and in
*!         Franco, Little, Louis & Slud (2019, JSSAM) the uniform-prior and Wilson
*!         intervals perform best for proportions in complex surveys, Jeffreys
*!         slightly behind. At k = n Jeffreys is also the least conservative of the
*!         usual intervals.
*!   v2.1: needs silc_aggregates v1.3, where negative incomes are zero at source,
*!         so every gap is capped.
*! Run AFTER silc_aggregates.do, which writes the pooled file per specification
*! to the SILC folder (outside the repo).
*!
*! WHAT A BOOTSTRAP CAN AND CANNOT DO HERE
*! ---------------------------------------
*! It cannot rescue the boundary cell. When every person with no other earner
*! and no benefit is poor, resampling returns 'all poor' in most draws and a
*! percentile interval collapses on [1, 1]: the bootstrap is inconsistent for a
*! parameter on the boundary of its space. So this file bootstraps the ESTIMAND,
*! not the cell: resample persons, rebuild every rate, apply them to the fixed
*! administrative counts, recompute the headline. For the boundary cell each
*! replicate draws r from a Beta posterior: Beta(k+a, n-k+a), with a = 1
*! (uniform prior, Laplace; default) or a = 0.5 (Jeffreys). See global PRIOR.
*!
*! CHANGES SINCE v1 (7 Oct 2026)
*!  - administrative inputs: September 2026 vintage (was August)
*!  - the Beta draw can use UNIQUE PERSONS instead of rows (global JEFFN).
*!    The 15-of-15 cell was ~15 rows but fewer people, because BE-SILC is a
*!    rotating panel; counting rows overstates the information in the cell.
*!  - v1 printed the 5th-95th percentile under the label '95% interval'. That
*!    is a 90% interval. The note used the correct 2.5-97.5 line. Both are now
*!    labelled correctly.
*!  - results are exported to output/bootstrap_<spec>_<jeffn>_<prior>.csv

version 19
clear all
set more off
set varabbrev off

*=================================== SETTINGS: EDIT THESE =====================
global REPO   "C:/Users/u0116193/Projects/ui-reform-poverty"
global SILC   "C:/Users/u0116193/Data/BE-SILC"    // same folder as in silc_aggregates.do
global SPEC   "base"        // base | all | nocovid
global JEFFN  "persons"     // persons | rows: how n and k of the boundary cell are counted
                            // (rows reproduces October). Name kept for continuity.
global PRIOR  "laplace"     // laplace | jeffreys: prior for the boundary cell
global REPS   2000
global SEED   20261201
global THR    18780         // equivalised threshold, EUR per year (SILC 2025), for the euro figure
global THW    0.24          // theta for work in the lower variant (VDAB Ontcijfert, matched)
*==============================================================================

cd "$REPO"
local today = string(date(c(current_date), "DMY"), "%tdCCYY-NN-DD")
capture log close
log using "output/bootstrap_${SPEC}_${JEFFN}_${PRIOR}_`today'.log", replace text

* pseudo-count added to both 'poor' and 'not poor' in the boundary cell
if      "$PRIOR" == "laplace"  global A0 = 1      // uniform prior Beta(1,1)
else if "$PRIOR" == "jeffreys" global A0 = 0.5    // Jeffreys prior Beta(.5,.5)
else {
    display as error "global PRIOR must be laplace or jeffreys"
    exit 198
}

* Administrative inputs: read from output/flows_2026-09.csv (build_flows.py),
* the same file the workbook is built from. Population counts, not estimates:
* fixed across replicates. One row per wave (waves 1-5, inschakeling).
import delimited using "output/flows_2026-09.csv", clear varnames(1)
gen double work   = lost * share_work            // exits to work (as in the workbook)
gen double sick   = lost * share_sick            // exits to a sickness benefit
gen double atrisk = lost - work - sick           // theta = 0: exits out of both sides
gen double rest   = atrisk - leefloon - refused  // no identified destination
*                 1        2         3       4     5          6         7         8    9     10
mkmat atrisk leefloon refused rest s_atrisk s_leefloon s_rest lost work s_exit, matrix(W)
matrix list W, format(%9.3f)
* people at risk in all waves together: the denominator for the gap in
* percentage points (the workbook's 107,539)
quietly summarize atrisk
global NATRISK = r(sum)
display as text "People at risk, all waves: " as result %9.0f $NATRISK

use "$SILC/silc_pooled_${SPEC}.dta", clear
capture confirm variable g_socass no_other_earner g_strict g_ltu_ub
if _rc {
    display as error "pooled file lacks the group variables: rerun silc_aggregates.do v1.5"
    exit 111
}

capture program drop uirep
program define uirep, rclass
    * option point: no resampling and no Beta draw, i.e. the estimate on the
    * full sample, which must reproduce the workbook
    syntax [, POINT]
    preserve
    if "`point'" == "" {
        * resample PERSONS; idcluster gives each drawn copy its own id, so a
        * person drawn twice counts as two persons in the boundary-cell count
        bsample, cluster(pid) idcluster(bspid)
    }
    else {
        gen long bspid = pid
    }

    * --- cell estimates from the resample (weighted means) -------------------
    quietly summarize arop [aw=wt] if g_strict == 1 & no_other_earner == 0
    local a_r_oe = r(mean)
    quietly summarize gap [aw=wt] if g_strict == 1 & no_other_earner == 0
    local g_r_oe = r(mean)
    quietly summarize arop [aw=wt] if g_ltu_ub == 1 & no_other_earner == 0
    local a_c_oe = r(mean)
    quietly summarize gap [aw=wt] if g_ltu_ub == 1 & no_other_earner == 0
    local g_c_oe = r(mean)
    quietly summarize arop [aw=wt] if g_ltu_ub == 1 & no_other_earner == 1
    local a_c_ne = r(mean)
    quietly summarize gap [aw=wt] if g_ltu_ub == 1 & no_other_earner == 1
    local g_c_ne = r(mean)
    * leefloon, split by other earner (v2.3)
    quietly summarize arop [aw=wt] if g_socass == 1 & no_other_earner == 1
    local a_ll_ne = r(mean)
    quietly summarize gap [aw=wt] if g_socass == 1 & no_other_earner == 1
    local g_ll_ne = r(mean)
    quietly summarize arop [aw=wt] if g_socass == 1 & no_other_earner == 0
    local a_ll_oe = r(mean)
    quietly summarize gap [aw=wt] if g_socass == 1 & no_other_earner == 0
    local g_ll_oe = r(mean)
    * moved from unemployment to work during the year (v2.4): only used in the
    * lower variant, for the share theta of exits to work caused by the reform
    quietly summarize arop [aw=wt] if g_trans_work == 1 & no_other_earner == 1
    local a_w_ne = r(mean)
    quietly summarize gap [aw=wt] if g_trans_work == 1 & no_other_earner == 1
    local g_w_ne = r(mean)
    quietly summarize arop [aw=wt] if g_trans_work == 1 & no_other_earner == 0
    local a_w_oe = r(mean)
    quietly summarize gap [aw=wt] if g_trans_work == 1 & no_other_earner == 0
    local g_w_oe = r(mean)

    * --- the boundary cell: a Beta draw, not the resample mean ---------------
    * With k = n the resample mean is 1 in almost every replicate, so the cell
    * would add no uncertainty. Instead draw r from Beta(k+A0, n-k+A0): with
    * A0 = 1 this is Laplace's rule, one extra poor and one extra non-poor.
    if "$JEFFN" == "rows" {
        quietly count if g_strict == 1 & no_other_earner == 1
        local n = r(N)
        quietly count if g_strict == 1 & no_other_earner == 1 & arop == 1
        local k = r(N)
    }
    else {
        * one record per drawn person; poor if poor in at least half of the
        * person's rows in the cell
        tempvar pm tag
        bysort bspid: egen `pm' = mean(arop) if g_strict == 1 & no_other_earner == 1
        egen `tag' = tag(bspid) if g_strict == 1 & no_other_earner == 1
        quietly count if `tag' == 1
        local n = r(N)
        quietly count if `tag' == 1 & `pm' >= .5
        local k = r(N)
    }
    if "`point'" == "" local a_r_ne = rbeta(`k' + $A0, `n' - `k' + $A0)
    else {
        quietly summarize arop [aw=wt] if g_strict == 1 & no_other_earner == 1
        local a_r_ne = r(mean)
    }
    * the gap of that cell is a mean of a continuous variable: bootstrap as usual
    quietly summarize gap [aw=wt] if g_strict == 1 & no_other_earner == 1
    local g_r_ne = r(mean)
    restore

    * --- apply to the fixed administrative counts -----------------------------
    local dh = 0
    local dg = 0
    local dhw = 0     // change in extra poor if ALL exits to work were caused by the reform
    local dgw = 0     // same for the gap
    local nw = rowsof(W)
    forvalues i = 1/`nw' {
        local atrisk = W[`i',1]     // lost minus work and sickness (theta = 0)
        local LL     = W[`i',2]
        local REF    = W[`i',3]
        local NTH    = W[`i',4]
        local s_at   = W[`i',5]     // no other earner among the people at risk
        local s_ll   = W[`i',6]     // ... among the leefloon recipients
        local s_re   = W[`i',7]     // ... among the refused and no destination

        * each group gets the two cells mixed by its OWN composition
        local a_cf = `s_at'*`a_c_ne'  + (1-`s_at')*`a_c_oe'
        local g_cf = `s_at'*`g_c_ne'  + (1-`s_at')*`g_c_oe'
        local a_ll = `s_ll'*`a_ll_ne' + (1-`s_ll')*`a_ll_oe'
        local g_ll = `s_ll'*`g_ll_ne' + (1-`s_ll')*`g_ll_oe'
        local a_r  = `s_re'*`a_r_ne'  + (1-`s_re')*`a_r_oe'
        local g_r  = `s_re'*`g_r_ne'  + (1-`s_re')*`g_r_oe'

        local dh = `dh' + (`LL'*`a_ll' + (`REF'+`NTH')*`a_r') - `atrisk'*`a_cf'
        local dg = `dg' + (`LL'*`g_ll' + (`REF'+`NTH')*`g_r') - `atrisk'*`g_cf'

        * lower variant (v2.4): the people who went to work have their own
        * household composition (s_exit). Without the reform they would have
        * kept their benefit (counterfactual cells); with it they work
        * (transition-to-work cells). Work lowers poverty, so this term is
        * negative and the variant lies below the main estimate.
        local WRK   = W[`i',9]
        local s_ex  = W[`i',10]
        local a_xcf = `s_ex'*`a_c_ne' + (1-`s_ex')*`a_c_oe'
        local g_xcf = `s_ex'*`g_c_ne' + (1-`s_ex')*`g_c_oe'
        local a_w   = `s_ex'*`a_w_ne' + (1-`s_ex')*`a_w_oe'
        local g_w   = `s_ex'*`g_w_ne' + (1-`s_ex')*`g_w_oe'
        local dhw = `dhw' + `WRK'*(`a_w' - `a_xcf')
        local dgw = `dgw' + `WRK'*(`g_w' - `g_xcf')
    }
    return scalar extra_poor = `dh'
    return scalar extra_gap  = `dg'
    * the variant: main estimate plus theta times the work term
    return scalar extra_poor_vdab = `dh' + $THW*`dhw'
    return scalar extra_gap_vdab  = `dg' + $THW*`dgw'
    return scalar r_ne       = `a_r_ne'
    return scalar r_oe       = `a_r_oe'
    return scalar n_ne       = `n'
    return scalar k_ne       = `k'
end

* --- point estimate on the full sample: must equal the workbook -------------
uirep, point
display _n as text "POINT ESTIMATE (full sample): extra poor " as result %9.0f r(extra_poor) ///
    as text ", extra gap " as result %9.0f r(extra_gap) ///
    as text "   (workbook 2 Dec 2026: 14,283 and 10,014; 4-decimal rounding there)"
display as text "LOWER VARIANT (theta work = $THW):  extra poor " as result %9.0f r(extra_poor_vdab) ///
    as text ", extra gap " as result %9.0f r(extra_gap_vdab) ///
    as text "   (workbook Scenarios, VDAB matched: 13,081 and 9,773)"

display _n "{hline 70}" _n "BOOTSTRAP OF THE HEADLINE: spec $SPEC, prior $PRIOR (a = $A0) on $JEFFN, $REPS replicates" _n "{hline 70}"

simulate extra_poor = r(extra_poor) extra_gap = r(extra_gap) ///
         extra_poor_vdab = r(extra_poor_vdab) extra_gap_vdab = r(extra_gap_vdab) ///
         r_ne = r(r_ne) r_oe = r(r_oe) n_ne = r(n_ne) k_ne = r(k_ne), ///
         reps($REPS) seed($SEED): uirep

gen double extra_eur_m = extra_gap * $THR / 1e6   // kept for the workbook; not used in the note
* extra gap as percentage points of FGT1 of the affected group
gen double gap_pp      = 100 * extra_gap      / $NATRISK
gen double gap_pp_vdab = 100 * extra_gap_vdab / $NATRISK
summarize, detail

* summary table: median and the 95% percentile interval (2.5th-97.5th)
tempname R
postfile `R' str8 spec str8 jeffn str8 prior str6 version str12 stat double median p2_5 p97_5 ///
    using "output/bootstrap_${SPEC}_${JEFFN}_${PRIOR}.dta", replace
foreach v in extra_poor extra_gap extra_eur_m gap_pp extra_poor_vdab extra_gap_vdab gap_pp_vdab r_ne n_ne {
    quietly centile `v', centile(2.5 50 97.5)
    post `R' ("$SPEC") ("$JEFFN") ("$PRIOR") ("v2.4") ("`v'") (r(c_2)) (r(c_1)) (r(c_3))
    display as text %-12s "`v'" "  median " as result %10.2f r(c_2) ///
        as text "   95% interval [" as result %10.2f r(c_1) as text ", " ///
        as result %10.2f r(c_3) as text "]"
}
postclose `R'
use "output/bootstrap_${SPEC}_${JEFFN}_${PRIOR}.dta", clear
export delimited using "output/bootstrap_${SPEC}_${JEFFN}_${PRIOR}.csv", replace
erase "output/bootstrap_${SPEC}_${JEFFN}_${PRIOR}.dta"

log close
