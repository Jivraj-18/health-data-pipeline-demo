# Costs

**All figures are estimates**, in US dollars, from December 2026. For your own
numbers, use the [Azure pricing calculator](https://azure.microsoft.com/pricing/calculator/)
before you build, and **Cost analysis** in the Azure portal once it's running.

| Item | Demo cost | What drives it at scale | How we control it |
|---|---|---|---|
| Azure SQL | $0 within the free monthly limit, about 55 hours awake for each database | How long the databases are awake, and their size | They sleep after 60 idle minutes, and go offline at the limit instead of charging. |
| Data Factory | About $0.11 per full copy, and $0.40 to $0.60 an hour while copying changes | The number of copies, then data volume | Tables with no changes are skipped. The trigger is off except during demos. |
| Live generator (Azure Functions) | About $0, within the free monthly allowance | How often it runs | Off except during demos |
| Automatic loading and rebuilding in Snowflake | A few cents an hour | How often new files arrive | Runs only when there is something new |
| Blob Storage | Under $0.01 a month | How much is stored, and for how long | Files are small and compressed. |
| Snowflake computing | About 0.5 credits on the day we built it, roughly $1 to $1.50 | How long the warehouse runs, and its size | Smallest size, with auto-suspend at 60 seconds. |
| Snowflake storage | Close to $0, for less than 1 MB | How much is stored | Silver is rebuilt, not piled up. |

## One hour of live demo

| Part | Estimated cost |
|---|---|
| Data Factory, 12 windows | $0.40 to $0.60 |
| Loading and rebuilding in Snowflake | Under $0.25 |
| Dashboard left open, refreshing every minute | $2 to $3 |
| Azure SQL | $0, but uses about 2 of the 55 free hours, because the databases stay awake for an hour afterwards |

**Live mode turns itself off** after 30 minutes. Left on, it would use up the
databases' free hours in just over two days.

## Data Factory in more detail

| If we ran the full copy | Estimated cost |
|---|---|
| Once | $0.11 |
| Once a day | About $3.40 a month |
| Every 5 minutes, left on | **About $33 a day** |

| If we copy only changes | Estimated cost |
|---|---|
| One window with changes | $0.03 to $0.05 |
| One window with no changes | About $0.01 |
| Every 5 minutes, left on | **About $10 to $14 a day** |

A run makes 12 copies, and each is billed for at least one minute even if it
takes seconds. So at demo size, the cost follows the **number of copies**, not the
amount of data. At real scale, data volume matters too, and copying only the
changes saves money.

## Keeping costs down

- **A budget alert** emails us as Azure spending approaches $10 a month. It warns,
  but doesn't stop anything.
- **Live mode stops by itself.** Preparing the demo also turns it off.
- **Close the demo panel after live mode.** While live mode is on, the panel reads
  Snowflake every 30 seconds.
- **Close the review app and the dashboard after each demo.** They use the
  Snowflake warehouse while they're open, and the dashboard refreshes itself every
  minute.
- **Keep the warehouse's auto-suspend at 60 seconds.**
