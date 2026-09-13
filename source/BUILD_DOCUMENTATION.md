# Building the model documentation

The editable source is `Integrated_Food_Grocery_Delivery_Model_Documentation.tex` in this directory. It contains the complete document, native TikZ diagrams, historical review findings, 39-test evidence index, and 28-row traceability matrix. No extracted PDF images or generated include files are required to build it.

The Manhattan edition dated 13 September 2026 preserves sections 1.1–1.22, the three agent diagrams, interaction matrix, visualization, Python/CLI interfaces, exports and review appendices. It updates the engine, tests and illustrative runs for Manhattan matching/billing and four-direction movement guided by squared Euclidean distance. Export-recovery probes from 8 September remain explicitly historical; those defects are outside this change.

## Prerequisites

Use Tectonic 0.17.0 (used for this edition), or a TeX Live/TinyTeX distribution with pdfLaTeX and these packages:

- `fontenc`, `lmodern`, `geometry`
- `amsmath`, `amssymb`, `array`, `longtable`, `booktabs`
- `graphicx`, `pdflscape`, `tikz` (PGF), `hyperref`

Landscape pages use `pdflscape`, supporting both pdfLaTeX and Tectonic's XeTeX engine. Shell escape, external diagram renderers and bibliography processors are not needed. Tectonic downloads its required resources on the first build; cache them for later offline builds.

## Compile to a staging directory

From the project root in PowerShell:

```powershell
$docBuildDir = 'tmp/pdfs/documentation_build'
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
$docBuildDir = 'tmp/pdfs/documentation_build'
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
       tmp/pdfs/documentation_build/Integrated_Food_Grocery_Delivery_Model_Documentation.pdf `
       tmp/pdfs/documentation_build/page
   ```

2. Check equations, diagram arrow direction, table wrapping, page transitions, footer numbering, code examples and references. Confirm section 1.1–1.22 and Appendix A–C remain complete.
3. If model code has changed, update the review matrix, tests, runtime versions and source hashes; do not reuse the current pass claim for a different code snapshot.
4. Preserve the previous PDF before replacing the file in `source`. The original input is preserved at `backup/Integrated_Food_Grocery_Delivery_Model_Documentation.pre_review_20260908.pdf`; the immediate pre-Manhattan PDF is preserved at `backup/Integrated_Food_Grocery_Delivery_Model_Documentation.pre_manhattan_20260913.pdf`. Neither backup may be overwritten by later builds.

After successful QA:

```powershell
Copy-Item -LiteralPath `
    'tmp/pdfs/documentation_build/Integrated_Food_Grocery_Delivery_Model_Documentation.pdf' `
    -Destination 'source/Integrated_Food_Grocery_Delivery_Model_Documentation.pdf'
```

Rebuilding changes PDF bytes and therefore the SHA-256 stored in metadata for newly constructed models. Existing simulation exports retain their original hash. A rebuild alone does not imply a mechanism change; this edition also changes the distance baseline. Schema 2 describes the unchanged export structure; distance policies and the PDF hash distinguish old and new model runs. Byte-identical PDF builds are not claimed.

## Review validation

```powershell
conda activate abms
python -B -m unittest discover -s tests -p "test_simulation*.py" -q
```

Validation result: **39 passed** (32 engine, 7 headless visualizer). Actual environment: Python 3.14.7, Mesa 3.5.1, NumPy 2.5.2, pandas 3.0.5, Matplotlib 3.11.1 in `abms`, matching the declared stack. No simulation dependency upgrade was performed. The older mismatch in Appendix A.3 is historical.

One-day runs for integration probabilities 0, 0.5 and 1, seed 42, each produced 300 orders and 1440 KPI records and passed status, movement and financial reconciliation. Completed/cancelled/active counts were respectively 104/189/7, 85/206/9 and 71/219/10. These are reproducibility checks, not multi-run performance estimates.

Two historical fault-injection probes reproduced the export issues documented in Appendix A on 8 September: a write failure leaves a nonempty destination that blocks retry, and a close-time export failure is not retried by a later close callback. These probes were not rerun for this change; no production fix is included.

Final PDF acceptance requires a clean compilation, resolved references, inspection of every rendered page, source/test/input hash checks, preserved backups, and a fresh model export recording the final PDF hash without advancing simulation time.

Final QA on 13 September 2026: **23 pages inspected** after rendering at 115 dpi;
no LaTeX warnings, unresolved references, missing glyphs or out-of-page text.
All 39 test locations and current source/test/input hashes were checked against
the document. Both PDF backups were verified. After publishing the final PDF,
the actual/billed-leg export test passed for food-only and integrated orders,
including schema 2, movement policies and the exact final PDF hash.
