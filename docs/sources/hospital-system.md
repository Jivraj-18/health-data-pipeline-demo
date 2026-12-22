# Hospital system data dictionary

The hospital system records where care happens, who receives it, and when. Its
database is `ehr_db`, and it has three tables.

**Patient info?** is "Yes" when a column identifies a person or describes a
specific person's care. In a real system, those columns need extra protection.
All example values are invented.

??? info "What the types mean"
    | Type | Meaning |
    |---|---|
    | `VARCHAR(10)` | Text, up to 10 characters |
    | `CHAR(1)` | Text, exactly 1 character |
    | `INT` | A whole number |
    | `DATE` | A calendar date |
    | `DATETIME2(3)` | A date and time, to the thousandth of a second |

## hospitals

One row for each hospital.

| Column | Type | Meaning in plain English | Example value | Patient info? |
|---|---|---|---|---|
| `hospital_id` | `VARCHAR(10)` | The hospital system's own code for this hospital. Billing uses different codes. | H001 | No |
| `hospital_name` | `VARCHAR(100)` | The hospital's full name. | Riverbend General Hospital | No |
| `city` | `VARCHAR(50)` | The city the hospital is in. | Maple Falls | No |
| `beds` | `INT` | How many beds the hospital has. Can be blank if unknown. | 250 | No |
| `created_at` | `DATETIME2(3)` | When this row was first added, in UTC (universal time). | 2026-01-05 14:30:00.000 | No |
| `updated_at` | `DATETIME2(3)` | When this row last changed, in UTC. | 2026-01-05 14:30:00.000 | No |

??? note "SQL definition: hospitals"
    ```sql
    --8<-- "sources/ehr/schema.sql:4:11"
    ```

## patients

One row for each patient.

| Column | Type | Meaning in plain English | Example value | Patient info? |
|---|---|---|---|---|
| `patient_id` | `VARCHAR(10)` | The hospital system's unique code for this patient. | P000123 | Yes |
| `first_name` | `VARCHAR(50)` | The patient's first name. | Sample | Yes |
| `last_name` | `VARCHAR(50)` | The patient's last name. | Patient | Yes |
| `birth_date` | `DATE` | The patient's date of birth. | 1980-04-12 | Yes |
| `gender` | `CHAR(1)` | A one-letter code for the patient's gender. Can be blank. | F | Yes |
| `zip_code` | `VARCHAR(10)` | The postal code of the patient's home address. Can be blank. | 00000 | Yes |
| `created_at` | `DATETIME2(3)` | When this row was first added, in UTC. | 2026-01-05 14:30:00.000 | No |
| `updated_at` | `DATETIME2(3)` | When this row last changed, in UTC. The pipeline will use it to find changes. | 2026-02-10 09:15:00.000 | No |

??? note "SQL definition: patients"
    ```sql
    --8<-- "sources/ehr/schema.sql:13:22"
    ```

## visits

One row for each time a patient receives care at a hospital. The database only
accepts a visit if its patient and hospital already exist.

| Column | Type | Meaning in plain English | Example value | Patient info? |
|---|---|---|---|---|
| `visit_id` | `VARCHAR(12)` | The unique code for this visit. Billing puts it on the claim. | V00004567 | Yes |
| `patient_id` | `VARCHAR(10)` | Who the visit was for. Matches a row in `patients`. | P000123 | Yes |
| `hospital_id` | `VARCHAR(10)` | Where the visit took place. Matches a row in `hospitals`. | H001 | Yes |
| `admit_date` | `DATE` | The day the visit began. | 2026-02-08 | Yes |
| `discharge_date` | `DATE` | The day the patient left. Blank means still admitted. | 2026-02-10 | Yes |
| `visit_type` | `VARCHAR(20)` | The kind of visit: Inpatient (admitted to a bed), Outpatient (not admitted) or Emergency. | Inpatient | Yes |
| `created_at` | `DATETIME2(3)` | When this row was first added, in UTC. | 2026-02-08 11:20:00.000 | No |
| `updated_at` | `DATETIME2(3)` | When this row last changed, in UTC, such as when the patient went home. | 2026-02-10 16:45:00.000 | No |

??? note "SQL definition: visits"
    ```sql
    --8<-- "sources/ehr/schema.sql:24:33"
    ```

## Indexes

An index helps the database find rows quickly, like the index of a book. These
two help the pipeline find recently changed patients and visits.

??? note "SQL definition: indexes"
    ```sql
    --8<-- "sources/ehr/schema.sql:35:36"
    ```
