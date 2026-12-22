# Health data pipeline demo

A demo that copies data from two hospital source systems in Azure SQL into
Snowflake, where it is cleaned up and made ready for a dashboard.

Riverbend Health is a fictional health system. It is not affiliated with any
real organization, and the demo never uses real patient data.

## Documentation

The full explanation is on the docs site. Open it from the website link in this
repository's **About** panel, or read the pages here, starting with
[docs/index.md](docs/index.md).

## What exists today

- Table definitions for the hospital system: [sources/ehr/schema.sql](sources/ehr/schema.sql)
- Table definitions for the billing system: [sources/billing/schema.sql](sources/billing/schema.sql)

The copy into Snowflake comes in later steps.

## Preview the docs on your own computer

On Windows, in PowerShell:

```powershell
python -m venv .venv
.venv\Scripts\python -m pip install "mkdocs-material==9.*" "mkdocs<2"
.venv\Scripts\python -m mkdocs serve
```

Then open <http://127.0.0.1:8000>.
