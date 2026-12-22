# Ingestion

Azure Data Factory copies all six tables from both databases into Blob Storage,
which holds them as files. We start each copy by hand, and it takes every row.
Each run adds new files named with the date and time, so older copies are never
overwritten. It also saves each table's row count, so that we can later prove
nothing was lost.

```mermaid
flowchart LR
  H[("Hospital<br/>database")] --> ADF["Azure Data Factory"]
  I[("Insurance<br/>database")] --> ADF
  ADF --> FH["hospital/<br/>3 tables"]
  ADF --> FI["insurance/<br/>3 tables"]
  ADF --> FC["_counts/<br/>row counts"]
```

| Folder | What's in it | Example file |
|---|---|---|
| `hospital/` | One folder each for patients, hospitals and visits | `hospital/visits/2026-12-22T112832.parquet` |
| `insurance/` | One folder each for plans, members and claims | `insurance/claims/2026-12-22T112832.parquet` |
| `_counts/` | The row count of every table at the time of the copy | `_counts/hospital/visits/2026-12-22T112832.parquet` |

Parquet is a compact file format for tables that Snowflake can read directly.
Times are in UTC.
