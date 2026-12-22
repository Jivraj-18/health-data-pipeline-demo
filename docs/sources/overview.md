---
hide:
  - toc # gives the table diagram more room
---

# The two source systems

A source system is where data is first recorded. This demo has two, and each
has its own database.

| | Hospital system | Billing system |
|---|---|---|
| **Used by** | Hospital staff | The billing office |
| **Records** | Hospitals, patients and visits | Claims, payers and payment status |
| **Database** | `ehr_db` | `billing_db` |
| **Data dictionary** | [Hospital system](hospital-system.md) | [Billing system](billing-system.md) |

"EHR" stands for electronic health record, the usual name for a hospital's
main patient system. A **claim** is a request for payment for a visit. A
**payer** is whoever is asked to pay it, such as an insurer or the patient.

## Why they don't agree

**They identify hospitals differently.** The hospital system might call a
building `H001`, "Riverbend General Hospital". Billing might call the same
building `FAC-01`, "RIVERBEND GEN HOSP". Nothing in either system says these
are the same place, so the pipeline will need a list that matches them up.

**The claims table has no rules.** The hospital system rejects a visit for a
patient who doesn't exist. Billing's `claims` table accepts anything: the same
claim twice, a claim with no visit, or a status code that means nothing. This
is deliberate. Many real billing extracts look like this, and the pipeline has
to handle it.

**They are separate databases.** Billing stores a visit number on each claim,
but it can't check that the visit exists in the hospital system.

## How the tables connect

```mermaid
erDiagram
  patients ||--o{ visits : "patient_id"
  hospitals ||--o{ visits : "hospital_id"
  visits |o..o{ claims : "visit_id"
  facilities |o..o{ claims : "facility_code"
  payers |o..o{ claims : "payer_id"
  claim_status |o..o{ claims : "status_code"

  hospitals {
    VARCHAR hospital_id PK
    VARCHAR hospital_name
    VARCHAR city
    INT beds
    DATETIME2 created_at
    DATETIME2 updated_at
  }
  patients {
    VARCHAR patient_id PK
    VARCHAR first_name
    VARCHAR last_name
    DATE birth_date
    CHAR gender
    VARCHAR zip_code
    DATETIME2 created_at
    DATETIME2 updated_at
  }
  visits {
    VARCHAR visit_id PK
    VARCHAR patient_id FK
    VARCHAR hospital_id FK
    DATE admit_date
    DATE discharge_date
    VARCHAR visit_type
    DATETIME2 created_at
    DATETIME2 updated_at
  }
  facilities {
    VARCHAR facility_code PK
    VARCHAR facility_name
    DATETIME2 created_at
    DATETIME2 updated_at
  }
  payers {
    VARCHAR payer_id PK
    VARCHAR payer_name
    VARCHAR payer_type
    DATETIME2 created_at
    DATETIME2 updated_at
  }
  claim_status {
    CHAR status_code PK
    VARCHAR description
  }
  claims {
    VARCHAR claim_id
    VARCHAR visit_id
    VARCHAR payer_id
    VARCHAR facility_code
    DATE claim_date
    DECIMAL billed_amount
    DECIMAL paid_amount
    CHAR status_code
    DATETIME2 created_at
    DATETIME2 updated_at
  }
```

**How to read it**

- Each box is a table, and each line inside a box is a column.
- `PK` (primary key) marks the column that uniquely identifies each row. `FK`
  (foreign key) marks a column that must match a row in another table.
- The forked end of a line means "many": one patient can have many visits.
- A **solid** line is enforced by the database. A **dashed** line is only
  intended: nothing stops a claim from breaking it.
- `hospitals` and `facilities` describe the same buildings but have no line
  between them, because the two systems share no common code.
