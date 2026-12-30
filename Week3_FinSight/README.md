# Week 3 FinSight: Financial Data Reliability and Credit Risk Engine

**Company:** Deepak Nitrite Limited | **Scope:** consolidated | **Unit:** INR crore | **Years:** FY2025-26 and FY2024-25

## Data sources
| Source | Used for |
|---|---|
| Annual Integrated Report 2025-26, text copy (printed pages 164, 402-406, 429-430, 445, 453-454) | all company figures |
| [ICRA rating rationale, 27 August 2026](https://www.icra.in/Rating/GetRationalReportFilePdf?id=145258) | published rating comparison |
| Random numbers, seed 42 | statistics notebook (SIMULATED) and injected errors (TEST DATA) |

No Week 1 extraction was available, so a reference dataset was prepared for this assignment.

## Structure
    data/raw_or_source_data/   page text copied from the annual report
    data/gold_set.csv          reference values transcribed from those pages
    data/normalised_data.csv   extractor output after normalisation and one retry
    src/normalisation.py       numbers, units, years, Pydantic record
    src/extraction.py          rule-based extractor and section-aware retry
    src/validation.py          record checks, accounting identities, disclosure checks
    src/evaluation.py          accuracy, coverage, silent error rate
    src/credit_risk.py         Altman Z'' and sensitivity variants
    run_pipeline.py            regenerates the data and CSV outputs
    build_notebook.py          regenerates the notebook (optional)
    build_report.py            regenerates report.pdf
    notebooks/statistical_analysis.ipynb
    tests/test_core_functions.py
    outputs/                   generated results
    report.pdf

## Run
Python 3.10 or newer.

    pip install -r requirements.txt
    python run_pipeline.py
    python -m pytest -q
    python build_notebook.py    # or open the notebook and Run All
    python build_report.py

## Record outcomes
`accepted`: all checks pass. `flagged`: unavailable value, unusual movement (over 50% year on year), or input to a failed identity. `rejected`: wrong company, scope, unit or year, broken identity, or disagreement with the source line.
Actions: `manual_review`, `retry_from_source` (tried once), `abstain` (value stays empty).

## Verification status and known limitations
* **The gold set was transcribed with AI assistance from a text copy of the report. It has not been checked against the PDF page images and is not an independent human annotation.** Verify it against the PDF before relying on it.
* Page numbers are the printed report page numbers as found in the text copy.
* The extractor and gold set have the same author, and the extractor is written for this report's layout. The accuracy figures say nothing about other reports.
* The `source_match` check re-reads the source with the extractor's own rules, so it cannot catch a mistake in those rules. Accounting identities are the independent check.
* Fields outside any identity (for example inventories) have weaker protection than balance-sheet totals.
* Cohen's kappa is not calculated: there are no two independent annotations.
* A dash for FY2024-25 exceptional items stays "unavailable" in the data; the EBITDA bridge and EBIT sensitivity treat it as nil (stated assumption).
* Altman Z'' is a screening score, not a credit rating or a default probability.

## AI usage disclosure
An AI assistant (Claude) wrote the code, tests, notebook and report draft and transcribed the reference values. The submitter is responsible for verifying them and must be able to explain each component.
