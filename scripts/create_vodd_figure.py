from pathlib import Path
from reportlab.graphics.shapes import Drawing, Rect, String, Line, Polygon, Circle, Path as RPath
from reportlab.graphics import renderPDF, renderSVG
from reportlab.lib.colors import HexColor, white
from reportlab.pdfbase.pdfmetrics import stringWidth

OUT = Path(__file__).resolve().parents[1] / "output" / "vodd"
OUT.mkdir(parents=True, exist_ok=True)

W, H = 1600, 1050
INK = HexColor("#2D3339")
MID = HexColor("#65717B")
RULE = HexColor("#AAB2B8")
LIGHT = HexColor("#F3F5F6")
PALE = HexColor("#E8F3F5")
ACCENT = HexColor("#007C91")  # color-blind-safe blue-green
PALE_ACCENT = HexColor("#DDEFF2")
SOFT_RED = HexColor("#F4E8E5")
RED = HexColor("#8C3B2E")

d = Drawing(W, H)
d.add(Rect(0, 0, W, H, fillColor=white, strokeColor=None))

def txt(x, y, s, size=11, color=INK, bold=False, anchor="start"):
    d.add(String(x, y, s, fontName="Helvetica-Bold" if bold else "Helvetica",
                 fontSize=size, fillColor=color, textAnchor=anchor))

def wrap(text, width, size=11):
    words, lines, line = text.split(), [], ""
    for word in words:
        trial = word if not line else line + " " + word
        if stringWidth(trial, "Helvetica", size) <= width:
            line = trial
        else:
            lines.append(line); line = word
    if line: lines.append(line)
    return lines

def paragraph(x, top, text, width, size=10.5, leading=14, color=INK, bullet=False):
    prefix = "- " if bullet else ""
    lines = wrap(prefix + text, width, size)
    for i, line in enumerate(lines): txt(x, top - i*leading, line, size, color)
    return top - len(lines)*leading

def box(x, y, w, h, title=None, header_h=32, fill=white, stroke=RULE, title_fill=INK):
    d.add(Rect(x, y, w, h, fillColor=fill, strokeColor=stroke, strokeWidth=1))
    if title:
        d.add(Rect(x, y+h-header_h, w, header_h, fillColor=title_fill, strokeColor=title_fill))
        txt(x+12, y+h-header_h+10, title.upper(), 12, white, True)

def pill(x, y, w, text, fill=PALE_ACCENT, stroke=ACCENT, color=INK):
    d.add(Rect(x, y, w, 25, rx=12, ry=12, fillColor=fill, strokeColor=stroke, strokeWidth=1))
    txt(x+w/2, y+8, text, 9.5, color, True, "middle")

def arrow(x1, y1, x2, y2, color=INK, width=1.5, dashed=False):
    d.add(Line(x1, y1, x2, y2, strokeColor=color, strokeWidth=width,
               strokeDashArray=[5,4] if dashed else None))
    import math
    a=math.atan2(y2-y1,x2-x1); L=8
    pts=[x2,y2,x2-L*math.cos(a-.45),y2-L*math.sin(a-.45),x2-L*math.cos(a+.45),y2-L*math.sin(a+.45)]
    d.add(Polygon(pts, fillColor=color, strokeColor=color))

def section_body(x, top, heading, items, width, accent=False):
    txt(x, top, heading, 10.5, ACCENT if accent else INK, True)
    yy=top-17
    for item in items:
        yy=paragraph(x, yy, item, width, 9.2, 12, bullet=True, color=INK)-2
    return yy

# Title and purpose
txt(800, 1023, "Visual ODD of a Store-First Integrated Food-Grocery Delivery Agent-Based Model", 19, INK, True, "middle")
box(20, 944, 1560, 58, fill=PALE_ACCENT, stroke=ACCENT)
txt(38, 978, "PURPOSE", 11, ACCENT, True)
txt(133, 977, "Evaluate the performance and trade-offs of store-first grocery integration in food-delivery operations", 13, INK, True)
txt(133, 959, "to support platform adoption decisions.", 13, INK, True)

# Main panels
main_y, main_h = 322, 606
box(20, main_y, 390, main_h, "1  INITIALISATION")
box(425, main_y, 750, main_h, "2  SUBMODELS")
box(1190, main_y, 390, main_h, "3  OBSERVATIONS")

# Initialisation
pill(48, 845, 334, "ORDER | CENTRAL ENTITY")
yy=825
yy=section_body(45, yy, "Order", ["Food-only or integrated", "Lifecycle status; elapsed service time", "Linked Customer, Merchants, and Driver"], 335, True)-4
yy=section_body(45, yy, "Customer", ["Location", "Service state"], 335)-4
yy=section_body(45, yy, "Driver", ["Location", "Activity state", "Current Order"], 335)-4
yy=section_body(45, yy, "Merchants", ["Restaurants and Grocery Stores", "Fixed locations", "Component preparation and handover states"], 335)-4
yy=section_body(45, yy, "Spatial environment", ["Abstract 50 x 50-cell service area", "0.5 km per cell; four-directional movement", "No real road network or congestion", "Abstract space - not a representation of a specific city"], 335)

# Submodel process cards: clockwise around center
cards=[
 (450,735,330,155,"1  Generate Customers and Orders",[
  "Follow hourly demand pattern",
  "Independent Bernoulli draw: p_integrated",
  "Select required Restaurant and Grocery Store"]),
 (820,735,330,155,"2  Update Customers and Enforce Deadlines",[
  "Confirm delivered Orders; cancel overdue Orders",
  "Assignment deadline: 23 min",
  "Service deadline: 60 min; completion at minute 60 accepted"]),
 (820,410,330,155,"3  Prepare and Hand Over Components",[
  "Food and grocery preparation begin in parallel",
  "Ready components handed over when Driver reaches Merchant"]),
 (450,410,330,185,"4  Claim and Fulfil Orders",[
  "Idle Drivers claim available Orders",
  "Food-only: Restaurant to Customer",
  "Integrated: Grocery Store to Restaurant to Customer",
  "Fixed store-first policy; pickup order is not distance-optimized"]),
 (635,620,330,105,"5  Finalise Orders and Settle Outcomes",[
  "Close completed and cancelled Orders",
  "Revenue only if completed; retain incurred travel costs and emissions",
  "Record cancelled product losses; return/disposal travel abstracted"]),
]
for x,y,w,h,title,items in cards:
    d.add(Rect(x,y,w,h,fillColor=LIGHT,strokeColor=RULE,strokeWidth=1))
    txt(x+12,y+h-20,title,10.3,INK,True)
    cy=y+h-39
    for item in items:
        cy=paragraph(x+12,cy,item,w-24,8.7,11.5,bullet=True)-1

# Clockwise loop arrows around cards and central timestep
arrow(780,812,820,812,ACCENT,2)
arrow(1060,735,1060,565,ACCENT,2)
arrow(820,485,780,485,ACCENT,2)
arrow(615,595,690,620,ACCENT,2)
arrow(635,680,560,735,ACCENT,2)
d.add(Circle(800, 613, 45, fillColor=white, strokeColor=ACCENT, strokeWidth=2))
txt(800,618,"1-minute",11,ACCENT,True,"middle")
txt(800,602,"timestep",11,ACCENT,True,"middle")

# mechanism callout
d.add(Rect(790, 335, 360, 58, fillColor=PALE_ACCENT, strokeColor=ACCENT, strokeWidth=1))
txt(802,373,"MECHANISM TESTED",9.5,ACCENT,True)
txt(802,356,"Store-first grocery pickup uses the food-preparation interval",8.8,INK)
txt(802,343,"that might otherwise become Driver waiting time.",8.8,INK)

# lifecycle narrative thread
txt(450, 345, "ORDER LIFECYCLE", 9.5, ACCENT, True)
states=[("AVAILABLE",455,325),("ASSIGNED",545,325),("DELIVERED",635,325),("COMPLETED",725,325)]
for label,x,y in states:
    pill(x,y-1,82,label,PALE_ACCENT,ACCENT)
for i in range(len(states)-1): arrow(states[i][1]+82, y+11, states[i+1][1]-3, y+11, ACCENT, 1.2)
pill(635, 365, 92, "CANCELLED", SOFT_RED, RED, RED)
arrow(676,349,676,364,RED,1.2,dashed=True)

# Transition marker
arrow(1175,625,1190,625,ACCENT,2)
d.add(Rect(968,635,204,24,fillColor=white,strokeColor=None))
txt(1168,643,"1 simulated day | 1,440 timesteps",9.2,ACCENT,True,"end")

# Observations
obs=[
 ("Operational productivity",["Completed service units per Driver-hour"]),
 ("Food service protection",["Food completion rate","Mean food completion time"]),
 ("Integrated service performance",["Integrated-order completion rate","Mean integrated completion time"]),
 ("Environmental impact",["Total emissions","Emissions per completed service unit","Marginal emissions per completed grocery"]),
 ("Driver economic outcome",["Average profit per Driver-day","Change from food-only baseline"]),
]
oy=875
for h,items in obs:
    oy=section_body(1215,oy,h,items,335,accent=True)-8
d.add(Rect(1212,350,346,112,fillColor=LIGHT,strokeColor=RULE,strokeWidth=1))
txt(1224,443,"FAILURE AND LOSS DIAGNOSTICS",9.5,MID,True)
dy=425
for item in ["Cancellations by cause","Unfinished Orders","Cancelled product value"]:
    dy=paragraph(1224,dy,item,315,9.2,12,bullet=True)-2

# Patterns
box(20, 155, 1560, 150, "PATTERNS")
box(40, 177, 700, 91, fill=white, stroke=RULE)
txt(55,250,"EMPIRICAL INPUTS",10.5,ACCENT,True)
py=232
for item in ["Hourly demand distribution", "Survey-based reference integration probability: p_integrated = 0.44", "Food and grocery preparation-time distributions"]:
    py=paragraph(55,py,item,655,9.6,13,bullet=True)-1
box(760, 177, 800, 91, fill=white, stroke=RULE)
txt(775,250,"LITERATURE-SUPPORTED OPERATIONAL PATTERN",10.5,ACCENT,True)
paragraph(775,230,"Mismatch between food readiness and Driver arrival can cause pickup waiting, delivery delays, and operational inefficiency.",755,9.6,13,bullet=True)
txt(775,194,"Store-first integration is the mechanism tested by this model - not a previously validated outcome.",9.2,MID,True)

# Scenarios
box(20, 15, 1560, 125, "SCENARIOS")
cols=[
 (40, "FOOD-ONLY BASELINE", ["p_integrated = 0"]),
 (455, "REFERENCE INTEGRATION", ["p_integrated = 0.44 | 300 Orders/day | 12 Drivers", "50 Restaurants | 15 Grocery Stores", "Fixed store-first fulfilment"]),
 (1030, "SENSITIVITY ANALYSIS", ["Integration probability", "Store-selection assumptions", "Other influential uncertain reference settings"]),
]
for x,h,items in cols:
    txt(x,88,h,10.5,ACCENT,True)
    sy=69
    width=380 if x<455 else (530 if x<1030 else 500)
    for item in items: sy=paragraph(x,sy,item,width,9.4,12.5,bullet=True)-1
txt(800,28,"Population sizes are reference experimental settings, not empirical facts.",9.3,MID,True,"middle")

# vertical panel separators reinforced by whitespace only; footer figure note
svg_path=OUT/"visual-odd-store-first-delivery.svg"
pdf_path=OUT/"visual-odd-store-first-delivery.pdf"
renderSVG.drawToFile(d, str(svg_path))
renderPDF.drawToFile(d, str(pdf_path))
print(svg_path)
print(pdf_path)
