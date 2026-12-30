import sys
from pathlib import Path

import pandas as pd
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from src.credit_risk import score_year, z_score, zone            # noqa: E402
from src.normalisation import (FinancialRecord, label_financial_year,   # noqa: E402
                               normalise_number, to_inr_crore)
from src.validation import validate, wide                        # noqa: E402


@pytest.fixture
def gold():
    return pd.read_csv(ROOT / "data" / "gold_set.csv")


def result_for(df, metric, year="FY2025-26"):
    res = validate(df)
    return res[(res.metric == metric) & (res.financial_year == year)].iloc[0]


def change(df, metric, year="FY2025-26", **values):
    bad = df.copy()
    for column, value in values.items():
        bad.loc[(bad.metric == metric) & (bad.financial_year == year), column] = value
    return bad


# --- normalisation ---
def test_commas_and_decimals():
    assert normalise_number("8,680.68") == 8680.68


def test_bracketed_negative():
    assert normalise_number("(55.25)") == -55.25


@pytest.mark.parametrize("marker", ["-", "", "N/A", "nil", "\u2014", None])
def test_missing_markers_stay_missing(marker):
    assert normalise_number(marker) is None


def test_garbage_is_an_error_not_zero():
    with pytest.raises(ValueError):
        normalise_number("12abc")


@pytest.mark.parametrize("value,unit,crore", [(100, "lakh", 1.0), (10, "million", 1.0),
                                              (1, "billion", 100.0), (5e7, "INR", 5.0)])
def test_unit_conversion(value, unit, crore):
    assert to_inr_crore(value, unit) == pytest.approx(crore)


def test_unknown_unit_rejected():
    with pytest.raises(ValueError):
        to_inr_crore(1, "USD million")


@pytest.mark.parametrize("text", ["FY2025-26", "2025-26", "FY26", "As at March 31, 2026"])
def test_year_labels_are_consistent(text):
    assert label_financial_year(text) == ("FY2025-26", False)


@pytest.mark.parametrize("text", ["2025", "current year", "FY2025-27"])
def test_ambiguous_periods_flagged(text):
    assert label_financial_year(text) == (None, True)


def test_schema_rejects_inconsistent_year():
    with pytest.raises(ValueError):
        FinancialRecord(company="X", metric="m", value=1.0, financial_year="2025",
                        statement_scope="consolidated", report_page=1,
                        statement_section="s", verification_status="x")


# --- validation ---
def test_clean_balance_sheet_accepted(gold):
    assert result_for(gold, "total_assets").outcome == "accepted"


def test_broken_balance_sheet_rejected(gold):
    r = result_for(change(gold, "total_assets", value=8608.68), "total_assets")
    assert r.outcome == "rejected" and "balance_sheet" in r.checks_failed


def test_net_worth_mismatch_flagged(gold):
    bad = change(gold, "net_worth_reported", value=3215.0)
    assert "net_worth" in result_for(bad, "net_worth_reported").checks_failed


def test_ebitda_bridge(gold):
    bad = change(gold, "ebitda_reported", value=900.0)
    res = validate(bad, source_match=False)
    r = res[(res.metric == "ebitda_reported") & (res.financial_year == "FY2025-26")].iloc[0]
    assert r.outcome == "flagged" and "ebitda_ebit_bridge" in r.checks_failed


@pytest.mark.parametrize("column,value,check", [
    ("statement_scope", "standalone", "scope"), ("unit", "INR lakh", "unit"),
    ("company", "GNFC", "company"), ("financial_year", "FY2019-20", "financial_year")])
def test_context_mismatches_rejected(gold, column, value, check):
    bad = gold.copy()
    bad.loc[0, column] = value
    r = validate(bad).loc[0]
    assert r.outcome == "rejected" and check in r.checks_failed


def test_missing_value_abstains(gold):
    r = result_for(gold, "ebit_reported")
    assert r.outcome == "flagged" and r.action == "abstain"


# --- credit risk ---
def test_z_score_hand_example():
    r = z_score(50, 30, 100, 40, 10, 60, 40)
    assert r["Z"] == pytest.approx(6.56 * .2 + 3.26 * .4 + 6.72 * .1 + 1.05 * 1.5)


@pytest.mark.parametrize("z,name", [(2.61, "Safe"), (2.6, "Grey"), (1.1, "Grey"), (1.09, "Distress")])
def test_zone_boundaries(z, name):
    assert zone(z) == name


def test_missing_input_is_not_computed(gold):
    data = wide(gold)["FY2025-26"]
    del data["retained_earnings"]
    assert score_year(data)["zone"] == "Not computable"
