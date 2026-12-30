"""Creates report.pdf from the files in outputs/. Run after run_pipeline.py."""
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.platypus import Image, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

ss = getSampleStyleSheet()
body, small = ss["BodyText"], ss["BodyText"].clone("small", fontSize=8.5, leading=10.5)
body.fontSize, body.leading = 10, 13.5
story = []
H = lambda t: story.append(Paragraph(t, ss["Heading2"]))
P = lambda t: story.append(Paragraph(t, body))


def T(rows, widths):
    t = Table([[Paragraph(str(c), small) for c in r] for r in rows], colWidths=widths, repeatRows=1)
    t.setStyle(TableStyle([("GRID", (0, 0), (-1, -1), 0.4, colors.grey),
                           ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#dbe5f1")),
                           ("VALIGN", (0, 0), (-1, -1), "TOP")]))
    story.extend([t, Spacer(1, 7)])


gold = pd.read_csv("data/gold_set.csv")
credit = pd.read_csv("outputs/credit_risk_results.csv")
base = credit[credit.variant == "base"].set_index("financial_year")
a, b = base.loc["FY2024-25"], base.loc["FY2025-26"]
val = pd.read_csv("outputs/validation_results.csv")
first = pd.read_csv("outputs/validation_first_pass.csv")
ev = pd.read_csv("outputs/evaluation_metrics.csv")
sim = pd.read_csv("outputs/simulation_summary_SIMULATED.csv")

story.append(Paragraph("FinSight-Chem Week 3: Financial Data Reliability and Credit Risk", ss["Title"]))
P("<b>Deepak Nitrite Limited</b> | Consolidated | INR crore | FY2025-26 and FY2024-25<br/>Submitted by: Ayush Upadhyay")
H("1. Summary")
P(f"Altman Z'' fell from <b>{a.Z:.2f}</b> to <b>{b.Z:.2f}</b>. Both years are in the <b>Safe</b> zone (above 2.6). "
  "The extractor first misread all four borrowing values; validation caught them and one retry corrected them. "
  "Company figures are transcribed from a text copy of the report and still need checking against the PDF pages.")
H("2. How to read the numbers")
T([["Type", "Meaning in this project"],
   ["Reported fact", "value printed in the annual report or ICRA rationale"],
   ["Calculated", "working capital, EBIT, ratios, Z'', accuracy metrics"],
   ["Simulated / test", "Section 6 statistics and the injected errors; never company data"],
   ["Assumption", "EBIT = profit before tax + finance costs; book equity = total equity including non-controlling interest; "
    "retained earnings = the Note 19 line only; exceptional-items dash = nil in the bridge"]], [95, 395])

H("3. Key reported figures")
def f(m, y):
    v = gold[(gold.metric == m) & (gold.financial_year == y)].value.iloc[0]
    return "unavailable" if pd.isna(v) else f"{v:,.2f}"
rows = [["Field", "FY2024-25", "FY2025-26", "Page"]]
for label, m in [("Revenue from operations", "revenue_from_operations"), ("Profit before tax", "profit_before_tax"),
                 ("Profit after tax", "profit_after_tax"), ("Finance costs", "finance_costs"),
                 ("Current assets", "current_assets"), ("Current liabilities", "current_liabilities"),
                 ("Total assets", "total_assets"), ("Total liabilities", "total_liabilities"),
                 ("Total equity", "total_equity"), ("Retained earnings", "retained_earnings"),
                 ("Total borrowings", "total_borrowings"), ("Cash flow from operations", "cash_flow_from_operations")]:
    page = int(gold[gold.metric == m].report_page.iloc[0])
    rows.append([label, f(m, "FY2024-25"), f(m, "FY2025-26"), page])
T(rows, [200, 110, 110, 70])

H("4. Data quality and detected errors")
c1, c2 = first.outcome.value_counts(), val.outcome.value_counts()
T([["Records", "Accepted", "Flagged", "Rejected"],
   ["First pass", c1.get("accepted", 0), c1.get("flagged", 0), c1.get("rejected", 0)],
   ["After one retry", c2.get("accepted", 0), c2.get("flagged", 0), c2.get("rejected", 0)]], [200, 95, 95, 100])
P("The remaining flags are two large movements (finance costs, current borrowings) for review, and three unavailable values "
  "that stay empty (EBIT is not printed on the statements, both years; FY2024-25 exceptional items shows a dash).")
P("<b>Finding in the report itself.</b> Note 41 (page 445) shows EBITDA excluding other income and exceptional items of "
  "973.09 (FY2025-26) and 1,087.51 (FY2024-25). Rebuilding it from the P&amp;L gives 980.72 and 1,091.76. The gaps, 7.63 and 4.25, "
  "equal finance costs minus the 'finance cost excluding interest on lease' in the same note. This suggests lease interest "
  "was left deducted in the disclosed EBITDA. It is flagged for review, not corrected.")
P("<b>Injected errors (test data).</b> All seven were detected, both with and without the source-match check:")
T([["Case", "Injected error", "Caught by"],
   ["E1", "total assets digits transposed", "balance sheet and asset split"],
   ["E2", "revenue in lakh labelled crore", "total income, year-on-year screen"],
   ["E3", "standalone net worth labelled consolidated", "net worth identity"],
   ["E4", "standalone-scope record", "scope check"], ["E5", "year given as '2025'", "year check"],
   ["E6", "another company's name", "company check"], ["E7", "unit labelled lakh", "unit check"]], [45, 230, 215])

H("5. Extraction evaluation against the gold set")
def m(stage, name):
    r = ev[(ev.stage == stage) & (ev.metric == name)].iloc[0]
    return f"{100 * r['value']:.1f}% ({int(r.numerator)}/{int(float(r.denominator))})"
rows = [["Metric", "Baseline", "After retry"]]
for label, name in [("Overall accuracy", "overall_accuracy"), ("Coverage", "coverage"),
                    ("Accuracy on answered", "accuracy_on_answered"), ("Silent error rate", "silent_error_rate")]:
    rows.append([label, m("baseline", name), m("after_retry", name)])
T(rows, [200, 145, 145])
P("A silent error is a wrong value that validation accepted. Cohen's kappa was not calculated because two independent "
  "annotations are not available. The scores are specific to this report: the same author wrote the extractor and the gold set.")
T([["Error (field)", "Likely source", "Consequence"]] +
  [[f"{r.error} ({r.affected_field})", r.likely_source, r.consequence]
   for r in pd.read_csv("outputs/error_analysis.csv").itertuples()], [185, 170, 135])
P("The only error type observed, and so both the most frequent and most consequential, was repeated-label confusion with "
  "note numbers read as values. In FY2025-26 it would have shown total borrowings of 40 instead of 1,527.82.")

H("6. Statistical findings (SIMULATED DATA ONLY)")
T([["n", "Mean", "Std dev", "Median", "P5", "P95", "Std error"]] +
  [[f"{int(r.n):,}", f"{r['mean']:.3f}", f"{r.std_dev:.3f}", f"{r['median']:.3f}", f"{r.p5:.2f}", f"{r.p95:.2f}",
    f"{r.std_error:.4f}"] for _, r in sim.iterrows()], [70] * 7)
story.append(Image("outputs/figures/sim_1.png", width=340, height=178))
P("Draws come from N(12, 3). Standard deviation (spread of observations) settles near 3, while standard error "
  "(uncertainty of the mean, SD/sqrt(n)) keeps falling. A second pair of simulated variables has r = -0.775, built in by "
  "construction. <b>Correlation does not establish causation.</b>")

H("7. Altman Z'' credit-risk screening")
P("Z'' = 6.56 X1 + 3.26 X2 + 6.72 X3 + 1.05 X4. Zones: Safe above 2.6; Grey 1.1 to 2.6; Distress below 1.1.")
rows = [["Ratio", "FY2024-25", "FY2025-26", "Change in Z'' points"]]
names = {"X1": "X1 working capital / total assets", "X2": "X2 retained earnings / total assets",
         "X3": "X3 EBIT / total assets", "X4": "X4 book equity / total liabilities"}
for k, n in names.items():
    rows.append([n, f"{a[k]:.4f}", f"{b[k]:.4f}", f"{b[k + '_contribution'] - a[k + '_contribution']:+.3f}"])
rows += [["Z''", f"{a.Z:.3f}", f"{b.Z:.3f}", f"{b.Z - a.Z:+.3f}"], ["Zone", a.zone, b.zone, ""]]
T(rows, [200, 85, 85, 120])

fig, ax = plt.subplots(figsize=(7, 3))
bottom = [0, 0]
for k in names:
    vals = [a[k + "_contribution"], b[k + "_contribution"]]
    ax.bar(["FY2024-25", "FY2025-26"], vals, bottom=bottom, label=k, width=0.55)
    bottom = [x + y for x, y in zip(bottom, vals)]
ax.axhline(2.6, color="red", ls="--", label="Safe threshold")
ax.set_ylabel("Z'' contribution"); ax.legend(bbox_to_anchor=(1.01, 1), loc="upper left")
fig.savefig("outputs/figures/z_score.png", dpi=150, bbox_inches="tight")
story.append(Image("outputs/figures/z_score.png", width=380, height=170))

P("<b>Drivers.</b> X1 explains over half of the fall. Working capital dropped from 2,374.35 to 1,790.64: current "
  "investments fell from 507.91 to 195.13 and other bank balances from 227.15 to 25.87 (page 402) during capital spending "
  "of 1,184.66 (page 404), while current borrowings rose from 144.82 to 392.99. EBIT fell from 980.25 to 803.11 on lower "
  "profit. Total liabilities rose by 518.39, which lowered X4.")
low, high = credit.Z[credit.financial_year == "FY2025-26"].min(), credit.Z[credit.financial_year == "FY2025-26"].max()
P(f"<b>Sensitivity.</b> Changing the EBIT, retained-earnings or equity definition moves FY2025-26 Z'' only between "
  f"{low:.2f} and {high:.2f}. The zone does not change.")
P("<b>Published rating.</b> On 27 August 2026 ICRA reaffirmed [ICRA]AA (Stable) long term and [ICRA]A1+ short term, on a "
  "consolidated view, with liquidity assessed as adequate (<link href='https://www.icra.in/Rating/GetRationalReportFilePdf?id=145258' "
  "color='blue'>ICRA rationale</link>). This agrees in direction with a Safe score, but the two scales are not equivalent. "
  "ICRA also expects a capex plan of Rs 10,500 crore over FY2027 to FY2030 to moderate credit metrics in FY2027 to FY2029, "
  "which a backward-looking score cannot see.")
P("<b>Limitations.</b> Z'' was estimated on a historical, largely non-Indian sample; its cut-offs are not calibrated to Indian "
  "chemical companies. It uses year-end book values and two years only, and ignores cash-flow timing, project execution "
  "risk, commodity spreads and management quality. It is a screen, not a rating, default probability or investment advice.")
H("8. Reproducibility and AI use")
P("See README.md for run instructions; the tests cover normalisation, validation and the score. An AI assistant (Claude) "
  "wrote the code, notebook and this report draft and transcribed the reference values from the report text.")

SimpleDocTemplate("report.pdf", pagesize=A4, leftMargin=52, rightMargin=52, topMargin=48, bottomMargin=48,
                  title="Week 3 FinSight report", author="Ayush Upadhyay").build(
    story, onFirstPage=lambda c, d: c.drawCentredString(A4[0] / 2, 25, str(d.page)),
    onLaterPages=lambda c, d: c.drawCentredString(A4[0] / 2, 25, str(d.page)))
