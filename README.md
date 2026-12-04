# Indian E-Commerce Transaction Analysis Capstone

This repository contains a read-only raw-data workflow, a chunked cleaning pipeline, a narrative EDA notebook, generated charts, and Phase 6 analytical audit and stakeholder reports. The cleaned 2,000,000-row CSV is the current analytical source; Parquet is optional when PyArrow is available.

## Setup

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
# Optional: only if a Parquet file is needed
python -m pip install -r requirements-parquet.txt
```

Keep the original input at `data/raw/ecommerce-transactions-raw.csv`. Never edit it. Check CLI options before processing:

```powershell
python scripts/profile_dataset.py --help
python scripts/data_cleaning.py --help
python scripts/eda_analysis.py --help
python scripts/phase6_reporting.py --help
```

## Reproduce the project

Profile the immutable raw CSV (this writes a summary JSON, not to the source file):

```powershell
python scripts/profile_dataset.py --input data/raw/ecommerce-transactions-raw.csv --output reports/data-profile-summary.json --chunk-size 100000
```

Run the cleaning pipeline (use `--skip-parquet` for the CSV-only workflow; PyArrow is an optional install):

```powershell
python scripts/data_cleaning.py --input data/raw/ecommerce-transactions-raw.csv --output-dir . --chunk-size 50000 --skip-parquet
```

Run the chunked EDA and execute the notebook, which embeds the actual analysis outputs:

```powershell
python scripts/eda_analysis.py --input data/processed/ecommerce-transactions-cleaned.csv --output-dir . --chunk-size 75000
python scripts/execute_notebook.py --notebook notebooks/capstone-eda.ipynb
```

Run the independent audit, recommendations, and PDFs:

```powershell
python scripts/phase6_reporting.py --input data/processed/ecommerce-transactions-cleaned.csv --raw-input data/raw/ecommerce-transactions-raw.csv --output-dir . --chunk-size 100000
```

Validate cleaning fixtures and script syntax:

```powershell
python -m pytest -q
# If pytest is not installed, the fixture suite also runs with:
python -m unittest discover -s tests -v
python -m py_compile scripts/profile_dataset.py scripts/data_cleaning.py scripts/eda_analysis.py scripts/execute_notebook.py scripts/phase6_reporting.py
```

Phase 6 produces `reports/eda/analytical-audit.md`, `reports/business-recommendations.csv`, `reports/business-impact-analysis.md`, `reports/eda-report.pdf` (six pages), and `reports/executive-summary.pdf` (one page). Dataset placement and non-commit rules are documented in `data/README.md`. Architecture is described in `docs/PROJECT_ARCHITECTURE.md`; submission status is in `FINAL_SUBMISSION_CHECKLIST.md`. See `IMPLEMENTATION_STATUS.md` and `AGENTS.md` for project status and integrity rules.

## Metric guardrails

Revenue is eligible derived transaction value, ex-GST and before refunds; it is not profit. Return flag and order status disagree and must be reported separately pending source-system reconciliation. Delivery durations exclude missing/early dates; no SLA exists. Savings and growth amounts are explicitly labeled scenarios, not forecasts or realized outcomes.
