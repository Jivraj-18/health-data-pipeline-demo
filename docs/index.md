# Riverbend Health data pipeline demo

Riverbend Health runs its hospitals on one system and its billing on another.
Each system answers its own questions well, but a question like "how much were
we paid for emergency visits at each hospital?" needs both.

This demo copies data from the two systems into Snowflake, a cloud data
platform, cleans it up, and combines it so that one dashboard can answer
questions like that.

!!! note "Everything here is fictional"
    Riverbend Health is an invented health system. It is not affiliated with
    any real organization, and the demo never uses real patient data.

## The big picture

```mermaid
flowchart TB
  H[Hospital system] --> ADF[Azure Data Factory]
  B[Billing system] --> ADF
  ADF --> BLOB[Blob Storage]
  BLOB --> BR
  subgraph Snowflake
    direction LR
    BR[Bronze] --> SI[Silver] --> GO[Gold]
  end
  GO --> D[Dashboard]
```

| Part | What it does |
|---|---|
| Hospital system | Records hospitals, patients and their visits. |
| Billing system | Records the claims sent to insurers and what was paid. |
| Azure Data Factory | Copies new and changed records out of both systems on a schedule. |
| Blob Storage | Holds the copied files until Snowflake loads them. |
| Bronze | Keeps the data in Snowflake exactly as it arrived. |
| Silver | Holds the cleaned data: duplicates removed, bad rows set aside, names matched. |
| Gold | Holds the combined, business-ready tables. |
| Dashboard | Shows the results to business users. |

## What exists today

Both source databases are running in Azure SQL, and their tables are described
on this site. The tables hold no hospital or billing records yet. Adding
made-up data and building the pipeline come next.

## Where to go next

- [The two source systems](sources/overview.md) explains what each one holds and why they disagree.
- [Settings](settings.md) compares the demo's timings with a real setup.
- [How it's built](how-its-built.md) walks through each step and the reason for it.
