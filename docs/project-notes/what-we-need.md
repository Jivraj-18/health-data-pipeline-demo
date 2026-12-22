# What we need from you

This is what a real organization would need to provide before using this
pipeline on its own systems.

| Need | Why | If not possible |
|---|---|---|
| A reliable "last changed" time (`updated_at`) on every table, kept up to date by your own software | It's how the pipeline finds new and updated rows. | Use a `rowversion` column, a trigger, or SQL Server Change Tracking, which needs primary keys. Each one changes your database, so it needs your approval. |
| A read-only database login for the pipeline | It can read your data but never change it. | Your team exports the tables to files for us. |
| Network access from Data Factory to the databases | It has to reach them to copy anything. | If they're inside a private network, install a small connector (a self-hosted integration runtime) on one of your servers. |
| Advance notice of table changes, such as new or renamed columns | An unexpected change can stop a copy or leave data out. | We check the table designs before each copy, and stop if they changed. |
| A signed agreement covering patient data | It must be in place before any real data is used. | We keep using made-up data. |
| Staff to review suggested matches, and agreement on the match rules | Deciding that two records are the same person is your call. | Only exact matches are used, so some claims stay unlinked. |
| A named contact for each source system | Someone who can answer questions about what the data means. | Questions take longer, and we may have to guess. |
