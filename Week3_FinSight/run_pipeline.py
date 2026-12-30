"""Run the whole pipeline: python run_pipeline.py"""
from pathlib import Path

import pandas as pd

from src.credit_risk import credit_table
from src.evaluation import compare, metrics
from src.extraction import extract
from src.validation import disclosure_checks, retry_from_source, validate, wide

ROOT = Path(__file__).resolve().parent
OUT = ROOT / "outputs"


def apply_retry(extracted, results):
    """One retry for rejected records; anything still failing abstains."""
    fixed, log = extracted.copy(), []
    for r in results[results.action == "retry_from_source"].itertuples():
        mask = (fixed.metric == r.metric) & (fixed.financial_year == r.financial_year)
        old = fixed.loc[mask, "value"].iloc[0]
        new = retry_from_source(r.metric, r.financial_year)
        fixed.loc[mask, "value"] = new
        fixed.loc[mask, "raw_value"] = "" if new is None else str(new)
        fixed.loc[mask, "verification_status"] = "unavailable" if new is None else "corrected_by_retry"
        log.append({"metric": r.metric, "financial_year": r.financial_year, "first_value": old,
                    "retry_value": new, "retry_outcome": "abstain" if new is None else "resolved",
                    "first_failure": r.details})
    return fixed, pd.DataFrame(log)


def injected_errors(gold):
    """SIMULATED TEST DATA: corrupt copies of real records; never saved as company data."""
    cases = [  # id, description, metric, year, changes
        ("E1", "digits transposed in total assets", "total_assets", "FY2025-26", {"value": 8608.68}),
        ("E2", "revenue left in lakh but labelled crore", "revenue_from_operations", "FY2025-26",
         {"value": 788707.0}),
        ("E3", "standalone net worth labelled consolidated", "net_worth_reported", "FY2025-26",
         {"value": 3215.0}),
        ("E4", "standalone scope record", "current_assets", "FY2025-26",
         {"statement_scope": "standalone"}),
        ("E5", "ambiguous financial year", "inventories", "FY2025-26", {"financial_year": "2025"}),
        ("E6", "wrong company", "total_equity", "FY2024-25",
         {"company": "Gujarat Narmada Valley Fertilizers & Chemicals Limited"}),
        ("E7", "unsupported unit label", "cash_and_equivalents", "FY2025-26", {"unit": "INR lakh"}),
    ]
    rows = []
    for case_id, description, metric, year, changes in cases:
        bad = gold.copy()
        idx = bad.index[(bad.metric == metric) & (bad.financial_year == year)][0]
        for column, value in changes.items():
            bad.loc[idx, column] = value
        for source_match in (True, False):
            res = validate(bad, source_match=source_match).loc[idx]
            rows.append({"data_type": "INJECTED_TEST_DATA", "case": case_id, "description": description,
                         "metric": metric, "financial_year": year,
                         "source_match_check": "on" if source_match else "off",
                         "outcome": res.outcome, "action": res.action,
                         "checks_failed": res.checks_failed, "detected": res.outcome != "accepted"})
    return pd.DataFrame(rows)


def main():
    OUT.mkdir(exist_ok=True)
    gold = pd.read_csv(ROOT / "data" / "gold_set.csv")

    extracted = extract()
    first = validate(extracted)
    final_data, retry_log = apply_retry(extracted, first)
    final = validate(final_data)

    # normalised_data.csv: final dataset after one retry, with its validation status
    status = final.set_index(["metric", "financial_year"]).outcome
    final_data["validation_outcome"] = [status[(r.metric, r.financial_year)]
                                        for r in final_data.itertuples()]
    final_data["report_page"] = final_data.report_page.astype("Int64")
    final_data.to_csv(ROOT / "data" / "normalised_data.csv", index=False)
    extracted.assign(report_page=extracted.report_page.astype("Int64")).to_csv(
        OUT / "baseline_extraction.csv", index=False)

    first.to_csv(OUT / "validation_first_pass.csv", index=False)
    final.to_csv(OUT / "validation_results.csv", index=False)
    retry_log.to_csv(OUT / "retry_log.csv", index=False)
    disclosure_checks(wide(gold)).to_csv(OUT / "disclosure_checks.csv", index=False)
    injected_errors(gold).to_csv(OUT / "injected_error_results.csv", index=False)

    all_metrics, comparisons = [], {}
    for stage, data, results in (("baseline", extracted, first), ("after_retry", final_data, final)):
        comparisons[stage] = compare(data, gold)
        all_metrics.append(metrics(comparisons[stage], results).assign(stage=stage))
    kappa = pd.DataFrame([{"stage": "all", "metric": "cohens_kappa", "value": None,
                           "definition": "Not calculated: two independent human annotations "
                                         "are not available"}])
    pd.concat(all_metrics + [kappa]).to_csv(OUT / "evaluation_metrics.csv", index=False)
    comparisons["baseline"].to_csv(OUT / "field_comparison_baseline.csv", index=False)
    comparisons["after_retry"].to_csv(OUT / "field_comparison_after_retry.csv", index=False)

    wrong = comparisons["baseline"].query("result == 'wrong'")
    pd.DataFrame([{
        "error": f"note number / wrong line read as value ({r.extracted_value:g} vs {r.gold_value:g})",
        "affected_field": f"{r.metric} {r.financial_year}",
        "error_type": "note-reference capture and repeated-label confusion",
        "likely_source": "'Borrowings' appears twice on p.402, each with a note number before the values",
        "consequence": "debt and leverage badly understated or shifted between years",
        "detected_by": first.set_index(["metric", "financial_year"]).checks_failed[
            (r.metric, r.financial_year)],
        "resolution": "section-aware retry",
    } for r in wrong.itertuples()]).to_csv(OUT / "error_analysis.csv", index=False)

    # Credit score uses gold values that were not rejected by validation.
    checked = validate(gold)
    usable = gold[(checked.outcome != "rejected").values]
    credit_table(wide(usable)).to_csv(OUT / "credit_risk_results.csv", index=False)


if __name__ == "__main__":
    main()
    print("Outputs written to", OUT)
