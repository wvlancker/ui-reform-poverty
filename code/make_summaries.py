"""Build the three one-page policy summaries (NL, FR, EN) as pdf, in the house style of the note.

Run from the repository root:  python code/make_summaries.py

- Texts: docs/beleidssamenvatting-nl.md, -fr.md, -en.md (copies of the tabs of the live
  one-pager doc; first line '# Title', the rest is the summary).
- Style follows code/make_pdf.py (UNIZO report house style): KU Leuven and ReSPOND logos,
  Source Serif 4 for the text, Source Sans 3 for headings, the table and small print.
  One A4 page, no separate title page: logos, label, title and byline form a header block.
- Output: docs/VanLancker-beleidssamenvatting-NL.pdf, -FR.pdf, -EN.pdf.
- Needs: Python (markdown) and Google Chrome for the html -> pdf step.
"""
import re, subprocess, tempfile, shutil
from pathlib import Path
import markdown

ROOT = Path(__file__).resolve().parent.parent
FONTS = ROOT / "assets" / "fonts"
LOGOS = ROOT / "assets" / "logos"
DOCS = ROOT / "docs"
BUILD = Path(tempfile.mkdtemp(prefix="samenvatting_pdf_"))

AUTHOR = "Wim Van Lancker"
WEB = ("www.respond-research.be", "https://www.respond-research.be")

# per language: label above the title, byline (institution and date), the opening word of the
# caveats paragraph (set in small print) and the html language code
LANGS = {
    "NL": dict(md="beleidssamenvatting-nl.md", lang="nl", label="Beleidssamenvatting",
               inst="ReSPOND, KU Leuven", date="December 2026", caveat="Kanttekeningen."),
    "FR": dict(md="beleidssamenvatting-fr.md", lang="fr", label="Résumé politique",
               inst="ReSPOND, KU Leuven", date="Décembre 2026", caveat="Réserves."),
    "EN": dict(md="beleidssamenvatting-en.md", lang="en", label="Policy brief",
               inst="ReSPOND, KU Leuven", date="December 2026", caveat="Caveats."),
}

def face(family, file, weight, style="normal"):
    return (f"@font-face {{ font-family: '{family}'; src: url('{(FONTS / file).as_uri()}'); "
            f"font-weight: {weight}; font-style: {style}; }}\n")

CSS = (face("Source Serif 4", "SourceSerif4-Regular.otf", 400) + face("Source Serif 4", "SourceSerif4-It.otf", 400, "italic")
       + face("Source Serif 4", "SourceSerif4-Semibold.otf", 600) + face("Source Serif 4", "SourceSerif4-SemiboldIt.otf", 600, "italic")
       + face("Source Sans 3", "SourceSans3-Regular.otf", 400) + face("Source Sans 3", "SourceSans3-It.otf", 400, "italic")
       + face("Source Sans 3", "SourceSans3-Semibold.otf", 600)) + """
:root { --inkt: #1b1b19; --inkt2: #55544f; --lijn: #c9c7bf; }
@page { size: A4; margin: 15mm 20mm 14mm 20mm; }
body { font-family: 'Source Serif 4', serif; font-size: 10pt; line-height: 1.42; color: var(--inkt);
       font-variant-numeric: lining-nums; margin: 0; }
b, strong { font-weight: 600; }

/* header block: logos, label, title, byline (the cover of the note, condensed) */
.logos { display: flex; justify-content: space-between; align-items: center; margin-bottom: 9mm; }
.logos img { height: 11mm; }
.label { font-family: 'Source Sans 3'; font-size: 8.5pt; font-weight: 600; letter-spacing: 0.08em;
         text-transform: uppercase; color: var(--inkt2); margin-bottom: 4pt; }
h1 { font-size: 19pt; font-weight: 600; line-height: 1.18; margin: 0 0 6pt 0; text-wrap: balance; }
.byline { font-family: 'Source Sans 3'; font-size: 9.5pt; color: var(--inkt2); padding-bottom: 8pt;
          border-bottom: 0.6pt solid var(--lijn); margin-bottom: 10pt; }

/* running text */
p { margin: 0 0 6.5pt 0; text-align: justify; hyphens: auto; }
p.lead { font-size: 11.5pt; line-height: 1.35; text-align: left; margin-bottom: 8pt; }
h2 { font-family: 'Source Sans 3'; font-size: 12.5pt; font-weight: 600; margin: 10pt 0 5pt 0; break-after: avoid; }
ol { margin: 0 0 6.5pt 0; padding-left: 15pt; } li { margin-bottom: 3.5pt; } li p { margin: 0; }
a { color: #1f4e8c; text-decoration: none; hyphens: none; }

/* table: rules above and below the header and under the table, no inner lines */
table { border-collapse: collapse; width: 100%; font-family: 'Source Sans 3'; font-size: 9.5pt; line-height: 1.3;
        margin: 4pt 0 6pt 0; border-bottom: 0.8pt solid var(--inkt); }
th { font-weight: 600; text-align: left; border-top: 0.8pt solid var(--inkt); border-bottom: 0.5pt solid var(--inkt); padding: 3pt 5pt; }
td { padding: 2.5pt 5pt; }
td[style*="right"], th[style*="right"] { text-align: right; white-space: nowrap; }

/* caveats and sources: small sans print, as the notes in the report */
p.small { font-family: 'Source Sans 3'; font-size: 8.5pt; line-height: 1.4; color: var(--inkt2); text-align: left;
          border-top: 0.6pt solid var(--lijn); padding-top: 6pt; margin-top: 8pt; }
p.small b, p.small strong { color: var(--inkt); }
p.small a { color: var(--inkt2); text-decoration: underline; text-decoration-thickness: 0.4pt; }
"""

for code, c in LANGS.items():
    src = (DOCS / c["md"]).read_text(encoding="utf-8")
    m = re.match(r"# (.+?)\n\n", src)
    title, body_md = m.group(1).strip(), src[m.end():]
    body = markdown.markdown(body_md, extensions=["tables", "sane_lists"])
    # French thousands separators and '54 %': keep the number together on one line
    body = re.sub(r"(\d) (?=\d{3}\b)", "\\1\u202f", body)
    body = re.sub(r"(\d) %", "\\1\u202f%", body)
    # the opening sentence (a paragraph that is bold throughout) becomes the lead
    body = re.sub(r"<p><strong>([^<]*)</strong></p>", r'<p class="lead"><strong>\1</strong></p>', body, count=1)
    # the caveats paragraph goes in small print
    body = body.replace(f"<p><strong>{c['caveat']}</strong>", f'<p class="small"><strong>{c["caveat"]}</strong>')
    header = (f'<div class="logos"><img src="{(LOGOS / "kuleuven.png").as_uri()}"/>'
              f'<img src="{(LOGOS / "respond.png").as_uri()}"/></div>'
              f'<div class="label">{c["label"]}</div><h1>{title}</h1>'
              f'<div class="byline">{AUTHOR} · {c["inst"]} · {c["date"]} · '
              f'<a href="{WEB[1]}" style="color:inherit">{WEB[0]}</a></div>')
    html = BUILD / f"samenvatting_{code}.html"
    html.write_text(f'<!DOCTYPE html><html lang="{c["lang"]}"><head><meta charset="utf-8"><title>{title}</title>'
                    f'<style>{CSS}</style></head><body>{header}{body}</body></html>', encoding="utf-8")
    pdf = DOCS / f"VanLancker-beleidssamenvatting-{code}.pdf"
    subprocess.run(["google-chrome", "--headless=new", "--no-sandbox", "--disable-gpu", "--no-pdf-header-footer",
                    "--allow-file-access-from-files", f"--print-to-pdf={pdf}", html.as_uri()], check=True, capture_output=True)
    print("ok:", pdf)
shutil.rmtree(BUILD, ignore_errors=True)
