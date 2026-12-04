"""Build docs/VanLancker-nota-armoede-impact.pdf from the markdown note.

Run from the repository root:  python code/make_pdf.py

- The note itself is docs/nota-armoede-impact.md (the master copy).
- Title page and colofon follow the house style of the UNIZO report (Van Lancker et al., 2026,
  "Hoe solidair is de sociale zekerheid voor zelfstandigen?"): KU Leuven and ReSPOND logos,
  Source Serif 4 for the text, Source Sans 3 for headings, tables and notes.
- The chart (Figuur 1) and the formulas are drawn as images; the formulas are read from the
  ```latex blocks of the note, so the pdf always shows what the markdown says.
- Build files (images, html) go to a temporary folder; only the pdf lands in docs/.
- Needs: Python (markdown, matplotlib) and Google Chrome for the html -> pdf step.
"""
import re, subprocess, tempfile, datetime
from pathlib import Path
import markdown
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib import font_manager

ROOT = Path(__file__).resolve().parent.parent      # repository root
FONTS = ROOT / "assets" / "fonts"                   # Source Serif 4 and Source Sans 3 (SIL Open Font License)
LOGOS = ROOT / "assets" / "logos"                   # kuleuven.png and respond.png, as in the UNIZO report
MD = ROOT / "docs" / "nota-armoede-impact.md"
PDF = ROOT / "docs" / "VanLancker-nota-armoede-impact.pdf"
BUILD = Path(tempfile.mkdtemp(prefix="nota_pdf_"))  # throwaway folder for images and html

# ---------------- title page and colofon: edit here ----------------
LABEL = "Beleidsnota"
SUBTITLE = None          # optional italic line under the title, e.g. "Een raming op basis van ..."
AUTHORS = ["Wim Van Lancker"]
INSTITUTION = ["Research group on Social, Political and Population Change (ReSPOND)", "KU Leuven"]
WEB = ("www.respond-research.be", "https://www.respond-research.be")
CONTACT = "Wim Van Lancker, wim.vanlancker@kuleuven.be"
VERSION = "4 december 2026"     # date of this version: colofon 'Versie', cover month and year
MONTHS = ["januari", "februari", "maart", "april", "mei", "juni", "juli", "augustus",
          "september", "oktober", "november", "december"]

# ---------------- read the note: title from its first line ----------------
# The date of this version is set by hand (VERSION, above). An old-style byline under the title
# ('2 december 2026 · Wim Van Lancker') is still recognised and then takes precedence.
src = MD.read_text(encoding="utf-8")
m = re.match(r"# (.+?)\n\n", src)                      # '# Titel'
TITLE = m.group(1).strip()
body_md = src[m.end():]
b = re.match(r"(\d{1,2} \w+ \d{4}) ·[^\n]*\n\n", body_md)   # optional byline 'datum · auteur'
if b:
    VERSION = b.group(1)
    body_md = body_md[b.end():]
day, month, year = VERSION.split()
COVER_DATE = f"{month.capitalize()} {year}"            # 'December 2026', as on the UNIZO cover
body_md = body_md.replace("&#32;", "")                 # stray non-breaking spaces from the editor

# ---------------- fonts for matplotlib (chart and formulas) ----------------
for f in FONTS.glob("*.otf"):
    font_manager.fontManager.addfont(str(f))
plt.rcParams["font.family"] = "Source Sans 3"
plt.rcParams["mathtext.fontset"] = "stix"              # serif maths, close to Source Serif

# ---------------- chart: same design as the live note ----------------
# values from the workbook (ShiftShare tables 2 and 3), unchanged since 2 December 2026
rows = [("Golf 1 · >20 jaar werkloos", 60.3, 75.3, 10.1, 22.3),
        ("Golf 2 · 8-20 jaar werkloos", 58.1, 71.5, 9.8, 19.8),
        ("Golf 3 · <8 jaar werkloos", 52.9, 65.1, 8.9, 16.9),
        ("Golf 4 · 2de periode", 51.9, 66.2, 8.7, 18.8),
        ("Golf 5 · kort beroepsverleden", 45.2, 64.8, 7.6, 22.3),
        ("Einde inschakelingsuitkering", 46.5, 59.0, 7.9, 14.9)]
BLUE, GREY, LINE, TXT, TXT2 = "#2a6fd6", "#b8b8ad", "#e4e4e4", "#1b1b19", "#55544f"
fig = plt.figure(figsize=(7.6, 3.9), dpi=220, facecolor="white")
ax = fig.add_axes([0, 0, 1, 1]); ax.set_xlim(0, 760); ax.set_ylim(0, 390); ax.invert_yaxis(); ax.axis("off")
ax.text(40, 30, "Per golf neemt de armoedekloof sterk toe, het armoederisico stijgt 12 tot 20 procentpunt", fontsize=11.5, color=TXT, va="center")
ax.text(40, 54, "Per golf, hele getroffen groep: zonder hervorming (grijs) en na de hervorming (blauw)", fontsize=9, color=TXT2, va="center")
p1a, p1b, p2a, p2b = 290, 470, 545, 715
x1 = lambda v: p1a + (v - 40) / 40 * (p1b - p1a)       # armoederisico axis, 40% to 80%
x2 = lambda v: p2a + (v - 6) / 18 * (p2b - p2a)        # armoedekloof axis, 6% to 24%
y0, band = 120, 42
ax.text(p1a, y0 - 30, "armoederisico", fontsize=8.5, color=TXT2, va="center")
ax.text(p2a, y0 - 30, "armoedekloof (FGT1)", fontsize=8.5, color=TXT2, va="center")
fmt = lambda v: f"{v:.1f}".replace(".", ",") + "%"
for i, (lab, a0, a1, g0, g1) in enumerate(rows):
    y = y0 + i * band
    ax.text(40, y, lab, fontsize=10, color=TXT, va="center")
    for (f, v0, v1, s0, s1) in [(x1, a0, a1, f"{int(a0 + 0.5)}%", f"{int(a1 + 0.5)}%"), (x2, g0, g1, fmt(g0), fmt(g1))]:
        ax.plot([f(v0), f(v1)], [y, y], color=LINE, lw=2.2, zorder=1, solid_capstyle="round")
        ax.scatter([f(v0)], [y], s=42, color=GREY, alpha=0.6, zorder=2, linewidths=0)   # without reform
        ax.scatter([f(v1)], [y], s=60, color=BLUE, zorder=3, linewidths=0)              # with reform
        ax.text(f(v0) - 10, y, s0, fontsize=9.5, color=TXT2, ha="right", va="center")
        ax.text(f(v1) + 10, y, s1, fontsize=9.5, color=TXT, ha="left", va="center")
fig.savefig(BUILD / "grafiek1.png", dpi=220, facecolor="white"); plt.close(fig)

# ---------------- formulas ----------------
# matplotlib's mathtext has no \text{}, so it becomes \mathrm{}.
FORMULAS = ["$" + re.sub(r"\\text\{", r"\\mathrm{", blk.strip()) + "$"
            for blk in re.findall(r"```latex\n(.*?)\n```", body_md, flags=re.S)]
for n, ftex in enumerate(FORMULAS, 1):
    fig = plt.figure(figsize=(7.2, 0.6), dpi=220)
    fig.text(0.01, 0.5, ftex, fontsize=12.5, va="center", color=TXT)
    fig.savefig(BUILD / f"formule{n}.png", dpi=220, transparent=True); plt.close(fig)

# ---------------- markdown -> html ----------------
md = body_md
a = md.index("**Figuur 1."); b = md.index("Figuur 1 toont")   # the Figuur 1 table becomes the chart
fig_html = (f'<figure><div class="cap"><b>Figuur 1.</b> Armoederisico en armoedekloof per golf, zonder en met hervorming</div>'
            f'<img src="{(BUILD / "grafiek1.png").as_uri()}" style="width:100%"/>'
            '<figcaption>Bron: RVA en POD MI, toestand september 2026; armoedecijfers uit BE-SILC 2023-2025. Eigen berekening. '
            'Extra personen in armoede per golf: 1.132, 4.085, 4.189, 3.368, 221 en 1.288.</figcaption></figure>\n\n')
md = md[:a] + fig_html + md[b:]
_k = iter(range(1, len(FORMULAS) + 1))   # the latex blocks, in document order
md = re.sub(r"```latex\n.*?\n```",
            lambda _: f'<img class="formula" src="{(BUILD / f"formule{next(_k)}.png").as_uri()}"/>', md, flags=re.S)
body = markdown.markdown(md, extensions=["tables", "sane_lists"])
# sections that start on a new page (matched on the start of the heading text)
NEW_PAGE = ("6. Beperkingen", "Bijlage")
body = re.sub(r"<h2>(" + "|".join(re.escape(t) for t in NEW_PAGE) + ")", r'<h2 class="newpage">\1', body)
body = body.replace("<p>Bron:", '<p class="src">Bron:').replace("<p><em>Noot bij", '<p class="src"><em>Noot bij')
# table captions ('**Tabel 1. ...**' on its own line) in the sans caption style of the UNIZO report
body = re.sub(r"<p><strong>(Tabel [A-Z]?\d+\.)(.*?)</strong></p>", r'<p class="cap"><b>\1</b>\2</p>', body)

# ---------------- title page and colofon ----------------
br = "<br/>"
cover = f"""
<section class="cover">
  <div class="logos"><img src="{(LOGOS / 'kuleuven.png').as_uri()}"/><img src="{(LOGOS / 'respond.png').as_uri()}"/></div>
  <div class="fill"></div>
  <div class="label">{LABEL}</div>
  <div class="title">{TITLE}</div>
  {f'<div class="subtitle">{SUBTITLE}</div>' if SUBTITLE else ''}
  <div class="authors">{br.join(AUTHORS)}</div>
  <div class="inst">{br.join(INSTITUTION)}<br/><a href="{WEB[1]}">{WEB[0]}</a></div>
  <div class="fill"></div>
  <div class="date">{COVER_DATE}</div>
</section>
<section class="colofon">
  <div class="fill"></div>
  <b class="ink">{TITLE}</b><br/>
  {SUBTITLE + br if SUBTITLE else ''}
  <p>Auteur{'s' if len(AUTHORS) > 1 else ''}: {', '.join(AUTHORS)}<br/>Versie: {VERSION}</p>
  <p>Contact: {CONTACT}</p>
  <p>Alle cijfers, figuren en tabellen in deze nota zijn reproduceerbaar met de werkmap, de scripts en de
  administratieve bronbestanden op GitHub: <a href="https://github.com/wvlancker/ui-reform-poverty">github.com/wvlancker/ui-reform-poverty</a>. De BE-SILC-microdata zelf kunnen niet gedeeld worden.</p>
  <p><b class="ink">Aanbevolen citatie</b><br/>
  {' &amp; '.join(AUTHORS)} ({year}). <i>{TITLE}</i>. {LABEL}. {', '.join(INSTITUTION)}.</p>
</section>
"""

def face(family, file, weight, style="normal"):
    return (f"@font-face {{ font-family: '{family}'; src: url('{(FONTS / file).as_uri()}'); "
            f"font-weight: {weight}; font-style: {style}; }}\n")

css = (face("Source Serif 4", "SourceSerif4-Regular.otf", 400) + face("Source Serif 4", "SourceSerif4-It.otf", 400, "italic")
       + face("Source Serif 4", "SourceSerif4-Semibold.otf", 600) + face("Source Serif 4", "SourceSerif4-SemiboldIt.otf", 600, "italic")
       + face("Source Sans 3", "SourceSans3-Regular.otf", 400) + face("Source Sans 3", "SourceSans3-It.otf", 400, "italic")
       + face("Source Sans 3", "SourceSans3-Semibold.otf", 600)) + """
:root { --inkt: #1b1b19; --inkt2: #55544f; --lijn: #c9c7bf; }
@page { size: A4; margin: 25mm 25mm 24mm 25mm;
        @bottom-right { content: counter(page); font-family: 'Source Sans 3'; font-size: 8pt; color: #55544f; } }
@page cover { margin: 25mm; @bottom-right { content: none; } }
body { font-family: 'Source Serif 4', serif; font-size: 10.5pt; line-height: 1.5; color: var(--inkt);
       font-variant-numeric: lining-nums; }
b, strong { font-weight: 600; }

/* title page: logos on top, title block in the middle, date at the bottom (UNIZO report) */
section.cover { page: cover; height: 244mm; display: flex; flex-direction: column; break-after: page; }
.cover .logos { display: flex; justify-content: space-between; align-items: center; }
.cover .logos img { height: 15mm; }
.cover .fill { flex: 1; }
.cover .label { font-family: 'Source Sans 3'; font-size: 9pt; font-weight: 600; letter-spacing: 0.08em;
                text-transform: uppercase; color: var(--inkt2); margin-bottom: 8pt; }
.cover .title { font-size: 28pt; font-weight: 600; line-height: 1.18; text-wrap: balance; hyphens: manual; }
.cover .subtitle { font-size: 13pt; font-style: italic; color: var(--inkt2); margin-top: 12pt; }
.cover .authors { font-family: 'Source Sans 3'; font-size: 11.5pt; margin-top: 30pt; line-height: 1.4; }
.cover .inst { font-family: 'Source Sans 3'; font-size: 10pt; color: var(--inkt2); margin-top: 22pt; line-height: 1.4; }
.cover .inst a { color: var(--inkt2); }
.cover .date { font-family: 'Source Sans 3'; font-size: 9.5pt; color: var(--inkt2); }

/* colofon: small sans text at the bottom of page 2 */
section.colofon { height: 244mm; display: flex; flex-direction: column; break-after: page;
                  font-family: 'Source Sans 3'; font-size: 8.5pt; line-height: 1.45; color: var(--inkt2); }
.colofon .fill { flex: 1; }
.colofon p { margin: 8pt 0 0 0; text-align: left; }
.colofon .ink { color: var(--inkt); }
.colofon a { color: var(--inkt2); }

/* running text */
h2 { font-family: 'Source Sans 3'; font-size: 15pt; font-weight: 600; margin: 22pt 0 8pt 0; break-after: avoid; }
h2:first-of-type, h2.newpage { margin-top: 0; }
h2.newpage { break-before: page; }
h3 { font-family: 'Source Sans 3'; font-size: 12pt; font-weight: 600; margin: 16pt 0 6pt 0; break-after: avoid; }
p { margin: 0 0 8pt 0; text-align: justify; hyphens: auto; }
ul, ol { margin: 0 0 8pt 0; padding-left: 18pt; } li { margin-bottom: 4pt; }
a { color: #1f4e8c; text-decoration: none; }

/* captions above tables and the figure, notes and sources below (UNIZO report) */
p.cap, figure .cap { font-family: 'Source Sans 3'; font-size: 10pt; text-align: left; margin: 14pt 0 5pt 0; break-after: avoid; }
p.src, figcaption { font-family: 'Source Sans 3'; font-size: 8.5pt; line-height: 1.4; color: var(--inkt2); text-align: left; }
p:has(+ table) { break-after: avoid; }

/* tables: rules above and below the header and under the table, no inner lines */
table { border-collapse: collapse; width: 100%; font-family: 'Source Sans 3'; font-size: 9pt; line-height: 1.3;
        margin: 2pt 0 6pt 0; break-inside: avoid; border-bottom: 0.8pt solid var(--inkt); }
th { font-weight: 600; text-align: left; border-top: 0.8pt solid var(--inkt); border-bottom: 0.5pt solid var(--inkt); padding: 3pt 5pt; vertical-align: bottom; }
td { padding: 2.5pt 5pt; vertical-align: top; }
td[style*="right"], th[style*="right"] { text-align: right; }
td[style*="right"] { white-space: nowrap; }   /* keep numbers and intervals on one line */

/* the kader on the court ruling */
blockquote { margin: 12pt 0; padding: 9pt 13pt; background: #f4f3ef; border-left: 2.5pt solid var(--inkt2); }   /* the kader is long: let it break across pages */
blockquote p { text-align: left; }
blockquote p:last-child { margin-bottom: 0; }

figure { margin: 8pt 0 12pt 0; break-inside: avoid; }
img.formula { height: 34pt; display: block; margin: 6pt 0; }
"""

html = BUILD / "nota.html"
html.write_text(f'<!DOCTYPE html><html lang="nl"><head><meta charset="utf-8"><title>{TITLE}</title>'
                f'<style>{css}</style></head><body>{cover}{body}</body></html>', encoding="utf-8")
subprocess.run(["google-chrome", "--headless=new", "--no-sandbox", "--disable-gpu", "--no-pdf-header-footer",
                "--allow-file-access-from-files", f"--print-to-pdf={PDF}", html.as_uri()], check=True, capture_output=True)
print("ok:", PDF, "| build files in", BUILD)
