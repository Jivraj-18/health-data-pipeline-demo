# Settings: demo and production

The demo runs much faster than a real pipeline would, so that you can watch
data move during a short presentation. These are the planned settings. They
take effect as each part of the pipeline is built.

| Setting | Demo | Production | Why they differ |
|---|---|---|---|
| New data appears | Every 1 minute | Not applicable: real systems create their own data | The demo has to generate its own fake activity. |
| Copy changes from the source systems | Every few minutes | Hourly or nightly | Frequent copies cost more and add load to the source systems. |
| Snowflake refresh | 1 minute | 1 hour | Each refresh uses paid computing time. |
| Late-data alert | After 5 minutes | After 2 hours | An alert should allow for the normal gap between copies. |
| Initial load | 90 days of history | Years of history | A small first load keeps the demo quick and cheap. |

In production, a nightly copy would need a longer late-data alert than 2 hours,
because the data is expected only once a day.
