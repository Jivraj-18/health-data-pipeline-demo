# Ingestion

Azure Data Factory copies data from both databases into Blob Storage, which
holds it as files. It works in two ways:

- **A full copy** takes every row. We ran it once, at the start.
- **A copy of changes** takes only new and updated rows. While it's switched on,
  it runs every 5 minutes.

```mermaid
flowchart LR
  H[("Hospital<br/>database")] --> ADF["Azure Data Factory"]
  I[("Insurance<br/>database")] --> ADF
  ADF --> F["Files in<br/>Blob Storage"]
  F --> SF["Snowflake loads<br/>them by itself"]
```

## How changes are found

Every row has an `updated_at` time that moves forward whenever the row changes.
Every 5 minutes, Data Factory asks each table which rows changed in the last 5
minutes, and copies only those. If nothing changed, it skips the table.

**The windows overlap by 2 minutes on purpose.** A row can be saved a moment
after its time is set, and could slip between two windows. The overlap catches
it. Some rows are copied twice, and [silver](silver.md) keeps only the newest
version.

**Running a window again is safe.** For the same reason, repeated rows change
nothing. If a run fails, it is tried again automatically.

## What happens next

Nobody has to load the new files. Azure tells Snowflake that a file has arrived,
Snowflake loads it into [bronze](bronze.md), and silver is rebuilt.

## Where the files go

| Folder | What's in it | Example file |
|---|---|---|
| `hospital/` | One folder each for patients, hospitals and visits | `hospital/visits/2026-12-22T112832.parquet` |
| `insurance/` | One folder each for plans, members and claims | `insurance/claims/2026-12-22T112832.parquet` |
| `_counts/` | The row count of every table at the time of a full copy | `_counts/hospital/visits/2026-12-22T112832.parquet` |

Each file is named with a date and time in UTC. Parquet is a compact file format
for tables that Snowflake can read directly.

## Live activity for the demo

A real hospital changes all day. To imitate that, a small program in Azure can
add made-up activity every minute: new visits, discharges, claims, payments and
the occasional new person. It can also add bad claims, to show how they are
caught. It is switched off except during demos.
