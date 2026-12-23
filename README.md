# Health data pipeline demo

A demo that copies data from a hospital system and a health insurance system in
Azure SQL into Snowflake, where the two are cleaned up, linked and made ready
for a dashboard.

Orvendale Health is a fictional health system. It is not affiliated with any
real organization, and the demo never uses real patient data.

## Documentation

The full explanation is on the docs site. Open it from the website link in this
repository's **About** panel, or read the pages here, starting with
[docs/index.md](docs/index.md).

## What exists today

- Table definitions for the hospital system: [sources/hospital/schema.sql](sources/hospital/schema.sql)
- Table definitions for the insurance system: [sources/insurance/schema.sql](sources/insurance/schema.sql)
- A script that fills both with made-up data: [scripts/generate_history.py](scripts/generate_history.py)
- The Data Factory pipeline that copies both into Blob Storage: [adf/](adf), deployed with [scripts/deploy_adf.ps1](scripts/deploy_adf.ps1)
- The SQL that loads the files into Snowflake: [snowflake/](snowflake), which the demo panel runs one stage at a time
- The app for reviewing suggested matches: [streamlit/review_app.py](streamlit/review_app.py)
- The cost dashboard: [streamlit/dashboard_app.py](streamlit/dashboard_app.py)

## Running the demo

Double-click **Start demo panel.cmd**. It opens a page where you fill each stage by
clicking, with live numbers and talking points. Start with **Prepare demo**, which
takes up to 2 minutes and removes everything after the source systems. You then build
the pipeline, the tables and the answers live.

The panel runs only on your own computer. How it works is described in
[panel/API.md](panel/API.md). To rebuild everything from nothing, use its Admin page
and the files in [seed/](seed).

### Without the panel

In PowerShell, signed in with `az login`:

| Command | What it does |
|---|---|
| `scripts\generator.ps1 on` | Starts live activity for 30 minutes. Add `-BadRows` to include bad claims. |
| `scripts\trigger.ps1 on` | Copies changes every 5 minutes, for 30 minutes |
| `scripts\generator.ps1 off` and `scripts\trigger.ps1 off` | Stops both early |
| `scripts\reset_demo.ps1` | The same as Prepare demo, after asking |

Run them with `powershell -ExecutionPolicy Bypass -File <script>`.

## Deploying

The generator is deployed with [scripts/deploy_generator.ps1](scripts/deploy_generator.ps1).
Both apps are deployed with [scripts/deploy_app.py](scripts/deploy_app.py).

## Preview the docs on your own computer

On Windows, in PowerShell:

```powershell
python -m venv .venv
.venv\Scripts\python -m pip install "mkdocs-material==9.*" "mkdocs<2"
.venv\Scripts\python -m mkdocs serve
```

Then open <http://127.0.0.1:8000>.
