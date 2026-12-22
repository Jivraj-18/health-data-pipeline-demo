CREATE SCHEMA insurance;
GO

CREATE TABLE insurance.plans (
  plan_id          VARCHAR(10)   NOT NULL PRIMARY KEY,
  plan_name        VARCHAR(100)  NOT NULL,
  monthly_premium  DECIMAL(10,2) NOT NULL,
  created_at       DATETIME2(3)  NOT NULL DEFAULT SYSUTCDATETIME(),
  updated_at       DATETIME2(3)  NOT NULL DEFAULT SYSUTCDATETIME()
);

CREATE TABLE insurance.members (
  member_id        VARCHAR(10)   NOT NULL PRIMARY KEY,   -- not the hospital's patient_id
  first_name       VARCHAR(50)   NOT NULL,
  last_name        VARCHAR(50)   NOT NULL,
  birth_date       DATE          NOT NULL,
  gender           CHAR(1)       NULL,
  zip_code         VARCHAR(10)   NULL,
  plan_id          VARCHAR(10)   NOT NULL REFERENCES insurance.plans(plan_id),
  coverage_start   DATE          NOT NULL,
  coverage_end     DATE          NULL,                   -- NULL = still covered
  created_at       DATETIME2(3)  NOT NULL DEFAULT SYSUTCDATETIME(),
  updated_at       DATETIME2(3)  NOT NULL DEFAULT SYSUTCDATETIME()
);

-- Deliberately no primary key, foreign keys or checks: lets duplicates and
-- bad rows exist, so the pipeline has something to clean up.
CREATE TABLE insurance.claims (
  claim_id         VARCHAR(12)   NULL,
  member_id        VARCHAR(10)   NULL,
  provider_npi     CHAR(10)      NULL,                   -- national ID of the hospital
  service_date     DATE          NULL,
  billed_amount    DECIMAL(12,2) NULL,
  paid_amount      DECIMAL(12,2) NULL,
  claim_status     VARCHAR(10)   NULL,                   -- Pending, Paid, Denied
  created_at       DATETIME2(3)  NOT NULL DEFAULT SYSUTCDATETIME(),
  updated_at       DATETIME2(3)  NOT NULL DEFAULT SYSUTCDATETIME()
);

CREATE INDEX ix_members_updated_at ON insurance.members(updated_at);
CREATE INDEX ix_claims_updated_at  ON insurance.claims(updated_at);
CREATE INDEX ix_claims_claim_id    ON insurance.claims(claim_id);
