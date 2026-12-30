"""Task 5: Altman Z'' screening score."""
import pandas as pd

COEF = {"X1": 6.56, "X2": 3.26, "X3": 6.72, "X4": 1.05}
INPUTS = ["current_assets", "current_liabilities", "total_assets", "retained_earnings",
          "profit_before_tax", "finance_costs", "total_equity", "total_liabilities"]


def zone(z: float) -> str:
    if z > 2.6:
        return "Safe"
    return "Grey" if z >= 1.1 else "Distress"


def z_score(current_assets, current_liabilities, total_assets, retained_earnings,
            ebit, book_equity, total_liabilities) -> dict:
    if total_assets <= 0 or total_liabilities <= 0:
        raise ValueError("total assets and total liabilities must be positive")
    x = {"X1": (current_assets - current_liabilities) / total_assets,
         "X2": retained_earnings / total_assets,
         "X3": ebit / total_assets,
         "X4": book_equity / total_liabilities}
    z = sum(COEF[k] * v for k, v in x.items())
    return {**x, "Z": z, "zone": zone(z)}


def score_year(d: dict, variant: str = "base") -> dict:
    """Return the score, or zone='Not computable' if any input is unavailable."""
    missing = [k for k in INPUTS if k not in d]
    if missing:
        return {"zone": "Not computable", "missing_inputs": ", ".join(missing)}
    ebit = d["profit_before_tax"] + d["finance_costs"]
    retained, equity = d["retained_earnings"], d["total_equity"]
    if variant == "ebit_before_exceptional":
        ebit += d.get("exceptional_items", 0.0)
    elif variant == "ebit_excluding_other_income":
        ebit -= d["other_income"]
    elif variant == "retained_plus_general_reserve":
        retained += 98.90        # Note 19, page 429 (same in both years)
    elif variant == "equity_excluding_nci":
        equity -= d["non_controlling_interest"]
    result = z_score(d["current_assets"], d["current_liabilities"], d["total_assets"],
                     retained, ebit, equity, d["total_liabilities"])
    return {**result, "ebit": ebit, "book_equity": equity, "retained_earnings_used": retained}


def credit_table(data: dict) -> pd.DataFrame:
    variants = ["base", "ebit_before_exceptional", "ebit_excluding_other_income",
                "retained_plus_general_reserve", "equity_excluding_nci"]
    rows = []
    for variant in variants:
        for year in ("FY2024-25", "FY2025-26"):
            s = score_year(data[year], variant)
            row = {"financial_year": year, "variant": variant, **s}
            for k in COEF:
                if k in s:
                    row[f"{k}_contribution"] = COEF[k] * s[k]
            rows.append(row)
    return pd.DataFrame(rows).round(4)
