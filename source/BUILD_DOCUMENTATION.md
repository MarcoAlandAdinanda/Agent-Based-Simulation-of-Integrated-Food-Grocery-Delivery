# Building the model documentation

The editable source is `Integrated_Food_Grocery_Delivery_Model_Documentation.tex` in this directory. It contains the complete document, native TikZ diagrams, historical review findings, 39-test evidence index, and 28-row traceability matrix. No extracted PDF images or generated include files are required to build it.

The current-code edition documents the main paired 2 x 2 experiment. Its factors
are service configuration (`food_only`, `food_grocery`) and Order priority
(`nearest`, `oldest`). The 13 and 17 September validation notes and the older
F1-F6 full-factorial design are explicitly historical.

The controller is `src/simulation_experiments.py`. It runs four cells per
replication: food-only/nearest, food-only/oldest, food-grocery/nearest and
food-grocery/oldest. Store selection is fixed at `nearest_restaurant`, pickup is
fixed grocery-first, and the added-travel limit is disabled. Separate OFAT
context sensitivity requires only the selected Order priority. Historical
54-cell and F1-F6 results retain their original definitions and are not
relabelled. Rebuild the PDF after this source change; editing the TeX source
alone does not update the existing PDF.

Current experiment output uses productivity (17 time/finance/quality indicators)
and emissions (one total_emission_g_co2 column for the entire fleet and run). DOE exports 23 columns;
sensitivity exports 27. See `note/experiment_kpi_groups.md` for definitions,
instantaneous handover, shared search/matching time and the fuel-cost
proxy Rp200 per movement (Rp400/km). Store outcomes are null in food-only runs. Total emission counts all actual fleet movements, including unfinished
trips, times 30 grams CO2. Waiting and idling emissions are excluded. Historical sections keep their original metric definitions.

The PDF is compiled from the complete English LaTeX source with Tectonic 0.17.0, retaining the article layout, Latin Modern typography, mathematical notation, tables and native TikZ diagrams. The previous edition is preserved as `backup/Integrated_Food_Grocery_Delivery_Model_Documentation.pre_f1_f6_20261013.pdf`; the earlier fallback remains at `backup/Integrated_Food_Grocery_Delivery_Model_Documentation.pre_factorial_20260918.pdf`.

The historical 17 September fallback can still be reproduced with `source/build_paired_revision_fallback.py`; it is not the build path for the current document. That script reads the pre-paired backup and writes to `tmp/pdfs/documentation_build`. The current native build is staged separately under `tmp/pdfs/factorial_build` before visual inspection and publication.

## Prerequisites

Use Tectonic 0.17.0 (used for this edition), or a TeX Live/TinyTeX distribution with pdfLaTeX and these packages:

- `fontenc`, `lmodern`, `geometry`
- `amsmath`, `amssymb`, `array`, `longtable`, `booktabs`
- `graphicx`, `pdflscape`, `tikz` (PGF), `hyperref`

Landscape pages use `pdflscape`, supporting both pdfLaTeX and Tectonic's XeTeX engine. Shell escape, external diagram renderers and bibliography processors are not needed. Tectonic downloads its required resources on the first build; cache them for later offline builds.

## Compile to a staging directory

From the project root in PowerShell:

```powershell
$docBuildDir = 'tmp/pdfs/factorial_build'
New-Item -ItemType Directory -Force -Path $docBuildDir | Out-Null
$env:TECTONIC_CACHE_DIR = Join-Path (Get-Location) 'tmp/tools/tectonic-cache'
$docFontConfig = Join-Path (Get-Location) 'tmp/tools/fonts.conf'
New-Item -ItemType Directory -Force -Path tmp/tools | Out-Null
'<?xml version="1.0"?><fontconfig></fontconfig>' | Set-Content -LiteralPath $docFontConfig -Encoding utf8
$env:FONTCONFIG_FILE = $docFontConfig
& tmp/tools/tectonic/tectonic.exe --untrusted --keep-logs --keep-intermediates `
    --outdir $docBuildDir source/Integrated_Food_Grocery_Delivery_Model_Documentation.tex
if ($LASTEXITCODE -ne 0) { throw 'Tectonic compilation failed' }
```

The portable executable used here is from the official Tectonic 0.17.0 Windows
release ([Windows download](https://github.com/tectonic-typesetting/tectonic/releases/download/tectonic%400.17.0/tectonic-0.17.0-x86_64-pc-windows-msvc.zip)); extract it to `tmp/tools/tectonic` if absent. It is a local build dependency, not a simulation dependency. The minimal Fontconfig file lets Tectonic use the document's bundled Latin Modern fonts without a missing-system-config diagnostic. Build resources and rendered QA pages are ignored by Git. Alternatively,
with pdfLaTeX installed:

```powershell
$docBuildDir = 'tmp/pdfs/factorial_build'
New-Item -ItemType Directory -Force -Path $docBuildDir | Out-Null
foreach ($docPass in 1..2) {
    pdflatex -interaction=nonstopmode -halt-on-error -file-line-error `
        -output-directory=$docBuildDir `
        source/Integrated_Food_Grocery_Delivery_Model_Documentation.tex
    if ($LASTEXITCODE -ne 0) { throw "LaTeX compilation failed on pass $docPass" }
}
```

Recompile if the log still requests another pass. The PDF should have resolved references and no overfull boxes, missing glyphs or compilation warnings. The numbered algorithm has edition-local line numbers. Engine docstrings refer to Algorithm 1 without obsolete line numbers; Appendix C contains current Python line references.

## Validate before replacing the published PDF

1. Read the generated PDF and render every page for visual inspection. With Poppler:

   ```powershell
   pdftoppm -r 115 -png `
       tmp/pdfs/factorial_build/Integrated_Food_Grocery_Delivery_Model_Documentation.pdf `
       tmp/pdfs/factorial_build/page
   ```

2. Check equations, diagram arrow direction, table wrapping, page transitions, footer numbering, code examples and references. Confirm section 1.1–1.22 and Appendix A–C remain complete.
3. If model code has changed, update the review matrix, tests, runtime versions and source hashes; do not reuse the current pass claim for a different code snapshot.
4. Preserve the previous PDF before replacing the file in `source`. The original input is preserved at `backup/Integrated_Food_Grocery_Delivery_Model_Documentation.pre_review_20260908.pdf`; the immediate pre-Manhattan PDF is preserved at `backup/Integrated_Food_Grocery_Delivery_Model_Documentation.pre_manhattan_20260913.pdf`. Neither backup may be overwritten by later builds.

After successful QA:

```powershell
Copy-Item -LiteralPath `
    'tmp/pdfs/factorial_build/Integrated_Food_Grocery_Delivery_Model_Documentation.pdf' `
    -Destination 'source/Integrated_Food_Grocery_Delivery_Model_Documentation.pdf'
```

Rebuilding changes PDF bytes and therefore the SHA-256 stored in metadata for newly constructed models. Existing simulation exports retain their original hash. This edition changes the delivery-tariff and payout mechanism and advances engine metadata to standalone schema 3 / paired-scenario schema 4. Distance policies, financial parameters and the PDF hash distinguish old and new model runs. Byte-identical PDF builds are not claimed.

## Historical validation (27 September 2026)

The previous controller suite passed **50 tests** in the available project environment,
with the dependency versions recorded below. It covered the earlier probability,
Store-count and Store-selection grid. Its results do not validate the current
service-configuration DOE.

The recorded validation stack was Python 3.12.14, Mesa 3.5.1, NumPy 2.5.2,
SciPy 1.18.1, pandas 3.0.5 and Matplotlib 3.11.1.

The September native LaTeX build had no compilation warnings, unresolved references or
overfull boxes. Its pages were rendered with PDFium and inspected, including
full-size checks of the then-current experiment tables, equations and TikZ flowchart.
The pre-factorial PDF is preserved separately; historical backups are unchanged.
After publication, a two-replication experiment at 24 daily orders and two
Drivers produced four complete seven-file exports. Their row counts, population
metadata, scenario and code hashes, and final specification-PDF hash were checked.

## Historical review validation (13 and 17 September 2026)

```powershell
conda activate abms
python -B -m unittest discover -s tests -p "test_simulation*.py" -q
```

Validation result: **39 passed** (32 engine, 7 headless visualizer). Actual environment: Python 3.14.7, Mesa 3.5.1, NumPy 2.5.2, pandas 3.0.5, Matplotlib 3.11.1 in `abms`, matching the declared stack. No simulation dependency upgrade was performed. The older mismatch in Appendix A.3 is historical.

One-day runs for integration probabilities 0, 0.5 and 1, seed 42, each produced 300 orders and 1440 KPI records and passed status, movement and financial reconciliation. Completed/cancelled/active counts were respectively 104/189/7, 85/206/9 and 71/219/10. These are reproducibility checks, not multi-run performance estimates.

Two historical fault-injection probes reproduced the export issues documented in Appendix A on 8 September: a write failure leaves a nonempty destination that blocks retry, and a close-time export failure is not retried by a later close callback. These probes were not rerun for this change; no production fix is included.

For a future native-LaTeX build, acceptance requires a clean compilation, resolved references, inspection of every rendered page, source/test/input hash checks, preserved backups, and a fresh model export recording the final PDF hash without advancing simulation time.

Final QA on 13 September 2026: **23 pages inspected** after rendering at 115 dpi;
no LaTeX warnings, unresolved references, missing glyphs or out-of-page text.
All 39 test locations and current source/test/input hashes were checked against
the document. Both PDF backups were verified. After publishing the final PDF,
the actual/billed-leg export test passed for food-only and integrated orders,
including the current schema versions, movement policies and the exact final PDF hash.

The 17 September paired experiment suite passed **42 tests** in `abms` (the earlier 39 plus three controller tests). A two-replication, three-probability smoke experiment produced six full engine exports, paired results and scenario files. The revised published PDF has 27 A4 pages: one front notice, the 23-page preserved baseline, and three revision pages. All pages were rendered for layout review; the four new pages were inspected at 120 dpi. The native LaTeX source has not been compiled on this host because of the Windows Application Control block.
