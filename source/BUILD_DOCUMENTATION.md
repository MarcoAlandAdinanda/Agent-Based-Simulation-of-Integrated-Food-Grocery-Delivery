# Building the model documentation

The editable source is `Integrated_Food_Grocery_Delivery_Model_Documentation.tex` in this directory. It contains the complete document, native TikZ diagrams, review findings, 36-test evidence index, and 28-row traceability matrix. No extracted PDF images or generated include files are required to build it.

The review edition preserves sections 1.1–1.22, the three agent diagrams and the interaction matrix, then adds visualization, Python/CLI interfaces, export definitions and review appendices. It describes the scripts as reviewed on 8 September 2026; the scripts, project tests, requirements and simulation results were not edited.

## Prerequisites

Use a TeX Live/TinyTeX distribution with pdfLaTeX and these packages:

- `fontenc`, `lmodern`, `geometry`
- `amsmath`, `amssymb`, `array`, `longtable`, `booktabs`
- `graphicx`, `lscape`, `tikz` (PGF), `hyperref`

All were available in the local TinyTeX installation used for this edition. Landscape pages use `lscape` with pdfTeX's page rotation attribute; `pdflscape`, shell escape, external diagram renderers and bibliography processors are not needed.

## Compile to a staging directory

From the project root in PowerShell:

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

Recompile if the log still requests another pass. The PDF should have resolved references and no overfull boxes, missing glyphs or compilation warnings. The numbered algorithm has edition-local line numbers; old engine docstrings mentioning Algorithm 1 lines 101–150 refer to the previous PDF. Appendix C contains current Python line references.

## Validate before replacing the published PDF

1. Read the generated PDF and render every page for visual inspection. With Poppler:

   ```powershell
   pdftoppm -r 115 -png `
       tmp/pdfs/documentation_build/Integrated_Food_Grocery_Delivery_Model_Documentation.pdf `
       tmp/pdfs/documentation_build/page
   ```

2. Check equations, diagram arrow direction, table wrapping, page transitions, footer numbering, code examples and references. Confirm section 1.1–1.22 and Appendix A–C remain complete.
3. If model code has changed, update the review matrix, tests, runtime versions and source hashes; do not reuse the current pass claim for a different code snapshot.
4. Preserve the previous PDF before replacing the file in `source`. The original input to this review is already preserved at `backup/Integrated_Food_Grocery_Delivery_Model_Documentation.pre_review_20260908.pdf` and must not be overwritten by later builds.

After successful QA:

```powershell
Copy-Item -LiteralPath `
    'tmp/pdfs/documentation_build/Integrated_Food_Grocery_Delivery_Model_Documentation.pdf' `
    -Destination 'source/Integrated_Food_Grocery_Delivery_Model_Documentation.pdf'
```

Rebuilding changes PDF bytes and therefore the SHA-256 stored in metadata for newly constructed models. Existing simulation exports retain their original hash. This is expected and does not mean simulation mechanisms changed. Byte-identical PDF builds are not claimed.

## Review validation

```powershell
conda activate food-grocery-integration
python -B -m unittest discover -s tests -p "test_simulation*.py" -q
```

Review result: **36 passed** (29 engine, 7 headless visualizer). Actual environment: Python 3.11.15, Mesa 3.3.1, NumPy 2.4.6, pandas 3.0.5, Matplotlib 3.11.1. The declared Mesa/NumPy pins and README Python version differ; Appendix A.3 records that limitation. No dependency upgrade was performed.

Two temporary fault-injection probes reproduced the export issues documented in Appendix A: a write failure leaves a nonempty destination that blocks retry, and a close-time export failure is not retried by a later close callback. These findings are documented recommendations; no production fix is included.

Final artifact QA: 23 pages inspected as rendered PNGs; zero LaTeX warnings, unresolved references or out-of-page text characters. Source/test/input hashes and the original-PDF backup were verified. A new model's seven-file partial export correctly records the updated PDF hash without advancing simulation time.
