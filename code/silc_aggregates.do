*! silc_aggregates.do  -- v1.10, 4 Dec 2026
*!   v1.7: two additions after a review of the note (4 Dec 2026). Nothing that
*!         existed changes: the old columns and cells are computed as before.
*!         (a) HOUSEHOLD MEMBERS. Poverty is measured on household income, so when
*!             someone who loses a benefit falls below the line, the partner and
*!             children fall with them. The shift-share counted only the people who
*!             lost a benefit. New columns per cell (weighted means):
*!               hh_n        household size (all members, children included)
*!               hh_poor     household size x poor: persons in poverty in the
*!                           household, per person in the cell
*!               hh_poor_adj the same, divided by the number of cell members in that
*!                           household, so a couple where both are in the cell is
*!                           not counted twice
*!               hh_gap      household size x gap: poverty gap in person-equivalents
*!                           for the whole household
*!               kids_poor   children under 18 x poor
*!         (b) DURATION. The waves differ both in household composition and in
*!             length of unemployment, and the shift-share lets only the first
*!             matter. New cells: the counterfactual cells (ltu_ub_ne / _oe) split
*!             by age (<40, 40-54, 55+), age being the best proxy for duration in
*!             SILC. Flat rates by age within a household type support the reading
*!             in the note; a strong age gradient means part of the wave pattern is
*!             duration, not household composition.
*!         (c) DURATION FROM THE PANEL. BE-SILC follows people for up to four
*!             years, so for anyone also observed in the previous survey year we
*!             know whether they were long-term unemployed then too. New cells,
*!             all within 'long-term unemployed, still on benefit' (ltu_ub):
*!               dur_long    long-term unemployed this year AND the year before
*!                           (so at least about two years)
*!               dur_short   long-term unemployed this year, NOT the year before
*!                           (a recent spell)
*!             each also split by other earner (_ne / _oe). People not observed
*!             the year before are in neither cell. SILC cannot tell 20 years
*!             from 3: this separates 'two years or more' from 'shorter' only.
*!   v1.8 (4 Dec 2026): CHECK of (c) against PL200, years spent in paid work.
*!             x_notwork = years since age 18 NOT spent in paid work (age - 18 -
*!             pl200), a proxy for how long someone has been out of work. New
*!             columns per cell (weighted means): m_pl200, m_notwork and p_nw8
*!             (share with 8 or more years not worked: the RVA threshold between
*!             wave 2 and wave 3). If dur_long has clearly more years not worked
*!             than dur_short, the two duration measures agree. New cells: the
*!             counterfactual cells split by x_notwork >= 8 (nw8p) or < 8 (nw8m).
*!   v1.9 (4 Dec 2026): CHECK of the person ids across survey years. The panel
*!             cells (dur_*), the clustering of the standard errors and the
*!             bootstrap all assume that pid identifies the same person in every
*!             wave. For every row linked to the previous survey year: is the
*!             person one year older, and of the same sex? Written to
*!             output/silc_pid_check.csv (shares only).
*!   v1.10 (4 Dec 2026): household columns with couples counted once, and the
*!             number of children for everyone in the cell (not only the poor):
*!               hh_n_adj      household size / cell members in that household
*!               m_nkids       children under 18 in the household
*!               m_nkids_adj   the same / cell members in that household
*!               kids_poor_adj children x poor / cell members in that household
*!             Why: the extra poor are people who were NOT poor without the
*!             reform, so the household weighting needs the household size and
*!             children of the NON-poor in a cell: (all - poor) / (1 - AROP).
*!   v1.6: calendar code for health-related inability to work is 8 in every
*!         wave (was 7 from 2021 on, which is 'retired'): affects trans_sick only.
*!   v1.5: leefloon cell split by other earner. The workbook priced every
*!         leefloon recipient at one rate (socass, 53%), while the households
*!         that land on a leefloon are mostly households WITHOUT another earner,
*!         whose counterfactual rate is already 69%. One pooled rate then makes
*!         the move to a leefloon look like a fall in poverty. New cells:
*!           socass_ne / socass_oe  = social assistance in the household,
*!                                    split by other earner (as for ltu_ub)
*!           socass_u, _u_ne, _u_oe = the same, restricted to people who were
*!                                    themselves unemployed >= 6 of 12 months:
*!                                    closer to ex-unemployed on a leefloon
*!                                    (people, not children or pensioners in
*!                                    a social-assistance household)
*!   v1.4: transition cells for the destination-specific poverty rates:
*!         trans_work  = unemployed in January AND working in December of the
*!                       income year, >= 6 months unemployed and >= 3 months
*!                       employed: someone who found work after a long spell of
*!                       unemployment, with the partial-year income that goes
*!                       with it. Split by other earner (_ne/_oe), and a
*!                       variant without any unemployment benefit (_nb), the
*!                       closest to a job finder after the benefit has ended.
*!         trans_sick  = the same for unemployment -> unable to work for
*!                       health reasons (check only; the workbook prices
*!                       sickness at the counterfactual rate, see RIZIV rule).
*!         Laplace (uniform-prior) intervals added next to Jeffreys:
*!         Beta(k+1, n-k+1), columns la_l_pers / la_u_pers.
*!   v1.3: negative equivalised incomes set to zero on reading (standard FGT
*!         convention), for every indicator; the separate gap check is gone
*!   v1.1: recurrence per person instead of per row
*!   v1.2: rows without pid or (positive) weight are counted per wave and dropped
*!         on reading; nrows in silc_waves.csv is the count AFTER that drop
*! From BE-SILC microdata to AGGREGATED poverty figures for the shift-share.
*!
*! WHAT THIS DOES
*!   1. Reads each BE-SILC wave from a folder OUTSIDE the repo and harmonises it
*!      (the variable names changed in 2021: pl031 became pl032).
*!   2. Pools the waves for three specifications:
*!        base     = SILC 2023-2025 (income years 2022-2024), reproduces Oct 2026
*!        all      = SILC 2019-2025 (income years 2018-2024)
*!        nocovid  = 'all' without SILC 2021-2022 (income years 2020-2021)
*!   3. Per group and per specification: number of rows, number of UNIQUE persons,
*!      poverty risk (AROP), poverty gap (FGT1), <50% and <40% of the median,
*!      with standard errors clustered on the person (BE-SILC is a rotating panel).
*!   4. Boundary-safe Jeffreys intervals for the small cells, computed twice:
*!      on rows (as in October) and on unique persons (the honest n).
*!   5. Writes ONLY aggregates to the repo (output/silc_cells.csv,
*!      output/silc_waves.csv). Pooled microdata, the unsuppressed cells and
*!      the log (which shows every cell) stay in the SILC folder.
*!
*! WHAT IT REPLACES
*!   The rate part of silc_pool_and_rates.do. Definitions are identical, so the
*!   'base' specification must reproduce the October figures (check in section 4).
*!   The interaction model and coherence check stay in silc_pool_and_rates.do.
*!
*! Stata 19. Run the whole file; nothing else needs to be open.

version 19
clear all
set more off
set varabbrev off          // never let Stata guess an abbreviated variable name

*=================================== 0. SETTINGS: EDIT THESE ==================
global REPO     "C:/Users/u0116193/Projects/ui-reform-poverty"
global SILC     "C:\Users\u0116193\Data\BE-SILC"   // microdata folder, OUTSIDE the repo
global STEM     "BE-SILC"          // file names: ${SILC}/${STEM}<year>.dta
global WT       "rb050"            // personal cross-sectional weight
global SUPPRESS 1                  // 1 = blank estimates of small cells in the CSV export
global MINN     5                  // 'small' = fewer unique persons than this.
                                   // Set both to what your data contract requires.

* The three specifications and the survey years (SILC waves) each one pools.
local SPECS        base all nocovid
local W_base       2023 2024 2025
local W_all        2019 2020 2021 2022 2023 2024 2025
local W_nocovid    2019 2020 2023 2024 2025
*==============================================================================

cd "$REPO"
capture mkdir output
local today = string(date(c(current_date), "DMY"), "%tdCCYY-NN-DD")
capture log close
* The log lists every cell, small ones included, so it stays with the microdata.
log using "$SILC/silc_aggregates_`today'.log", replace text

* every survey year used by any specification, read once
local YEARS : list W_base | W_all
local YEARS : list YEARS | W_nocovid
local YEARS : list sort YEARS
display as text "Waves to read: `YEARS'"

* The 12 monthly activity variables of the income reference year. Written out
* in full on purpose: the hyphen range pl211a-pl211l selects by DATASET ORDER
* and sweeps in the _f flag variables (the October gotcha).
local CAL pl211a pl211b pl211c pl211d pl211e pl211f pl211g pl211h pl211i pl211j pl211k pl211l

* one row per wave with its diagnostics, exported at the end
tempname PW
postfile `PW' int year double median threshold long nrows long strict_rows ///
    long nopid_nowt long neg_income str12 incvar str8 statvar using "output/silc_waves.dta", replace

*=============================== 1. HARMONISE EACH WAVE =======================
foreach y of local YEARS {

    capture confirm file "$SILC/${STEM}`y'.dta"
    if _rc {
        display as error "File not found: $SILC/${STEM}`y'.dta"
        display as error "Put the wave there, or drop `y' from the specifications in section 0."
        exit 601
    }
    use "$SILC/${STEM}`y'.dta", clear
    display as text _n "{hline 70}" _n "Wave `y': " _N " rows" _n "{hline 70}"

    * --- 1a. variables every wave must have --------------------------------
    foreach v in pid hid $WT py090g hy060g `CAL' {
        capture confirm variable `v', exact
        if _rc {
            display as error "Wave `y': variable `v' not found. Check the codebook of this wave."
            exit 111
        }
    }

    * work experience: pl016 from 2021 (1 never, 2 occasional, 3 regular);
    * before 2021 only pl015 'ever worked' (1 yes, 2 no). With pl015 the
    * 'occasional work' category cannot be told apart, so ltu_never (1 or 2)
    * equals ltu_never1 (1) in those waves. Noted in the log.
    capture confirm variable pl016, exact
    if _rc {
        capture confirm variable pl015, exact
        if _rc {
            display as error "Wave `y': neither pl016 nor pl015 found."
            exit 111
        }
        gen byte pl016 = cond(pl015 == 2, 1, cond(pl015 == 1, 3, .))
        display as result "Wave `y': NOTE, pl016 built from pl015 (no 'occasional work' category)."
    }

    * --- 1b. equivalised disposable income ---------------------------------
    * 2023-2025 used eq_inc20. If a wave lacks it, fall back on the EU-SILC
    * variable hx090. Mixing the two changes the income concept across waves:
    * the log and output/silc_waves.csv say which one each wave used.
    capture confirm variable eq_inc20, exact
    if !_rc {
        local INC eq_inc20
    }
    else {
        capture confirm variable hx090, exact
        if _rc {
            display as error "Wave `y': neither eq_inc20 nor hx090 found."
            exit 111
        }
        local INC hx090
        display as result "Wave `y': NOTE, eq_inc20 absent, using hx090 instead."
    }
    gen double eqinc = `INC'
    * STANDARD: a negative income (mostly a self-employment loss) counts as zero.
    * This does not change who is below the line, so headcounts are unaffected,
    * but it caps every individual poverty gap at 100%.
    quietly count if eqinc < 0
    local nneg = r(N)
    quietly replace eqinc = 0 if eqinc < 0
    display as text "Wave `y': " as result `nneg' as text " negative incomes set to zero."

    * --- 1c. current activity status: pl032 from 2021, pl031 before --------
    * pl032 (8 categories): 1 employed, 2 unemployed, 4 unable to work (health)
    * pl031 (11 categories): 1-4 employed, 5 unemployed, 8 permanently disabled
    capture confirm variable pl032, exact
    if !_rc {
        local STAT pl032
        gen byte g_employed   = (pl032 == 1)
        gen byte g_unemployed = (pl032 == 2)
        gen byte g_sickdisab  = (pl032 == 4)
    }
    else {
        capture confirm variable pl031, exact
        if _rc {
            display as error "Wave `y': neither pl032 nor pl031 found."
            exit 111
        }
        local STAT pl031
        gen byte g_employed   = inrange(pl031, 1, 4)
        gen byte g_unemployed = (pl031 == 5)
        gen byte g_sickdisab  = (pl031 == 8)
    }
    display as text "Wave `y': income = `INC', status = `STAT'"

    * --- 1d. months unemployed in the income reference year ----------------
    * The calendar uses the 11-category coding, where 5 = unemployed. If the
    * highest code is below 9 the wave uses another coding and 5 would mean
    * something else: stop rather than produce a wrong cell silently.
    quietly summarize pl211a
    if r(max) < 9 {
        display as error "Wave `y': pl211a has max code " r(max) ". Expected the 11-category"
        display as error "coding (5 = unemployed). Check the codebook before continuing."
        exit 459
    }
    egen byte m_unemp = anycount(`CAL'), values(5)
    * months employed: codes 1-4 (employee or self-employed, full- or
    * part-time) in both calendar codings
    egen byte m_emp   = anycount(`CAL'), values(1 2 3 4)
    * months unable to work for health reasons: code 8 in every wave.
    * The calendar (pl211a-l) kept the 11-category coding after 2021; only the
    * CURRENT status moved from pl031 to pl032 (where disability is code 4).
    * Checked: GESIS documentation of BE-SILC 2024, pl211a code 8 = 'Unable to
    * work due to long-standing health problems'. (v1.4-v1.5 wrongly used 7 from
    * 2021 on, which in the 11-category coding is 'retired'.) Only trans_sick, a
    * check cell, depends on this.
    local DIS = 8
    egen byte m_dis   = anycount(`CAL'), values(`DIS')
    display as text "Wave `y': calendar code for 'unable to work (health)' taken as `DIS'"
    egen byte m_valid = rownonmiss(`CAL')
    quietly summarize m_valid
    if r(max) > 12 {
        display as error "Wave `y': m_valid max = " r(max) ", the calendar varlist is wrong."
        exit 459
    }
    gen byte has_ub = (py090g > 0 & !missing(py090g))

    * --- 1e. the groups (identical definitions to silc_pool_and_rates.do) --
    gen byte g_ltu        = (m_unemp >= 10 & m_valid == 12)   // primary: 10 of 12 months
    gen byte g_ltu12      = (m_unemp == 12 & m_valid == 12)   // strict variant
    gen byte g_ltu_never  = g_ltu & inlist(pl016, 1, 2)       // never or occasional work
    gen byte g_ltu_never1 = g_ltu & (pl016 == 1)              // never employed only
    gen byte g_socass     = (hy060g > 0 & !missing(hy060g))   // social assistance in the year
    * v1.5: the same, for people who were themselves (mostly) unemployed. hy060g
    * is a HOUSEHOLD amount, so g_socass also contains children and pensioners
    * living in a household with social assistance; this variant does not.
    gen byte g_socass_u   = g_socass & m_unemp >= 6 & m_valid == 12
    gen byte g_strict     = g_ltu   & !has_ub                 // long-term unemployed, NO benefit
    gen byte g_strict12   = g_ltu12 & !has_ub
    gen byte g_relaxed    = g_unemployed & !has_ub            // comparison only
    gen byte g_ltu_ub     = g_ltu & has_ub                    // the counterfactual: still on benefit
    * v1.4 transition cells: unemployment -> work (or sickness) WITHIN the year.
    * January unemployed and December working fixes the order (a job loser,
    * working first and unemployed later, is excluded).
    gen byte g_trans_work = (pl211a == 5 & inrange(pl211l, 1, 4) & ///
                             m_unemp >= 6 & m_emp >= 3 & m_valid == 12)
    gen byte g_trans_work_nb = g_trans_work & !has_ub
    gen byte g_trans_sick = (pl211a == 5 & pl211l == `DIS' & ///
                             m_unemp >= 3 & m_dis >= 3 & m_valid == 12)

    * --- 1f. household position: is there another earner? -----------------
    * Own income = the personal income components that exist in this wave.
    local OWN
    foreach v in py010g py050g py090g py100g py110g py120g py130g py140g {
        capture confirm variable `v', exact
        if !_rc local OWN `OWN' `v'
        else    display as result "Wave `y': NOTE, `v' absent, left out of own income."
    }
    egen double own_inc = rowtotal(`OWN')
    gen byte _e = (own_inc > 0 & !missing(own_inc))
    bysort hid: egen int _ne = total(_e)
    gen int other_earners = _ne - _e
    capture confirm variable hhsize, exact
    if _rc {
        * needs the full household roster (r-file) to be correct
        bysort hid: gen int hhsize = _N
        display as result "Wave `y': NOTE, hhsize absent, computed as persons per hid."
    }
    gen byte hhpos = cond(hhsize == 1, 1, cond(other_earners > 0, 2, 3))
    label define HHPOS 1 "alleenwonend" 2 "samenwonend" 3 "gezinshoofd", replace
    label values hhpos HHPOS
    gen byte no_other_earner = inlist(hhpos, 1, 3)

    * --- 1f-bis (v1.7). age, household size and children ---------------------
    * New variables get an x_ prefix (x_age, x_hhn, x_nkids): the microdata can
    * already hold a variable called age, with its own definition.
    * Age: rx010 (age at the end of the income reference period) if present,
    * else rx020 (age at interview), else from the year of birth rb080.
    capture confirm variable rx010, exact
    if !_rc {
        gen int x_age = rx010
        local AGEVAR rx010
    }
    else {
        capture confirm variable rx020, exact
        if !_rc {
            gen int x_age = rx020
            local AGEVAR rx020
        }
        else {
            capture confirm variable rb080, exact
            if !_rc {
                * age at the end of the income year, which is the survey year minus one
                gen int x_age = (`y' - 1) - rb080
                local AGEVAR "rb080 (year of birth)"
            }
            else {
                gen int x_age = .
                local AGEVAR "none found: age cells will be empty"
            }
        }
    }
    display as text "Wave `y': age taken from `AGEVAR'"

    * v1.9: sex (rb090 in the register file, pb150 in the personal file)
    capture confirm variable rb090, exact
    if !_rc {
        gen byte x_sex = rb090
    }
    else {
        capture confirm variable pb150, exact
        if !_rc {
            gen byte x_sex = pb150
        }
        else {
            gen byte x_sex = .
            display as result "Wave `y': NOTE, no sex variable (rb090 / pb150) found."
        }
    }

    * Household size: hx040 (from the household file) counts every member,
    * children included. Without it, hhsize = rows per hid, which is only right
    * if this file holds every household member (check the log line below).
    capture confirm variable hx040, exact
    if !_rc {
        gen int x_hhn = hx040
        local HHVAR hx040
    }
    else {
        gen int x_hhn = hhsize
        local HHVAR "rows per hid (no hx040)"
    }
    * children under 18 living in the household (counted on this file's rows)
    bysort hid: egen int x_nkids = total(x_age < 18 & !missing(x_age))
    quietly summarize x_hhn
    local m_hhn = r(mean)
    quietly count if x_age < 18 & !missing(x_age)
    display as text "Wave `y': household size from `HHVAR', mean " as result %4.2f `m_hhn' ///
        as text "; rows aged under 18: " as result r(N) ///
        as text " (if 0, children are not in this file and x_nkids is meaningless)"

    * v1.8: years in paid work (pl200) and years since 18 NOT in paid work
    capture confirm variable pl200, exact
    if !_rc {
        gen int x_pl200 = pl200
    }
    else {
        gen int x_pl200 = .
    }
    * negative codes (if any) mean 'not applicable / missing' in some releases
    quietly replace x_pl200 = . if x_pl200 < 0
    gen int x_notwork = max(0, (x_age - 18) - x_pl200) if !missing(x_age) & !missing(x_pl200)
    quietly count if !missing(x_pl200) & x_age >= 16 & !missing(x_age)
    display as text "Wave `y': pl200 present for " as result r(N) as text " persons aged 16+" ///
        as text " (0 = not in this wave)"

    * --- 1g. poverty against THIS wave's own threshold ---------------------
    * One threshold across income years would push the earliest years under
    * the line for purely nominal reasons. So: threshold per wave, pool after.
    gen double wt = $WT
    * Rows without a person id or without a (positive) weight carry no data for
    * this analysis: they drop out of every weighted estimate and only inflate
    * the unweighted row counts. Count them (silc_waves.csv, nopid_nowt) and drop.
    quietly count if missing(pid) | missing(wt) | wt == 0
    local nmiss = r(N)
    drop if missing(pid) | missing(wt) | wt == 0
    display as text "Wave `y': dropped " as result `nmiss' as text " rows without pid or weight."
    _pctile eqinc [aw=wt], p(50)
    local med = r(r1)
    gen byte   arop   = (eqinc < .60*`med') if !missing(eqinc)
    gen byte   deep50 = (eqinc < .50*`med') if !missing(eqinc)
    gen byte   deep40 = (eqinc < .40*`med') if !missing(eqinc)
    gen double gap    = max(0, (.60*`med' - eqinc)/(.60*`med')) if !missing(eqinc)

    gen int wave = `y'
    quietly count if g_strict == 1
    local nstrict = r(N)
    post `PW' (`y') (`med') (.60*`med') (_N) (`nstrict') (`nmiss') (`nneg') ("`INC'") ("`STAT'")
    display as text "Wave `y': median " as result %8.0f `med' as text ", threshold " ///
        as result %8.0f .60*`med' as text ", strict cell rows = " as result `nstrict'

    keep pid hid wave wt eqinc arop deep50 deep40 gap m_unemp m_emp m_dis has_ub ///
         other_earners hhpos no_other_earner pl016 x_age x_sex x_hhn x_nkids x_pl200 x_notwork g_*
    tempfile h`y'
    save `h`y''
}
postclose `PW'

* --- 1h (v1.7). last year's status of the same person, from the panel --------
* One row per person and survey year with g_ltu; the survey year is shifted by
* one so that it merges onto the NEXT year's row of the same person.
clear
foreach y of local YEARS {
    append using `h`y'', keep(pid wave g_ltu x_age x_sex)
}
quietly drop if missing(pid)
quietly duplicates drop pid wave, force
rename g_ltu prev_ltu
rename x_age prev_age            // v1.9: for the id check
rename x_sex prev_sex
quietly replace wave = wave + 1
tempfile prev
save `prev'

*=============================== 2. CELLS TO ESTIMATE =========================
* name and condition of every cell. The two-cell structure (no other earner vs
* other earner present) is what the workbook uses; the three positions are kept
* to show where the two cells come from.
local CELLS all employed unemployed sickdisab ltu ltu12 ltu_never ltu_never1 ///
            socass socass_ne socass_oe socass_u socass_u_ne socass_u_oe ///
            strict strict12 relaxed ltu_ub ///
            strict_ne strict_oe ltu_ub_ne ltu_ub_oe ///
            strict_alleen strict_samen strict_gezin ///
            trans_work trans_work_ne trans_work_oe trans_work_nb trans_sick ///
            ltu_ub_ne_u40 ltu_ub_ne_4054 ltu_ub_ne_55p ///
            ltu_ub_oe_u40 ltu_ub_oe_4054 ltu_ub_oe_55p ///
            dur_long dur_short dur_long_ne dur_long_oe dur_short_ne dur_short_oe ///
            nw8p nw8m nw8p_ne nw8p_oe nw8m_ne nw8m_oe
local c_all           "1"
local c_employed      "g_employed == 1"
local c_unemployed    "g_unemployed == 1"
local c_sickdisab     "g_sickdisab == 1"
local c_ltu           "g_ltu == 1"
local c_ltu12         "g_ltu12 == 1"
local c_ltu_never     "g_ltu_never == 1"
local c_ltu_never1    "g_ltu_never1 == 1"
local c_socass        "g_socass == 1"
local c_socass_ne     "g_socass == 1 & no_other_earner == 1"
local c_socass_oe     "g_socass == 1 & no_other_earner == 0"
local c_socass_u      "g_socass_u == 1"
local c_socass_u_ne   "g_socass_u == 1 & no_other_earner == 1"
local c_socass_u_oe   "g_socass_u == 1 & no_other_earner == 0"
local c_strict        "g_strict == 1"
local c_strict12      "g_strict12 == 1"
local c_relaxed       "g_relaxed == 1"
local c_ltu_ub        "g_ltu_ub == 1"
local c_strict_ne     "g_strict == 1 & no_other_earner == 1"
local c_strict_oe     "g_strict == 1 & no_other_earner == 0"
local c_ltu_ub_ne     "g_ltu_ub == 1 & no_other_earner == 1"
local c_ltu_ub_oe     "g_ltu_ub == 1 & no_other_earner == 0"
local c_strict_alleen "g_strict == 1 & hhpos == 1"
local c_strict_samen  "g_strict == 1 & hhpos == 2"
local c_strict_gezin  "g_strict == 1 & hhpos == 3"
local c_trans_work    "g_trans_work == 1"
local c_trans_work_ne "g_trans_work == 1 & no_other_earner == 1"
local c_trans_work_oe "g_trans_work == 1 & no_other_earner == 0"
local c_trans_work_nb "g_trans_work_nb == 1"
local c_trans_sick    "g_trans_sick == 1"
* v1.7: counterfactual cells by age, the proxy for unemployment duration
local c_ltu_ub_ne_u40  "g_ltu_ub == 1 & no_other_earner == 1 & x_age < 40"
local c_ltu_ub_ne_4054 "g_ltu_ub == 1 & no_other_earner == 1 & inrange(x_age, 40, 54)"
local c_ltu_ub_ne_55p  "g_ltu_ub == 1 & no_other_earner == 1 & x_age >= 55 & !missing(x_age)"
local c_ltu_ub_oe_u40  "g_ltu_ub == 1 & no_other_earner == 0 & x_age < 40"
local c_ltu_ub_oe_4054 "g_ltu_ub == 1 & no_other_earner == 0 & inrange(x_age, 40, 54)"
local c_ltu_ub_oe_55p  "g_ltu_ub == 1 & no_other_earner == 0 & x_age >= 55 & !missing(x_age)"
* v1.7: counterfactual cells by observed duration (panel): prev_ltu is missing
* for anyone not observed in the previous survey year, so they drop out of both
local c_dur_long      "g_ltu_ub == 1 & prev_ltu == 1"
local c_dur_short     "g_ltu_ub == 1 & prev_ltu == 0"
local c_dur_long_ne   "g_ltu_ub == 1 & prev_ltu == 1 & no_other_earner == 1"
local c_dur_long_oe   "g_ltu_ub == 1 & prev_ltu == 1 & no_other_earner == 0"
local c_dur_short_ne  "g_ltu_ub == 1 & prev_ltu == 0 & no_other_earner == 1"
local c_dur_short_oe  "g_ltu_ub == 1 & prev_ltu == 0 & no_other_earner == 0"
* v1.8: counterfactual cells by years since 18 not in paid work (from pl200)
local c_nw8p          "g_ltu_ub == 1 & x_notwork >= 8 & !missing(x_notwork)"
local c_nw8m          "g_ltu_ub == 1 & x_notwork < 8"
local c_nw8p_ne       "g_ltu_ub == 1 & x_notwork >= 8 & !missing(x_notwork) & no_other_earner == 1"
local c_nw8p_oe       "g_ltu_ub == 1 & x_notwork >= 8 & !missing(x_notwork) & no_other_earner == 0"
local c_nw8m_ne       "g_ltu_ub == 1 & x_notwork < 8 & no_other_earner == 1"
local c_nw8m_oe       "g_ltu_ub == 1 & x_notwork < 8 & no_other_earner == 0"

* full (unsuppressed) results stay outside the repo
tempname P
postfile `P' str8 spec str14 cell long nrows long npers double sumw ///
    long krows long kpers double arop arop_se gap gap_se deep50 deep40 ///
    jl_rows ju_rows jl_pers ju_pers la_l_pers la_u_pers ///
    hh_n hh_poor hh_poor_adj hh_gap kids_poor hh_n_adj m_nkids m_nkids_adj kids_poor_adj ///
    m_pl200 m_notwork p_nw8 byte small ///
    using "$SILC/silc_cells_full.dta", replace

*=============================== 3. POOL AND ESTIMATE PER SPECIFICATION =======
* v1.9: one row per specification with the person-id check
tempname PCK
postfile `PCK' str8 spec long linked double age_plus1 age_0to2 same_sex ///
    using "output/silc_pid_check.dta", replace
foreach s of local SPECS {

    local WAVES `W_`s''
    local K : word count `WAVES'
    display as text _n "{hline 70}" _n "SPECIFICATION `s': waves `WAVES'" _n "{hline 70}"

    clear
    local first 1
    foreach y of local WAVES {
        if `first' use `h`y'', clear
        else       append using `h`y''
        local first 0
    }
    * K stacked waves would represent K times the population: divide the weights
    replace wt = wt/`K'
    save "$SILC/silc_pooled_`s'.dta", replace      // for bootstrap_cells.do

    * v1.7: last year's status (unchanged pooled file above, so the bootstrap is unaffected)
    quietly merge m:1 pid wave using `prev', keep(master match) nogenerate
    quietly count if g_ltu_ub == 1 & !missing(prev_ltu)
    display as text "long-term unemployed on benefit, also observed the year before: " ///
        as result r(N) as text " rows"

    * v1.9: is a linked person the same person? Expected: one year older (0 to 2
    * allowed, since the age variable can be age at interview) and the same sex.
    quietly count if !missing(prev_ltu)
    local nlink = r(N)
    local a1 = .
    local a02 = .
    local ss = .
    if `nlink' > 0 {
        capture drop _dage
        gen double _dage = x_age - prev_age if !missing(prev_ltu)
        quietly count if _dage == 1
        local a1 = r(N) / `nlink'
        quietly count if inrange(_dage, 0, 2)
        local a02 = r(N) / `nlink'
        quietly count if !missing(prev_ltu) & !missing(x_sex) & !missing(prev_sex)
        local nsex = r(N)
        quietly count if !missing(prev_ltu) & !missing(x_sex) & x_sex == prev_sex
        if `nsex' > 0 local ss = r(N) / `nsex'
        drop _dage
    }
    post `PCK' ("`s'") (`nlink') (`a1') (`a02') (`ss')
    display as text "id check `s': " as result `nlink' as text " rows linked to the year before; " ///
        as text "age +1: " as result %5.1f 100*`a1' as text "%, age +0 to +2: " ///
        as result %5.1f 100*`a02' as text "%, same sex: " as result %5.1f 100*`ss' as text "%"

    * How often do the same people recur? 1.00 = never, and then clustering on
    * pid does nothing and the standard errors are a lower bound.
    * (v1.0 averaged over rows, which overstates it: 2.33 in base, against
    * about 1.97 per person.)
    preserve
        quietly keep if !missing(pid)
        keep pid wave
        quietly duplicates drop
        bysort pid: gen n = _N
        egen byte t = tag(pid)
        quietly summarize n if t
        display as text "mean waves per person = " as result %4.2f r(mean) ///
            as text "  (" as result r(N) as text " persons)"
    restore

    svyset pid [pweight=wt], singleunit(centered)

    foreach c of local CELLS {
        capture drop _s
        gen byte _s = (`c_`c'')

        * counts: rows, unique persons, weighted population
        quietly count if _s
        local nrows = r(N)
        capture drop _tag
        egen byte _tag = tag(pid) if _s
        quietly count if _tag == 1
        local npers = r(N)
        quietly summarize wt if _s
        local sumw = cond(r(N) > 0, r(sum), .)
        quietly count if _s & arop == 1
        local krows = r(N)

        * persons: someone poor in at least half of his or her rows in this
        * cell counts as poor (identical to krows whenever a cell is all-poor
        * or all-non-poor, which is the case that matters here)
        local kpers = .
        if `npers' > 0 {
            preserve
                quietly keep if _s & !missing(arop)
                quietly collapse (mean) arop, by(pid)
                quietly count if arop >= .5
                local kpers = r(N)
            restore
        }

        * survey estimates, clustered on the person
        foreach m in arop arop_se gap gap_se deep50 deep40 {
            local `m' = .
        }
        if `npers' >= 2 {
            capture quietly svy, subpop(_s): mean arop gap deep50 deep40
            if !_rc {
                local arop    = _b[arop]
                local arop_se = _se[arop]
                local gap     = _b[gap]
                local gap_se  = _se[gap]
                local deep50  = _b[deep50]
                local deep40  = _b[deep40]
            }
        }

        * Jeffreys interval for the poverty risk: Beta(k+.5, n-k+.5), defined
        * at the boundary (k = 0 or k = n) where a logit interval is not.
        foreach m in jl_rows ju_rows jl_pers ju_pers {
            local `m' = .
        }
        if `nrows' > 0 {
            local jl_rows = cond(`krows' == 0, 0, invibeta(`krows'+.5, `nrows'-`krows'+.5, .025))
            local ju_rows = cond(`krows' == `nrows', 1, invibeta(`krows'+.5, `nrows'-`krows'+.5, .975))
        }
        if `npers' > 0 {
            local jl_pers = cond(`kpers' == 0, 0, invibeta(`kpers'+.5, `npers'-`kpers'+.5, .025))
            local ju_pers = cond(`kpers' == `npers', 1, invibeta(`kpers'+.5, `npers'-`kpers'+.5, .975))
        }

        * Laplace (uniform prior): Beta(k+1, n-k+1); no boundary special case
        * needed. Used in the note and in bootstrap_cells.do since v2.2.
        local la_l_pers = .
        local la_u_pers = .
        if `npers' > 0 {
            local la_l_pers = invibeta(`kpers'+1, `npers'-`kpers'+1, .025)
            local la_u_pers = invibeta(`kpers'+1, `npers'-`kpers'+1, .975)
        }

        * v1.7: household members. Weighted means over the persons in the cell.
        * Poverty is a household attribute, so 'household size x poor' is the
        * number of people in poverty in that person's household.
        foreach m in hh_n hh_poor hh_poor_adj hh_gap kids_poor hh_n_adj m_nkids m_nkids_adj kids_poor_adj {
            local `m' = .
        }
        if `nrows' > 0 {
            capture drop _naff _hp _hpa _hg _kp
            * cell members in the same household and wave (a couple where both
            * are long-term unemployed would otherwise be counted twice)
            bysort wave hid: egen int _naff = total(_s)
            gen double _hp  = x_hhn * arop          if _s
            gen double _hpa = x_hhn / _naff * arop  if _s
            gen double _hg  = x_hhn * gap           if _s
            gen double _kp  = x_nkids * arop        if _s
            quietly summarize x_hhn [aw=wt] if _s
            local hh_n = r(mean)
            quietly summarize _hp [aw=wt]
            local hh_poor = r(mean)
            quietly summarize _hpa [aw=wt]
            local hh_poor_adj = r(mean)
            quietly summarize _hg [aw=wt]
            local hh_gap = r(mean)
            quietly summarize _kp [aw=wt]
            local kids_poor = r(mean)
            * v1.10: couples once, and children of everyone in the cell
            gen double _hna = x_hhn / _naff            if _s
            gen double _ka  = x_nkids / _naff          if _s
            gen double _kpa = x_nkids / _naff * arop   if _s
            quietly summarize _hna [aw=wt]
            local hh_n_adj = r(mean)
            quietly summarize x_nkids [aw=wt] if _s
            local m_nkids = r(mean)
            quietly summarize _ka [aw=wt]
            local m_nkids_adj = r(mean)
            quietly summarize _kpa [aw=wt]
            local kids_poor_adj = r(mean)
            drop _naff _hp _hpa _hg _kp _hna _ka _kpa
        }

        * v1.8: work history of the people in the cell (weighted means)
        foreach m in m_pl200 m_notwork p_nw8 {
            local `m' = .
        }
        if `nrows' > 0 {
            quietly summarize x_pl200 [aw=wt] if _s
            if r(N) > 0 local m_pl200 = r(mean)
            quietly summarize x_notwork [aw=wt] if _s
            if r(N) > 0 local m_notwork = r(mean)
            capture drop _nw8
            gen byte _nw8 = (x_notwork >= 8) if _s & !missing(x_notwork)
            quietly summarize _nw8 [aw=wt]
            if r(N) > 0 local p_nw8 = r(mean)
            drop _nw8
        }

        local small = (`npers' < $MINN)
        post `P' ("`s'") ("`c'") (`nrows') (`npers') (`sumw') (`krows') (`kpers') ///
            (`arop') (`arop_se') (`gap') (`gap_se') (`deep50') (`deep40') ///
            (`jl_rows') (`ju_rows') (`jl_pers') (`ju_pers') (`la_l_pers') (`la_u_pers') ///
            (`hh_n') (`hh_poor') (`hh_poor_adj') (`hh_gap') (`kids_poor') ///
            (`hh_n_adj') (`m_nkids') (`m_nkids_adj') (`kids_poor_adj') ///
            (`m_pl200') (`m_notwork') (`p_nw8') (`small')

        display as text %-14s "`c'" " rows " as result %6.0f `nrows' ///
            as text "  persons " as result %6.0f `npers' ///
            as text "  AROP " as result %5.1f 100*`arop' ///
            as text "  gap " as result %5.1f 100*`gap' ///
            as text "  hh size " as result %4.2f `hh_n' ///
            as text "  poor in hh " as result %4.2f `hh_poor'
    }
    drop _s _tag
}
postclose `P'
postclose `PCK'

*=============================== 4. EXPORT AND CHECKS =========================
use "$SILC/silc_cells_full.dta", clear

display _n "{hline 70}" _n "KEY CELLS ACROSS SPECIFICATIONS" _n "{hline 70}"
list spec cell nrows npers krows kpers arop gap jl_rows jl_pers ///
    if inlist(cell, "strict_ne", "strict_oe", "ltu_ub_ne", "ltu_ub_oe", "employed", "sickdisab") | ///
       strpos(cell, "trans_") | strpos(cell, "socass"), ///
    sepby(cell) noobs abbreviate(10)

* v1.7: household members of the key cells, and the age split
display _n "{hline 70}" _n "HOUSEHOLD MEMBERS (per person in the cell)" _n "{hline 70}"
list spec cell npers arop hh_n hh_poor hh_poor_adj hh_gap kids_poor ///
    if spec == "base" & (inlist(cell, "strict_ne", "strict_oe", "ltu_ub_ne", "ltu_ub_oe") | ///
       inlist(cell, "socass_ne", "socass_oe", "trans_work_ne", "trans_work_oe")), ///
    noobs abbreviate(12)
display _n "{hline 70}" _n "AGE SPLIT OF THE COUNTERFACTUAL CELLS (proxy for duration)" _n "{hline 70}"
list spec cell npers arop arop_se gap if strpos(cell, "ltu_ub_") & (strpos(cell, "_u40") | ///
    strpos(cell, "_4054") | strpos(cell, "_55p")), sepby(spec) noobs abbreviate(14)
display _n "{hline 70}" _n "DURATION FROM THE PANEL (on benefit: >= 2 years vs shorter)" _n "{hline 70}"
list spec cell npers arop arop_se gap if strpos(cell, "dur_"), sepby(spec) noobs abbreviate(14)
display _n "{hline 70}" _n "CHECK: DO THE TWO DURATION MEASURES AGREE? (v1.8)" _n "{hline 70}"
list spec cell npers m_pl200 m_notwork p_nw8 arop if strpos(cell, "dur_") | ///
    strpos(cell, "nw8") | inlist(cell, "ltu_ub_ne", "ltu_ub_oe"), sepby(spec) noobs abbreviate(14)

* REPRODUCTION CHECK: the base specification must give the October headcounts
* (poverty GAPS differ from October since v1.3: negative incomes are now zero)
* (strict cell 77 rows; no other earner 15 of 15; AROP socass 0.530,
* employed 0.048, sickdisab 0.180; r other earner 0.362). If it does not, the
* input files or definitions differ from October: stop and find out why.
quietly summarize nrows if spec == "base" & cell == "strict"
display _n as text "base: strict cell rows = " as result r(mean) as text "   (October: 77)"
quietly summarize krows if spec == "base" & cell == "strict_ne"
local k = r(mean)
quietly summarize nrows if spec == "base" & cell == "strict_ne"
display as text "base: no other earner, " as result `k' as text " of " as result r(mean) ///
    as text " poor   (October: 15 of 15)"

* export: estimates of small cells blanked if SUPPRESS = 1
if $SUPPRESS {
    foreach v in krows kpers arop arop_se gap gap_se deep50 deep40 jl_rows ju_rows jl_pers ju_pers la_l_pers la_u_pers ///
                 hh_n hh_poor hh_poor_adj hh_gap kids_poor hh_n_adj m_nkids m_nkids_adj kids_poor_adj ///
                 m_pl200 m_notwork p_nw8 {
        quietly replace `v' = . if small == 1
    }
}
export delimited using "output/silc_cells.csv", replace
use "output/silc_waves.dta", clear
export delimited using "output/silc_waves.csv", replace
erase "output/silc_waves.dta"
use "output/silc_pid_check.dta", clear
list, noobs
export delimited using "output/silc_pid_check.csv", replace
erase "output/silc_pid_check.dta"

display _n as text "Written: output/silc_cells.csv and output/silc_waves.csv (aggregates only)."
display as text "Pooled microdata and unsuppressed cells: $SILC"
log close
