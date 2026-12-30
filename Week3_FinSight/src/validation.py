"""Task 2: record-level and accounting-identity validation.

Outcome per record: accepted, flagged or rejected.
Action when not accepted: manual_review, retry_from_source or abstain.
"""
import pandas as pd

from .extraction import COMPANY, SPEC, find_borrowings, find_values
from .normalisation import label_financial_year, normalise_number

TOL = 0.05          # INR crore, for statements printed to 2 decimals
TOL_ROUNDED = 1.0   # INR crore, for highlights printed as whole numbers
VALID_YEARS = ("FY2025-26", "FY2024-25")
RANK = {"accepted": 0, "flagged": 1, "rejected": 2}
NON_NEGATIVE = {"revenue_from_operations", "total_income", "total_assets", "current_assets",
                "current_liabilities", "total_liabilities", "total_equity", "inventories",
                "trade_receivables", "cash_and_equivalents", "non_current_borrowings",
                "current_borrowings", "total_borrowings"}


def wide(df: pd.DataFrame) -> dict:
    """{year: {metric: value}} using only in-scope, available records."""
    out = {y: {} for y in VALID_YEARS}
    for r in df.itertuples():
        if (r.financial_year in out and r.statement_scope == "consolidated"
                and r.company == COMPANY and pd.notna(r.value)):
            out[r.financial_year][r.metric] = float(r.value)
    return out


# (name, target metric, inputs, expected value, tolerance, severity)
CHECKS = [
    ("balance_sheet", "total_assets", ["total_equity", "total_liabilities"],
     lambda d: d["total_equity"] + d["total_liabilities"], TOL, "rejected"),
    ("asset_split", "total_assets", ["non_current_assets", "current_assets"],
     lambda d: d["non_current_assets"] + d["current_assets"], TOL, "rejected"),
    ("liability_split", "total_liabilities", ["non_current_liabilities", "current_liabilities"],
     lambda d: d["non_current_liabilities"] + d["current_liabilities"], TOL, "rejected"),
    ("equity_components", "total_equity",
     ["equity_share_capital", "other_equity", "non_controlling_interest"],
     lambda d: d["equity_share_capital"] + d["other_equity"] + d["non_controlling_interest"],
     TOL, "rejected"),
    ("net_worth", "net_worth_reported", ["total_equity", "non_controlling_interest"],
     lambda d: d["total_equity"] - d["non_controlling_interest"], TOL_ROUNDED, "flagged"),
    ("total_income", "total_income", ["revenue_from_operations", "other_income"],
     lambda d: d["revenue_from_operations"] + d["other_income"], TOL, "rejected"),
    # A dash on the face of the P&L for exceptional items is read as nil (assumption).
    ("ebitda_ebit_bridge", "ebitda_reported",
     ["profit_before_tax", "finance_costs", "depreciation_amortisation"],
     lambda d: d["profit_before_tax"] + d.get("exceptional_items", 0.0)
     + d["finance_costs"] + d["depreciation_amortisation"], TOL_ROUNDED, "flagged"),
    ("tax_bridge", "profit_after_tax", ["profit_before_tax", "current_tax", "deferred_tax"],
     lambda d: d["profit_before_tax"] - d["current_tax"] - d["deferred_tax"], TOL, "rejected"),
    ("borrowings_note", "total_borrowings", ["non_current_borrowings", "current_borrowings"],
     lambda d: d["non_current_borrowings"] + d["current_borrowings"], TOL, "rejected"),
]


def record_checks(r) -> list[tuple[str, str, str]]:
    """Context checks. Returns (severity, check name, message)."""
    issues = []
    if r.company != COMPANY:
        issues.append(("rejected", "company", f"company mismatch: {r.company}"))
    if r.statement_scope != "consolidated":
        issues.append(("rejected", "scope", f"scope is {r.statement_scope}, expected consolidated"))
    if r.unit != "INR crore":
        issues.append(("rejected", "unit", f"unit is {r.unit}, expected INR crore"))
    label, ambiguous = label_financial_year(r.financial_year)
    if ambiguous or label not in VALID_YEARS:
        issues.append(("rejected", "financial_year", f"bad or ambiguous year: {r.financial_year}"))
    if pd.isna(r.value):
        issues.append(("flagged", "completeness", "value unavailable"))
    else:
        if r.metric in NON_NEGATIVE and r.value < 0:
            issues.append(("rejected", "sign", "negative value is implausible"))
        if pd.isna(r.report_page):
            issues.append(("flagged", "support", "no report page recorded"))
        # Correctness: does the value agree with the cited source line?
        if (r.metric in SPEC and r.company == COMPANY and r.statement_scope == "consolidated"
                and label in VALID_YEARS):
            source = retry_from_source(r.metric, label)
            if source is not None and abs(source - r.value) > TOL:
                issues.append(("rejected", "source_match",
                               f"value {r.value} differs from source {source}"))
    return issues


def validate(df: pd.DataFrame, source_match: bool = True) -> pd.DataFrame:
    """Validate every record and return one result row per record."""
    df = df.reset_index(drop=True)
    issues = {i: record_checks(r) for i, r in enumerate(df.itertuples(index=False))}
    if not source_match:
        issues = {i: [x for x in v if x[1] != "source_match"] for i, v in issues.items()}
    data = wide(df)

    def rows_for(year, metrics):
        return df.index[(df.financial_year == year) & df.metric.isin(metrics)]

    for year, d in data.items():
        for name, target, inputs, expected, tol, severity in CHECKS:
            if target not in d or any(k not in d for k in inputs):
                continue
            gap = d[target] - expected(d)
            if abs(gap) > tol:
                message = f"{target}={d[target]:.2f}, expected {expected(d):.2f} (gap {gap:.2f})"
                # Target carries the severity; inputs are flagged because any could be wrong.
                for i in rows_for(year, [target]):
                    issues[i].append((severity, name, message))
                for i in rows_for(year, inputs):
                    issues[i].append(("flagged", name, f"input to failed check: {message}"))

    # Anomaly screen: large year-on-year movement is reviewed, not rejected.
    prior, current = data["FY2024-25"], data["FY2025-26"]
    for metric in current.keys() & prior.keys():
        if prior[metric] and abs(current[metric] / prior[metric] - 1) > 0.5:
            change = 100 * (current[metric] / prior[metric] - 1)
            for i in rows_for("FY2025-26", [metric]):
                issues[i].append(("flagged", "yoy_anomaly", f"changed {change:+.0f}% year on year"))

    results = []
    for i, r in enumerate(df.itertuples(index=False)):
        found = issues[i]
        outcome = max((s for s, _, _ in found), key=RANK.get, default="accepted")
        names = {n for _, n, _ in found}
        if outcome == "accepted":
            action = "none"
        elif pd.isna(r.value):
            action = "abstain"
        elif names & {"company", "scope", "unit", "financial_year", "source_match"}:
            action = "retry_from_source"
        else:
            action = "manual_review"
        results.append({"company": r.company, "metric": r.metric, "financial_year": r.financial_year,
                        "value": r.value, "unit": r.unit, "statement_scope": r.statement_scope,
                        "report_page": r.report_page, "outcome": outcome, "action": action,
                        "checks_failed": "; ".join(sorted(names)),
                        "details": " | ".join(dict.fromkeys(m for _, _, m in found))})
    return pd.DataFrame(results)


def retry_from_source(metric: str, year: str):
    """Re-read a value from the cited consolidated page. None means abstain."""
    if metric.endswith("current_borrowings"):
        raws = find_borrowings(metric)
    else:
        page, _, pattern = SPEC[metric]
        raws = find_values(page, pattern)
    if not raws:
        return None
    return normalise_number(raws[VALID_YEARS.index(year)])


def disclosure_checks(data: dict) -> pd.DataFrame:
    """Recompute ratios and subtotals the report itself discloses."""
    reported = {  # Note 41, page 445 and note on retained earnings, page 430
        "FY2025-26": {"ebitda_ex_oi": 973.09, "debt_equity_pct": 26.03, "interest_cost": 38.39,
                      "coverage": 25.35, "re_opening": 4827.13, "re_oci": 2.73, "dividend": 102.29,
                      "owners_profit": 550.53},
        "FY2024-25": {"ebitda_ex_oi": 1087.51, "debt_equity_pct": 21.58, "interest_cost": 23.25,
                      "coverage": 46.77, "re_opening": 4234.86, "re_oci": -2.67, "dividend": 102.29,
                      "owners_profit": 697.24},
    }
    rows = []
    for year, p in reported.items():
        d = data[year]
        ebitda_ex_oi = (d["profit_before_tax"] + d.get("exceptional_items", 0.0) + d["finance_costs"]
                        + d["depreciation_amortisation"] - d["other_income"])
        items = [
            ("debt_to_equity_pct", p["debt_equity_pct"],
             100 * d["total_borrowings"] / d["total_equity"], 0.01),
            ("interest_coverage_as_disclosed", p["coverage"],
             p["ebitda_ex_oi"] / p["interest_cost"], 0.01),
            ("ebitda_excl_other_income", p["ebitda_ex_oi"], ebitda_ex_oi, TOL),
            ("retained_earnings_rollforward", d["retained_earnings"],
             p["re_opening"] + p["owners_profit"] + p["re_oci"] - p["dividend"], TOL),
        ]
        for name, rep, calc, tol in items:
            gap = round(rep - calc, 2)
            rows.append({"financial_year": year, "check": name, "reported": rep,
                         "recalculated": round(calc, 2), "gap": gap,
                         "outcome": "accepted" if abs(gap) <= tol else "flagged"})
    return pd.DataFrame(rows)
