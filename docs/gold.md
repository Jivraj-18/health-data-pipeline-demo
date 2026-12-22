# Gold

Gold answers business questions. It joins the hospital's records to the
insurer's, so one row can show why someone was admitted and what it cost. It has
no names, birth dates, ZIP codes, or patient and member codes, because business
users don't need them.

## The answer

**What do members' pneumonia stays cost?**

| Inpatient stays | Total paid | Average paid per paid stay | Denial rate | Average nights |
|---|---|---|---|---|
| 154 | $2,191,136 | $18,889 | 18.9% | 4.4 |

These numbers are from made-up data, before anyone has reviewed the suggested
matches. Up to 10 more pneumonia stays may be added once the 70 people waiting
are reviewed.

## What the words mean

| Term | Meaning |
|---|---|
| **Inpatient stay** | A visit where the patient was admitted to a bed. Emergency and outpatient visits aren't included. |
| **Total paid** | What the insurer paid. A denied claim counts as $0. |
| **Average paid per paid stay** | Total paid, divided by the stays that were paid. |
| **Denial rate** | Denied stays, divided by paid and denied stays together. |
| **Awaiting payment decision** | The insurer hasn't decided yet. These stays are counted separately, and left out of the dollars and the denial rate. |
| **Awaiting person review** | We aren't yet sure who the claim is for. These claims aren't in any total. |

## The dashboard

The dashboard shows when its data was loaded, and refreshes itself every minute
while it's open. During a live demo, a change at the source takes about 5 minutes
to appear. It has two pages:

- **Answers** shows the numbers above for any reason, then compares reasons,
  hospitals and months. September and December are marked as partial months,
  because the data doesn't cover every day.
- **Can you trust this?** shows that every row is accounted for, how many people
  were matched, and how much of the money is linked to a visit.

## What's inside

| Gold view | One row for each |
|---|---|
| `STAY_COSTS` | Visit linked to a claim |
| `COST_BY_REASON` | Reason |
| `COST_BY_REASON_HOSPITAL` | Reason and hospital |
| `COST_BY_HOSPITAL_MONTH` | Hospital and month |
| `AWAITING_REVIEW` | Reason, for stays that may be added after review |
| `DATA_TRUST` | Check |

The cost views also separate inpatient, emergency and outpatient visits, so other
questions can be asked later. They update as soon as silver is rebuilt.
