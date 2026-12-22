# Billing system data dictionary

The billing system records what was charged for each visit, who was asked to
pay, and what happened. Its database is `billing_db`, and it has four tables.

!!! warning "Two things to know first"
    **`claims` deliberately has no keys or rules.** The database accepts
    duplicates, blanks and codes that don't exist, like many real billing
    extracts.

    **Billing's facility codes are not hospital IDs.** Billing's `FAC-01` and
    the hospital system's `H001` may be the same building, but neither system
    says so.

**Patient info?** is "Yes" when a column identifies a person or describes a
specific person's care or bills. In a real system, those columns need extra
protection. All example values are invented.

??? info "What the types mean"
    | Type | Meaning |
    |---|---|
    | `VARCHAR(10)` | Text, up to 10 characters |
    | `CHAR(1)` | Text, exactly 1 character |
    | `DECIMAL(12,2)` | An amount with 2 decimal places, up to 12 digits in total |
    | `DATE` | A calendar date |
    | `DATETIME2(3)` | A date and time, to the thousandth of a second |

## facilities

One row for each building that billing sends claims for.

| Column | Type | Meaning in plain English | Example value | Patient info? |
|---|---|---|---|---|
| `facility_code` | `VARCHAR(10)` | Billing's own code for the building. Not the same as `hospital_id`. | FAC-01 | No |
| `facility_name` | `VARCHAR(100)` | The building's name as billing spells it, which may differ from the hospital system. | RIVERBEND GEN HOSP | No |
| `created_at` | `DATETIME2(3)` | When this row was first added, in UTC (universal time). | 2026-01-05 14:30:00.000 | No |
| `updated_at` | `DATETIME2(3)` | When this row last changed, in UTC. | 2026-01-05 14:30:00.000 | No |

??? note "SQL definition: facilities"
    ```sql
    --8<-- "sources/billing/schema.sql:4:9"
    ```

## payers

One row for each organization or group that pays claims.

| Column | Type | Meaning in plain English | Example value | Patient info? |
|---|---|---|---|---|
| `payer_id` | `VARCHAR(10)` | Billing's unique code for this payer. | PAY-03 | No |
| `payer_name` | `VARCHAR(100)` | The payer's name. | Example Health Plan | No |
| `payer_type` | `VARCHAR(20)` | The kind of payer: Medicare, Medicaid, Commercial (private insurance) or Self-pay (the patient). | Commercial | No |
| `created_at` | `DATETIME2(3)` | When this row was first added, in UTC. | 2026-01-05 14:30:00.000 | No |
| `updated_at` | `DATETIME2(3)` | When this row last changed, in UTC. | 2026-01-05 14:30:00.000 | No |

??? note "SQL definition: payers"
    ```sql
    --8<-- "sources/billing/schema.sql:11:17"
    ```

## claim_status

A short list explaining each status code. The setup script fills in its three
rows: `P` is Pending, `C` is Paid and `D` is Denied. Every other table starts
empty.

| Column | Type | Meaning in plain English | Example value | Patient info? |
|---|---|---|---|---|
| `status_code` | `CHAR(1)` | The one-letter code used on claims. | C | No |
| `description` | `VARCHAR(30)` | What the code means. | Paid | No |

??? note "SQL definition: claim_status"
    ```sql
    --8<-- "sources/billing/schema.sql:19:23"
    ```

## claims

Meant to hold one row for each request for payment. Because the table has no
rules, a claim can appear twice, and any column except the two timestamps can
be blank.

| Column | Type | Meaning in plain English | Example value | Patient info? |
|---|---|---|---|---|
| `claim_id` | `VARCHAR(12)` | The claim's code. Should be unique, but duplicates are possible. | C00007890 | Yes |
| `visit_id` | `VARCHAR(12)` | The hospital visit being billed. Should match a visit in the hospital system, but isn't checked. | V00004567 | Yes |
| `payer_id` | `VARCHAR(10)` | Who was asked to pay. Should match a row in `payers`, but isn't checked. | PAY-03 | Yes |
| `facility_code` | `VARCHAR(10)` | Where the visit took place, using billing's code. Should match a row in `facilities`, but isn't checked. | FAC-01 | Yes |
| `claim_date` | `DATE` | The date of the claim. | 2026-02-12 | Yes |
| `billed_amount` | `DECIMAL(12,2)` | How much was charged. | 1250.00 | Yes |
| `paid_amount` | `DECIMAL(12,2)` | How much has been paid. | 980.00 | Yes |
| `status_code` | `CHAR(1)` | Where the claim stands. Should match a row in `claim_status`, but isn't checked. | C | Yes |
| `created_at` | `DATETIME2(3)` | When this row was first added, in UTC. | 2026-02-12 08:00:00.000 | No |
| `updated_at` | `DATETIME2(3)` | When this row last changed, in UTC. The pipeline will use it to find changes. | 2026-03-01 10:30:00.000 | No |

??? note "SQL definition: claims"
    ```sql
    --8<-- "sources/billing/schema.sql:25:38"
    ```

## Indexes

An index helps the database find rows quickly, like the index of a book. These
two help find recently changed claims and look up a claim by its code. They
don't prevent duplicates.

??? note "SQL definition: indexes"
    ```sql
    --8<-- "sources/billing/schema.sql:40:41"
    ```
