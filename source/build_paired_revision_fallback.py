"""Build a revision insert when the local TeX compiler is blocked by Windows policy."""

from pathlib import Path

from pypdf import PdfReader, PdfWriter
from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import (Flowable, PageBreak, Paragraph, SimpleDocTemplate,
                               Spacer, Table, TableStyle)


ROOT = Path(__file__).resolve().parent.parent
SOURCE = ROOT / "backup" / "Integrated_Food_Grocery_Delivery_Model_Documentation.pre_paired_20260917.pdf"
INSERT = ROOT / "tmp" / "pdfs" / "documentation_build" / "paired_revision_insert.pdf"
OUTPUT = ROOT / "tmp" / "pdfs" / "documentation_build" / "Integrated_Food_Grocery_Delivery_Model_Documentation.pdf"

styles = getSampleStyleSheet()
styles.add(ParagraphStyle(name="DocTitle", fontName="Times-Bold", fontSize=15,
                          leading=18, alignment=TA_CENTER, spaceAfter=5))
styles.add(ParagraphStyle(name="DocSub", fontName="Times-Roman", fontSize=10,
                          leading=12, alignment=TA_CENTER, spaceAfter=4))
styles.add(ParagraphStyle(name="DocHead", fontName="Times-Bold", fontSize=12,
                          leading=14, spaceBefore=13, spaceAfter=5))
styles.add(ParagraphStyle(name="DocSubHead", fontName="Times-Bold", fontSize=10.5,
                          leading=12, spaceBefore=10, spaceAfter=4))
styles.add(ParagraphStyle(name="DocBody", fontName="Times-Roman", fontSize=10,
                          leading=12.4, spaceAfter=6))
styles.add(ParagraphStyle(name="DocSmall", fontName="Times-Roman", fontSize=9,
                          leading=11.2, spaceAfter=4))
styles.add(ParagraphStyle(name="DocCode", fontName="Courier", fontSize=8.5,
                          leading=10.5, leftIndent=10, spaceAfter=4))
styles.add(ParagraphStyle(name="FlowLabel", fontName="Times-Roman", fontSize=9.5,
                          leading=12, alignment=TA_CENTER, spaceBefore=0, spaceAfter=0))


def P(text, style="DocBody"):
    return Paragraph(text, styles[style])


def table(rows, widths):
    result = Table([[P(cell, "DocSmall") for cell in row] for row in rows],
                   colWidths=widths, hAlign="LEFT", repeatRows=1)
    result.setStyle(TableStyle([
        ("LINEABOVE", (0, 0), (-1, 0), 0.8, colors.black),
        ("LINEBELOW", (0, 0), (-1, 0), 0.55, colors.black),
        ("LINEBELOW", (0, -1), (-1, -1), 0.8, colors.black),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("LEFTPADDING", (0, 0), (-1, -1), 4),
        ("RIGHTPADDING", (0, 0), (-1, -1), 4),
        ("TOPPADDING", (0, 0), (-1, -1), 4),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
    ]))
    return result


def footer(canvas, doc):
    canvas.saveState()
    canvas.setFont("Times-Roman", 9)
    labels = {1: "Revision notice", 2: "Revision A1", 3: "Revision A2", 4: "Revision A2 (continued)"}
    canvas.drawCentredString(A4[0] / 2, 13 * mm, labels.get(doc.page, "Revision"))
    canvas.restoreState()


class ExperimentFlowchart(Flowable):
    """Compact monochrome companion to the TikZ process chart in the LaTeX source."""

    def __init__(self):
        Flowable.__init__(self)
        self.width = 126 * mm
        self.height = 121 * mm
        self.hAlign = "CENTER"

    def draw(self):
        stages = [
            "<b>1. Define the experiment</b><br/>Set p*, replications, seeds, demand and probability grid",
            "<b>2. Generate a shared day</b><br/>Create and save exogenous scenario X<sub>r</sub> for replication r",
            "<b>3. Run every condition</b><br/>Use the same X<sub>r</sub> in a fresh 1440-tick model for each p",
            "<b>4. Calculate paired contrasts</b><br/>Record day KPIs and subtract the baseline at p = 0",
            "<b>5. Summarize across days</b><br/>Average contrasts and bootstrap complete day pairs",
            "<b>6. Report and inspect</b><br/>Save tables and manifest; optionally replay one condition",
        ]
        box_h = 16 * mm
        gap = 5 * mm
        x = 0
        w = self.width
        self.canv.saveState()
        self.canv.setLineWidth(0.7)
        for index, label in enumerate(stages):
            y = self.height - (index + 1) * box_h - index * gap
            self.canv.roundRect(x, y, w, box_h, 2 * mm, stroke=1, fill=0)
            paragraph = Paragraph(label, styles["FlowLabel"])
            _, paragraph_h = paragraph.wrap(w - 10 * mm, box_h - 2 * mm)
            paragraph.drawOn(self.canv, x + 5 * mm, y + (box_h - paragraph_h) / 2)
            if index < len(stages) - 1:
                center = x + w / 2
                line_top = y
                line_bottom = y - gap + 1.1 * mm
                self.canv.line(center, line_top, center, line_bottom)
                arrow = self.canv.beginPath()
                arrow.moveTo(center, y - gap)
                arrow.lineTo(center - 1.2 * mm, y - gap + 1.6 * mm)
                arrow.lineTo(center + 1.2 * mm, y - gap + 1.6 * mm)
                arrow.close()
                self.canv.drawPath(arrow, stroke=0, fill=1)
        self.canv.restoreState()


story = [
    P("Integrated Food-Grocery Delivery ABM Documentation", "DocTitle"),
    P("Paired experiment revision: 17 September 2026", "DocSub"),
    Spacer(1, 5 * mm),
    P("Revision notice", "DocHead"),
    P("The following 23 pages reproduce the 13 September Manhattan baseline edition. "
      "The three revision pages at the end of this file document the implemented paired "
      "experiment controller. Read them together with the baseline mechanism. The editable "
      "LaTeX source in the same directory contains the integrated 17 September edition."),
    P("The revision pages supersede older statements that replications, probability "
      "comparisons and seed scheduling require external orchestration. They also supersede "
      "the old Reset description for controller-supplied scenarios and the schema-2-only "
      "provenance statement. Historical validation counts, content hashes and Python line "
      "references in the baseline appendix remain dated 13 September; they are not current "
      "controller acceptance evidence."),
    P("Unchanged model mechanism", "DocHead"),
    table([
        ("Aspect", "Current behavior"),
        ("Food-only condition", "At integration probability p = 0, all 300 customer orders contain food only. No independent grocery demand exists."),
        ("Integrated condition", "A customer order contains grocery only if its integration draw selects it. The route is Store to Restaurant to Customer."),
        ("Driver behavior", "Grocery pickup precedes Restaurant arrival; the driver is not rerouted after waiting at the Restaurant."),
        ("Geometry and accounting", "Manhattan matching and billed legs, four-direction movement, and the baseline settlement rules remain in force."),
    ], [38 * mm, 134 * mm]),
    Spacer(1, 4 * mm),
    P("The research comparison therefore measures the consequences of offering integrated "
      "food-grocery orders under the Store-first route. Revenue and emissions can change "
      "because grocery is added only in the integrated condition. The contrast is not a "
      "fixed-basket estimate of delivery efficiency."),
    PageBreak(),
    P("A1. Shared exogenous day and execution", "DocHead"),
    P("The controller <font name='Courier'>simulation_experiments.py</font> receives an "
      "empirically chosen integrated probability p* and compares it with p = 0. Each "
      "replication is one independent simulated day. It first constructs a complete "
      "exogenous scenario X<sub>r</sub>, then runs every requested probability using that "
      "same scenario."),
    P("Experiment table", "DocSubHead"),
    table([
        ("Condition", "Probability", "Within-day input", "Analytical role"),
        ("Food-only baseline", "p = 0", "Shared X<sub>r</sub> for every r", "Reference: 300 food orders and no grocery demand."),
        ("Integrated condition", "p = empirical p*", "The same X<sub>r</sub>", "Primary paired difference relative to p = 0."),
        ("Sensitivity points", "Specified p grid, including 0 and p*", "The same X<sub>r</sub> at each point", "Response of KPIs to integration uptake."),
    ], [34 * mm, 34 * mm, 44 * mm, 60 * mm]),
    P("Without sensitivity there are 2R model runs. With sensitivity there are "
      "R times the number of distinct probabilities, but still only R independent "
      "exogenous days. Every run has the same 1440-tick horizon. The actual number "
      "of integrated orders is drawn from the shared uniform values; it is not "
      "forced to equal 300p."),
    P("Replication mechanism", "DocSubHead"),
    table([
        ("Shared across the paired runs", "Purpose"),
        ("Minute demand schedule and 300 customer creation ticks", "Identical food-order arrivals."),
        ("Initial Driver, Restaurant and Store positions", "Identical spatial starting conditions."),
        ("Customer locations, Restaurant choices, food durations and values", "Identical food inputs for matching order IDs."),
        ("Potential Store, grocery durations and values, and integration uniform draws", "Nested integrated-order sets across p; unused grocery inputs create no demand at p = 0."),
        ("Driver activation permutation at every tick", "Identical exogenous activation order; assignments may still diverge."),
    ], [79 * mm, 93 * mm]),
    Spacer(1, 4 * mm),
    P("For order o in day r, the integration indicator is I<sub>r,o</sub>(p) = "
      "1{U<sub>r,o</sub> &lt; p}. Potential grocery attributes are pre-drawn for all "
      "orders, but are instantiated only when this indicator is one. Separate seeded "
      "NumPy streams produce positions, demand allocation, order inputs and Driver "
      "permutations. Within a day, all probabilities use the identical values."),
    P("The same scenario does not force Driver assignment, routes, waiting or completion "
      "to match: those outcomes respond to the policy. Giving two standalone engine calls "
      "the same seed alone would not preserve their food inputs because optional grocery "
      "draws shift the engine's single random stream."),
    P("For r = 1, ..., R, the seed is the chosen start seed plus r - 1. Separate child "
      "streams draw positions, demand allocation, order attributes and Driver "
      "permutations. Each probability starts a fresh model state, so only exogenous "
      "inputs are shared. The pair is a day; the 300 orders inside it are not 300 "
      "independent replications."),
    P("The engine accepts an optional experiment scenario while retaining the standalone "
      "single-run interface. The visualizer displays one chosen run after the batch; its "
      "Reset reuses the same scenario. It never contributes another statistical observation."),
    PageBreak(),
    P("A2. Analysis process", "DocHead"),
    P("The outer experiment controller follows six stages. Within each day it evaluates "
      "every condition before advancing to the next independently seeded day. The inner "
      "model always follows the Store-first route and the baseline 1440-tick procedure."),
    table([
        ("Stage", "Methodological action"),
        ("1. Define", "Validate empirical p*, replication count, starting seed, demand input and optional sensitivity grid; remove duplicate probabilities."),
        ("2. Draw a day", "For each replication r, create and save one exogenous scenario Xr and its hash."),
        ("3. Run conditions", "Start a separate model for each probability using Xr; run ticks 0 through 1439 and retain day-level KPIs."),
        ("4. Pair", "Subtract the p = 0 KPI from each nonzero-p KPI within r; leave undefined time contrasts missing."),
        ("5. Summarize", "Across days, average the contrasts and bootstrap whole available pairs for a 95% interval."),
        ("6. Archive / inspect", "Save scenario, run, pair and interval records; optionally replay one condition without adding an observation."),
    ], [28 * mm, 144 * mm]),
    Spacer(1, 3 * mm),
    ExperimentFlowchart(),
    PageBreak(),
    P("A2. Paired analysis and interpretation (continued)", "DocHead"),
    P("For each KPI j and nonzero probability p, the controller computes a day-level "
      "contrast d<sub>r,j</sub>(p) = Y<sub>r,j</sub>(p) - Y<sub>r,j</sub>(0). It reports "
      "the mean of these contrasts and a percentile 95% interval from 10,000 bootstrap "
      "resamples of complete day pairs. Orders within a day are not treated as independent "
      "replications. At least two days are required; 30 is the default, not a guarantee "
      "of adequate precision."),
    P("With <font name='Courier'>--sensitivity</font>, the controller additionally evaluates "
      "a probability grid (default 0, 0.25, 0.5, 0.75, 1), always adding p* and removing "
      "duplicates. Each point is contrasted with p = 0 within the same day. This is "
      "one-dimensional sensitivity analysis of uptake, not optimization."),
    table([
        ("Outcome family", "Primary exported metric and interpretation"),
        ("Service level", "completion_rate: COMPLETED / 300 generated orders. Cancelled and active counts accompany it."),
        ("Time", "mean_completion_ticks and mean_food_pickup_wait_ticks. Both condition on observed completions or pickups; read with service level and observation counts."),
        ("Revenue", "platform_revenue_per_order: settled Platform revenue / generated orders. Driver and Merchant revenue and Driver profit are also reported."),
        ("Emissions", "emission_units_per_order: total model emission units / generated orders. No physical mass unit is inferred."),
    ], [39 * mm, 133 * mm]),
    P("Interpret the four outcome families together. Grocery is absent in the baseline, "
      "so revenue and emissions do not compare an identical basket. A shorter observed "
      "food-pickup wait can coincide with lower completion rate or longer total service "
      "time; the mean time metrics condition on the subset reaching pickup or completion. "
      "Report their observation counts and the unfinished/cancelled orders. An interval "
      "that includes zero is inconclusive at the chosen replication precision; avoid "
      "declaring an optimal probability from this sensitivity grid."),
    Spacer(1, 3 * mm),
    P("Example command (replace 0.5 with the empirical p*):"),
    P("python -B src/simulation_experiments.py --p-integrated 0.5", "DocCode"),
    P("    --replications 30 --sensitivity", "DocCode"),
    P("The controller stores each exogenous scenario, run_summaries.csv, "
      "paired_differences.csv, paired_statistics.csv and manifest.json. By default, "
      "every model run also has the engine's seven-file export. The manifest records "
      "seeds, scenario hashes, input and code hashes, metrics and interval method. "
      "Standalone exports remain schema 2; scenario-driven exports use schema 3 and "
      "record the scenario hash."),
]

INSERT.parent.mkdir(parents=True, exist_ok=True)
doc = SimpleDocTemplate(str(INSERT), pagesize=A4, leftMargin=18 * mm,
                        rightMargin=18 * mm, topMargin=18 * mm, bottomMargin=19 * mm,
                        title="Integrated Food-Grocery Delivery ABM Documentation - Paired Revision")
doc.build(story, onFirstPage=footer, onLaterPages=footer)

insert_reader = PdfReader(str(INSERT))
if len(insert_reader.pages) != 4:
    raise RuntimeError(f"Expected four inserted pages, got {len(insert_reader.pages)}")
original_reader = PdfReader(str(SOURCE))
writer = PdfWriter()
writer.add_page(insert_reader.pages[0])
for page in original_reader.pages:
    writer.add_page(page)
for page in insert_reader.pages[1:]:
    writer.add_page(page)
writer.add_metadata({"/Title": "Integrated Food-Grocery Delivery ABM Documentation",
                     "/Subject": "Paired experiment revision, 17 September 2026"})
with OUTPUT.open("wb") as handle:
    writer.write(handle)
print(OUTPUT)
