CREATE SCHEMA billing;
GO

CREATE TABLE billing.facilities (
  facility_code  VARCHAR(10)  NOT NULL PRIMARY KEY,   -- e.g. FAC-01
  facility_name  VARCHAR(100) NOT NULL,               -- billing's own spelling
  created_at     DATETIME2(3) NOT NULL DEFAULT SYSUTCDATETIME(),
  updated_at     DATETIME2(3) NOT NULL DEFAULT SYSUTCDATETIME()
);

CREATE TABLE billing.payers (
  payer_id       VARCHAR(10)  NOT NULL PRIMARY KEY,
  payer_name     VARCHAR(100) NOT NULL,
  payer_type     VARCHAR(20)  NOT NULL,   -- Medicare, Medicaid, Commercial, Self-pay
  created_at     DATETIME2(3) NOT NULL DEFAULT SYSUTCDATETIME(),
  updated_at     DATETIME2(3) NOT NULL DEFAULT SYSUTCDATETIME()
);

CREATE TABLE billing.claim_status (
  status_code    CHAR(1)      NOT NULL PRIMARY KEY,
  description    VARCHAR(30)  NOT NULL
);
INSERT INTO billing.claim_status VALUES ('P','Pending'), ('C','Paid'), ('D','Denied');

-- Deliberately no primary key, foreign keys or checks: lets duplicates and
-- bad rows exist, like many real billing extracts.
CREATE TABLE billing.claims (
  claim_id       VARCHAR(12)   NULL,
  visit_id       VARCHAR(12)   NULL,
  payer_id       VARCHAR(10)   NULL,
  facility_code  VARCHAR(10)   NULL,
  claim_date     DATE          NULL,
  billed_amount  DECIMAL(12,2) NULL,
  paid_amount    DECIMAL(12,2) NULL,
  status_code    CHAR(1)       NULL,
  created_at     DATETIME2(3)  NOT NULL DEFAULT SYSUTCDATETIME(),
  updated_at     DATETIME2(3)  NOT NULL DEFAULT SYSUTCDATETIME()
);

CREATE INDEX ix_claims_updated_at ON billing.claims(updated_at);
CREATE INDEX ix_claims_claim_id   ON billing.claims(claim_id);
