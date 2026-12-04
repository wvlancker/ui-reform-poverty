# Poverty impact of the Belgian time limit on unemployment benefits

Since 1 January 2026 Belgium limits unemployment benefits in time. People who had been on a benefit
for a long time lose it in waves between January 2026 and July 2027. This repository estimates how
many of them end up below the poverty line because of it, and how much deeper their poverty becomes.

Author: Wim Van Lancker, KU Leuven (ReSPOND).

## What is here

| Path | Content |
| --- | --- |
| `docs/poverty_impact_UI_time_limit.xlsx` | The calculation workbook, with live formulas and an explanation sheet. Start here. |
| `docs/nota-armoede-impact.md`, `docs/VanLancker-nota-armoede-impact.pdf` | The policy note (Dutch): markdown master and pdf. |
| `code/` | The scripts that turn the sources into the workbook (see below). |
| `sources/` | The administrative source files as downloaded (RVA xls, POD MI xlsx). Reports (RVA monitoring, VDAB, view.brussels) are not included: the Sources sheet links to them. |
| `output/` | Intermediate files: tidy RVA tables, flows per wave, SILC aggregates, bootstrap results. |

## Method in one paragraph

For each wave, the administrative data give the number of people who lost their benefit and where
they went: a leefloon, a refused leefloon, work, a sickness benefit, or no identified destination.
BE-SILC gives the poverty rate and poverty gap in each of those situations, and in the situation the
same people would have been in had they kept their benefit, separately for people with and without
another earner in the household. Multiplying counts by rates and adding up gives the number of poor
with and without the reform; the difference is the effect. This is a decomposition (shift-share),
not a forecast of individual behaviour.

## Reproducing the workbook

Run from the repository root, in this order.

| Step | Script | Reads | Writes |
| --- | --- | --- | --- |
| 1 | `code/parse_rva.py` | `sources/uitreform-*-nl_2026-09.xls` | `output/rva_tidy_*_2026-09.csv` |
| 2 | `code/check_and_compare_rva.py` | `output/rva_tidy_*.csv` | checks only |
| 3 | `code/silc_aggregates.do` (Stata) | BE-SILC microdata, outside the repository | `output/silc_cells.csv`, `output/silc_waves.csv` |
| 4 | `code/build_flows.py` | step 1 output, POD MI Tab 03 and Tab 04 | `output/flows_2026-09.csv` |
| 5 | `code/theta_excess.py` | RVA Tab 4.1.I (typed in the script) | `output/theta_excess.csv` |
| 6 | `code/bootstrap_cells.do` (Stata) | pooled SILC file from step 3 | `output/bootstrap_base_persons_laplace.csv` |
| 7 | `code/build_workbook.py` | outputs of steps 3 to 6 | `docs/poverty_impact_UI_time_limit.xlsx` |
| 8 | `code/make_pdf.py` | `docs/nota-armoede-impact.md` | `docs/VanLancker-nota-armoede-impact.pdf` |

Steps 4 and 7 need only Python (pandas, openpyxl) and the files already in the repository. The
workbook is written with formulas but without cached values: open it in Excel, or recalculate it
with LibreOffice, before reading values with other software.

## Data that are not included

The BE-SILC microdata are licensed by Statbel and cannot be shared. Step 3 runs locally on those
microdata and writes only aggregates, with cells of fewer than five persons suppressed. To rerun
steps 3 and 6, request the microdata from Statbel and set the global `SILC` in the do-files.

The RVA files per wave are at https://www.rva.be/statistieken/hervorming-van-de-werkloosheidsreglementering-cijfers
and the POD MI tables at https://www.mi-is.be/nl/studies-publicaties-statistieken/uitsluiting-van-werkloosheid.
Both sites block automated downloads. The sources sheet of the workbook lists every source, its publisher, the exact file and table, and
where to find it.
