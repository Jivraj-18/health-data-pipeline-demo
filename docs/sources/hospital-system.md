# Hospital system

This system answers one question: **who came in, when, and why?** Its database
is `hospital_db`, and it has three tables.

```mermaid
flowchart TB
  P["<b>patients</b><br/>who"] --> V["<b>visits</b><br/>when and why"]
  H["<b>hospitals</b><br/>where"] --> V
```

`visits` is the main table. Each visit points to one patient and one hospital.

## An example

> Katherine Jones was admitted to Riverbend General Hospital with pneumonia on
> November 8 and went home on November 10.

The system stores that as one row in `visits`:

| visit_id | patient_id | hospital_id | admit_date | discharge_date | visit_reason |
|---|---|---|---|---|---|
| V00002602 | P001964 | H01 | 2026-11-08 | 2026-11-10 | Pneumonia |

`P001964` is Katherine's row in `patients`, and `H01` is the hospital's row in
`hospitals`. Nothing here says what the stay cost the insurer.

## Every column explained

**Patient info?** is "Yes" when a column identifies a person or describes a
specific person's care. In a real system, those columns need extra protection.
All example values are invented.

Click a table to see its columns.

??? abstract "patients"
    One row for each patient.

    | Column | Type | Meaning in plain English | Example value | Patient info? |
    |---|---|---|---|---|
    | `patient_id` | `VARCHAR(10)` | The hospital system's own code for this person. The insurer uses a different one. | P001964 | Yes |
    | `first_name` | `VARCHAR(50)` | The patient's first name. | Katherine | Yes |
    | `last_name` | `VARCHAR(50)` | The patient's last name. | Jones | Yes |
    | `birth_date` | `DATE` | The patient's date of birth. | 1980-04-12 | Yes |
    | `gender` | `CHAR(1)` | A one-letter code for the patient's gender. Can be blank. | F | Yes |
    | `zip_code` | `VARCHAR(10)` | The postal code of the patient's home address. Can be blank. | 00001 | Yes |
    | `created_at` | `DATETIME2(3)` | When this row was first added, in UTC (universal time). | 2026-09-09 16:34:24.000 | No |
    | `updated_at` | `DATETIME2(3)` | When this row last changed, in UTC. | 2026-09-09 16:34:24.000 | No |

    ??? note "SQL definition: patients"
        ```sql
        --8<-- "sources/hospital/schema.sql:14:23"
        ```

??? abstract "hospitals"
    One row for each hospital.

    | Column | Type | Meaning in plain English | Example value | Patient info? |
    |---|---|---|---|---|
    | `hospital_id` | `VARCHAR(10)` | The hospital system's own code for this hospital. | H01 | No |
    | `npi` | `CHAR(10)` | The hospital's National Provider Identifier, a US-wide ID number that insurers use too. | 9000000001 | No |
    | `hospital_name` | `VARCHAR(100)` | The hospital's full name. | Riverbend General Hospital | No |
    | `city` | `VARCHAR(50)` | The city the hospital is in. | Alderwick | No |
    | `beds` | `INT` | How many beds the hospital has. Can be blank. | 420 | No |
    | `created_at` | `DATETIME2(3)` | When this row was first added, in UTC. | 2023-01-03 09:00:00.000 | No |
    | `updated_at` | `DATETIME2(3)` | When this row last changed, in UTC. | 2023-01-03 09:00:00.000 | No |

    ??? note "SQL definition: hospitals"
        ```sql
        --8<-- "sources/hospital/schema.sql:4:12"
        ```

??? abstract "visits"
    One row for each time a patient receives care at a hospital. The database only
    accepts a visit if its patient and hospital already exist.

    | Column | Type | Meaning in plain English | Example value | Patient info? |
    |---|---|---|---|---|
    | `visit_id` | `VARCHAR(12)` | The unique code for this visit. | V00002602 | Yes |
    | `patient_id` | `VARCHAR(10)` | Who the visit was for. Matches a row in `patients`. | P001964 | Yes |
    | `hospital_id` | `VARCHAR(10)` | Where it took place. Matches a row in `hospitals`. | H01 | Yes |
    | `admit_date` | `DATE` | The day the visit began. | 2026-11-08 | Yes |
    | `discharge_date` | `DATE` | The day the patient left. Blank means still admitted. | 2026-11-10 | Yes |
    | `visit_type` | `VARCHAR(20)` | Inpatient (admitted to a bed), Outpatient (not admitted) or Emergency. | Inpatient | Yes |
    | `visit_reason` | `VARCHAR(100)` | The main reason for the visit. Can be blank. | Pneumonia | Yes |
    | `created_at` | `DATETIME2(3)` | When this row was first added, in UTC. | 2026-11-08 15:38:09.000 | No |
    | `updated_at` | `DATETIME2(3)` | When this row last changed, in UTC, such as when the patient went home. | 2026-11-10 11:16:02.000 | No |

    ??? note "SQL definition: visits"
        ```sql
        --8<-- "sources/hospital/schema.sql:25:35"
        ```
