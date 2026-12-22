# Insurance system

This system answers one question: **who is covered, and what did we pay for
their care?** Its database is `insurance_db`, and it has three tables.

```mermaid
flowchart TB
  PL["<b>plans</b><br/>what they bought"] --> M["<b>members</b><br/>who is covered"]
  M --> C["<b>claims</b><br/>what we were asked to pay"]
```

Each member has one plan and can have many claims. A **claim** is a request
from a hospital for the insurer to pay for a member's care.

## An example

> The insurer received a bill of $18,400 for Kathy Jones's care on February 8.
> It paid $14,200.

The system stores that as one row in `claims`:

| claim_id | member_id | service_date | billed_amount | paid_amount |
|---|---|---|---|---|
| C00007890 | M000884 | 2026-02-08 | 18400.00 | 14200.00 |

`M000884` is Kathy's row in `members`. Nothing in this database says why she
needed care.

## Every column explained

**Patient info?** is "Yes" when a column identifies a person or describes a
specific person's care or coverage. In a real system, those columns need extra
protection. All example values are invented.

Click a table to see its columns.

??? abstract "plans"
    One row for each insurance plan on sale.

    | Column | Type | Meaning in plain English | Example value | Patient info? |
    |---|---|---|---|---|
    | `plan_id` | `VARCHAR(10)` | The unique code for this plan. | PL-02 | No |
    | `plan_name` | `VARCHAR(100)` | The plan's name. | Silver Plan | No |
    | `monthly_premium` | `DECIMAL(10,2)` | What each member's coverage costs per month. | 450.00 | No |
    | `created_at` | `DATETIME2(3)` | When this row was first added, in UTC (universal time). | 2026-01-05 14:30:00.000 | No |
    | `updated_at` | `DATETIME2(3)` | When this row last changed, in UTC. | 2026-01-05 14:30:00.000 | No |

    ??? note "SQL definition: plans"
        ```sql
        --8<-- "sources/insurance/schema.sql:4:10"
        ```

??? abstract "members"
    One row for each person the insurer covers.

    | Column | Type | Meaning in plain English | Example value | Patient info? |
    |---|---|---|---|---|
    | `member_id` | `VARCHAR(10)` | The insurer's own code for this person. The hospital uses a different one. | M000884 | Yes |
    | `first_name` | `VARCHAR(50)` | The member's first name, as the insurer has it. | Kathy | Yes |
    | `last_name` | `VARCHAR(50)` | The member's last name. | Jones | Yes |
    | `birth_date` | `DATE` | The member's date of birth. | 1980-04-12 | Yes |
    | `gender` | `CHAR(1)` | A one-letter code for the member's gender. Can be blank. | F | Yes |
    | `zip_code` | `VARCHAR(10)` | The postal code of the member's home address. Can be blank. | 00001 | Yes |
    | `plan_id` | `VARCHAR(10)` | The member's plan. Matches a row in `plans`. | PL-02 | Yes |
    | `coverage_start` | `DATE` | The first day of coverage. | 2025-01-01 | Yes |
    | `coverage_end` | `DATE` | The last day of coverage. Blank means still covered. | *(blank)* | Yes |
    | `created_at` | `DATETIME2(3)` | When this row was first added, in UTC. | 2026-01-05 14:30:00.000 | No |
    | `updated_at` | `DATETIME2(3)` | When this row last changed, in UTC. | 2026-01-05 14:30:00.000 | No |

    ??? note "SQL definition: members"
        ```sql
        --8<-- "sources/insurance/schema.sql:12:24"
        ```

??? abstract "claims"
    Meant to hold one row for each claim.

    !!! warning "This table deliberately has no rules"
        The database accepts duplicate claims, blanks and members who don't exist.
        This gives the pipeline realistic problems to clean up.

    | Column | Type | Meaning in plain English | Example value | Patient info? |
    |---|---|---|---|---|
    | `claim_id` | `VARCHAR(12)` | The claim's code. Should be unique, but duplicates are possible. | C00007890 | Yes |
    | `member_id` | `VARCHAR(10)` | Whose care it was. Should match a row in `members`, but isn't checked. | M000884 | Yes |
    | `provider_npi` | `CHAR(10)` | The national ID number of the hospital that gave the care. It may be a hospital that Riverbend doesn't own. | 0000000001 | Yes |
    | `service_date` | `DATE` | The day the care began. | 2026-02-08 | Yes |
    | `billed_amount` | `DECIMAL(12,2)` | How much the hospital charged. | 18400.00 | Yes |
    | `paid_amount` | `DECIMAL(12,2)` | How much the insurer paid. | 14200.00 | Yes |
    | `claim_status` | `VARCHAR(10)` | Pending, Paid or Denied. | Paid | Yes |
    | `created_at` | `DATETIME2(3)` | When this row was first added, in UTC. | 2026-02-12 08:00:00.000 | No |
    | `updated_at` | `DATETIME2(3)` | When this row last changed, in UTC. | 2026-03-01 10:30:00.000 | No |

    ??? note "SQL definition: claims"
        ```sql
        --8<-- "sources/insurance/schema.sql:26:38"
        ```
