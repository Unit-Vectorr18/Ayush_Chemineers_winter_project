"""Task 3: compare extracted values with the gold set."""
import pandas as pd

TOL = 0.005


def compare(extracted: pd.DataFrame, gold: pd.DataFrame) -> pd.DataFrame:
    m = gold[["metric", "financial_year", "value", "report_page"]].rename(
        columns={"value": "gold_value", "report_page": "gold_page"}).merge(
        extracted[["metric", "financial_year", "value"]].rename(columns={"value": "extracted_value"}),
        on=["metric", "financial_year"], how="left")

    def status(r):
        has_gold, answered = pd.notna(r.gold_value), pd.notna(r.extracted_value)
        if not answered:
            return "missed" if has_gold else "correct_abstention"
        if has_gold and abs(r.gold_value - r.extracted_value) <= TOL:
            return "correct"
        return "wrong"

    m["result"] = m.apply(status, axis=1)
    return m


def metrics(comparison: pd.DataFrame, validation: pd.DataFrame) -> pd.DataFrame:
    """Definitions are stored with each number so they can be audited.

    Scored fields are those with a gold value. A silent error is a wrong answer
    that the validation layer marked 'accepted'.
    """
    scored = comparison[comparison.gold_value.notna()]
    answered = comparison[comparison.extracted_value.notna()]
    wrong = comparison[comparison.result == "wrong"]
    outcome = validation.set_index(["metric", "financial_year"]).outcome
    silent = sum(outcome.get((r.metric, r.financial_year)) == "accepted" for r in wrong.itertuples())
    correct = int((scored.result == "correct").sum())
    answered_scored = int(scored.extracted_value.notna().sum())
    rows = [
        ("gold_fields", len(scored), "", "fields with a verified gold value"),
        ("overall_accuracy", correct, len(scored), "correct / gold fields"),
        ("coverage", answered_scored, len(scored), "answered / gold fields"),
        ("accuracy_on_answered", correct, len(answered), "correct / answered fields"),
        ("silent_error_rate", silent, len(answered), "wrong AND accepted / answered fields"),
    ]
    return pd.DataFrame([{"metric": n, "numerator": a, "denominator": b,
                          "value": a if b == "" else round(a / b, 4), "definition": d}
                         for n, a, b, d in rows])
