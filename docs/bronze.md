# Bronze

Bronze is the first stop in Snowflake. It holds the data exactly as it arrived,
mistakes included, so we can always go back to the original. Each source table
gets its own bronze table, with two extra columns: which file a row came from,
and when it was loaded.

```mermaid
flowchart LR
  B["Files in<br/>Blob Storage"] --> S["Stage<br/>points to the files"]
  subgraph Snowflake
    S --> T["Bronze tables"]
  end
```

| Bronze table | Rows |
|---|---|
| `HOSPITAL_PATIENTS` | 1,980 |
| `HOSPITAL_HOSPITALS` | 6 |
| `HOSPITAL_VISITS` | 5,000 |
| `INSURANCE_MEMBERS` | 1,480 |
| `INSURANCE_PLANS` | 3 |
| `INSURANCE_CLAIMS` | 2,797 |

**Did everything arrive?** After each load, we compare the rows in Snowflake
with the counts saved during the copy. For the first load, all six matched.

**Who loads the files?** Nobody has to. When a file arrives, Azure tells Snowflake,
which loads it by itself, usually within a minute.

**What if we load twice?** Snowflake remembers which files it has loaded and
skips them, so running the load again adds nothing.
