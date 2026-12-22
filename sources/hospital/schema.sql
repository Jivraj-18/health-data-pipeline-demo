CREATE SCHEMA hospital;
GO

CREATE TABLE hospital.hospitals (
  hospital_id    VARCHAR(10)  NOT NULL PRIMARY KEY,
  npi            CHAR(10)     NOT NULL UNIQUE,   -- national ID, also used by insurers
  hospital_name  VARCHAR(100) NOT NULL,
  city           VARCHAR(50)  NOT NULL,
  beds           INT          NULL,
  created_at     DATETIME2(3) NOT NULL DEFAULT SYSUTCDATETIME(),
  updated_at     DATETIME2(3) NOT NULL DEFAULT SYSUTCDATETIME()
);

CREATE TABLE hospital.patients (
  patient_id     VARCHAR(10)  NOT NULL PRIMARY KEY,
  first_name     VARCHAR(50)  NOT NULL,
  last_name      VARCHAR(50)  NOT NULL,
  birth_date     DATE         NOT NULL,
  gender         CHAR(1)      NULL,
  zip_code       VARCHAR(10)  NULL,
  created_at     DATETIME2(3) NOT NULL DEFAULT SYSUTCDATETIME(),
  updated_at     DATETIME2(3) NOT NULL DEFAULT SYSUTCDATETIME()
);

CREATE TABLE hospital.visits (
  visit_id       VARCHAR(12)  NOT NULL PRIMARY KEY,
  patient_id     VARCHAR(10)  NOT NULL REFERENCES hospital.patients(patient_id),
  hospital_id    VARCHAR(10)  NOT NULL REFERENCES hospital.hospitals(hospital_id),
  admit_date     DATE         NOT NULL,
  discharge_date DATE         NULL,          -- NULL = still admitted
  visit_type     VARCHAR(20)  NOT NULL,      -- Inpatient, Outpatient, Emergency
  visit_reason   VARCHAR(100) NULL,          -- e.g. Pneumonia
  created_at     DATETIME2(3) NOT NULL DEFAULT SYSUTCDATETIME(),
  updated_at     DATETIME2(3) NOT NULL DEFAULT SYSUTCDATETIME()
);

CREATE INDEX ix_patients_updated_at ON hospital.patients(updated_at);
CREATE INDEX ix_visits_updated_at   ON hospital.visits(updated_at);
