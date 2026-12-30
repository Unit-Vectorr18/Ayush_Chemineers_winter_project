"""Rule-based extractor that reads the saved annual-report page text.

It plays the role of the 'extracted data' that is later compared with the
hand-transcribed gold set. It takes the first line matching each label and
abstains (value unavailable) when nothing matches.
"""
import re
from pathlib import Path

import pandas as pd

from .normalisation import FinancialRecord, label_financial_year, normalise_number

COMPANY = "Deepak Nitrite Limited"
SOURCE_DIR = Path(__file__).resolve().parents[1] / "data" / "raw_or_source_data"
NUM = r"(\(?-?[\d,]+(?:\.\d+)?\)?|-)"
BS, PL, CF = "Consolidated Balance Sheet", "Consolidated Statement of Profit and Loss", "Consolidated Cash Flow Statement"

# metric: (page, section, regex for the line label)
SPEC = {
    "revenue_from_operations": (403, PL, r"I\. Revenue from Operations 28"),
    "other_income": (403, PL, r"II\. Other Income 29"),
    "total_income": (403, PL, r"III\. Total Income \(I\+II\)"),
    "finance_costs": (403, PL, r"\(f\) Finance Costs 34"),
    "depreciation_amortisation": (403, PL, r"\(g\) Depreciation and Amortisation Expense 35"),
    "exceptional_items": (403, PL, r"VI\. Exceptional Items 49"),
    "profit_before_tax": (403, PL, r"VII\. Profit before tax \(V-VI\)"),
    "current_tax": (403, PL, r"\(a\) Current Tax"),
    "deferred_tax": (403, PL, r"\(b\) Deferred Tax"),
    "profit_after_tax": (403, PL, r"IX\. Profit for the Year \(VII-VIII\)"),
    "inventories": (402, BS, r"\(a\) Inventories 10"),
    "trade_receivables": (402, BS, r"Trade Receivables 12"),
    "cash_and_equivalents": (402, BS, r"Cash and Cash Equivalents 13"),
    "non_current_assets": (402, BS, r"Total Non-Current Assets"),
    "current_assets": (402, BS, r"Total Current Assets"),
    "total_assets": (402, BS, r"TOTAL ASSETS"),
    "equity_share_capital": (402, BS, r"\(a\) Equity Share Capital 18"),
    "other_equity": (402, BS, r"\(b\) Other Equity 19"),
    "non_controlling_interest": (402, BS, r"\(c\) Non-Controlling Interest"),
    "total_equity": (402, BS, r"Total Equity"),
    "non_current_borrowings": (402, BS, r"Borrowings"),
    "current_borrowings": (402, BS, r"Borrowings"),
    "non_current_liabilities": (402, BS, r"Total Non-Current Liabilities"),
    "current_liabilities": (402, BS, r"Total Current Liabilities"),
    "total_liabilities": (402, BS, r"Total Liabilities"),
    "retained_earnings": (429, "Note 19 Other Equity", r"\(a\) Retained Earnings"),
    "cash_flow_from_operations": (404, CF, r"Net Cash Inflow from Operating Activities \(A\)"),
    "total_borrowings": (445, "Note 41 Capital Management", r"Total Borrowings \(B\)"),
    "ebitda_reported": (164, "Ten-year financial highlights", r"2 EBITDA \u20b9 in Cr"),
    "net_worth_reported": (164, "Ten-year financial highlights", r"6 Net worth\*# \u20b9 in Cr"),
    "ebit_reported": (403, PL, r"Earnings before Interest and Tax"),
}


def page_text(page: int) -> str:
    return (SOURCE_DIR / f"page_{page}.txt").read_text(encoding="utf-8")


def find_values(page: int, label: str):
    """Return the raw (current-year, previous-year) strings, or None."""
    # Highlights rows carry footnote marks (*@) right after the figure.
    pattern = re.compile(rf"^{label}\s+{NUM}[*@#]*\s+{NUM}(?=[\s*@#]|$)", re.M)
    m = pattern.search(page_text(page))
    return (m.group(1), m.group(2)) if m else None


def find_borrowings(kind: str):
    """Section-aware retry rule for the two 'Borrowings' lines.

    The baseline reads 'Borrowings 20 1,134.83 1,025.71' and takes the note
    number as the value. This rule skips the note number and picks the line by
    section: non-current is printed first, current second.
    """
    hits = re.findall(rf"^Borrowings\s+\d+\s+{NUM}\s+{NUM}", page_text(402), re.M)
    if len(hits) != 2:
        return None
    return hits[0 if kind == "non_current_borrowings" else 1]


def extract() -> pd.DataFrame:
    years = [label_financial_year(f"March 31, {y}")[0] for y in (2026, 2025)]
    rows = []
    for metric, (page, section, label) in SPEC.items():
        raws = find_values(page, label)
        for i, year in enumerate(years):
            raw = raws[i] if raws else ""
            value = normalise_number(raw) if raws else None
            status = "unavailable" if value is None else "extracted_unverified"
            rows.append(FinancialRecord(
                company=COMPANY, metric=metric, value=value, financial_year=year,
                statement_scope="consolidated", report_page=page if raws else None,
                statement_section=section, verification_status=status,
                raw_value=raw).model_dump())
    return pd.DataFrame(rows)
