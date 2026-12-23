-- The bronze tables: one for each source table, holding the data exactly as it
-- arrived. The pipes in 07_pipes.sql fill them.
--
-- _SOURCE_FILE says which file a row came from, and _LOADED_AT when it was loaded.

CREATE TABLE IF NOT EXISTS HEALTH_DEMO.BRONZE.HOSPITAL_HOSPITALS (
  hospital_id    VARCHAR,
  npi            VARCHAR,
  hospital_name  VARCHAR,
  city           VARCHAR,
  beds           NUMBER,
  created_at     TIMESTAMP_NTZ(3),
  updated_at     TIMESTAMP_NTZ(3),
  _source_file   VARCHAR,
  _loaded_at     TIMESTAMP_LTZ
);

CREATE TABLE IF NOT EXISTS HEALTH_DEMO.BRONZE.HOSPITAL_PATIENTS (
  patient_id     VARCHAR,
  first_name     VARCHAR,
  last_name      VARCHAR,
  birth_date     DATE,
  gender         VARCHAR,
  zip_code       VARCHAR,
  created_at     TIMESTAMP_NTZ(3),
  updated_at     TIMESTAMP_NTZ(3),
  _source_file   VARCHAR,
  _loaded_at     TIMESTAMP_LTZ
);

CREATE TABLE IF NOT EXISTS HEALTH_DEMO.BRONZE.HOSPITAL_VISITS (
  visit_id       VARCHAR,
  patient_id     VARCHAR,
  hospital_id    VARCHAR,
  admit_date     DATE,
  discharge_date DATE,
  visit_type     VARCHAR,
  visit_reason   VARCHAR,
  created_at     TIMESTAMP_NTZ(3),
  updated_at     TIMESTAMP_NTZ(3),
  _source_file   VARCHAR,
  _loaded_at     TIMESTAMP_LTZ
);

CREATE TABLE IF NOT EXISTS HEALTH_DEMO.BRONZE.INSURANCE_PLANS (
  plan_id          VARCHAR,
  plan_name        VARCHAR,
  monthly_premium  NUMBER(10,2),
  created_at       TIMESTAMP_NTZ(3),
  updated_at       TIMESTAMP_NTZ(3),
  _source_file     VARCHAR,
  _loaded_at       TIMESTAMP_LTZ
);

CREATE TABLE IF NOT EXISTS HEALTH_DEMO.BRONZE.INSURANCE_MEMBERS (
  member_id        VARCHAR,
  first_name       VARCHAR,
  last_name        VARCHAR,
  birth_date       DATE,
  gender           VARCHAR,
  zip_code         VARCHAR,
  plan_id          VARCHAR,
  coverage_start   DATE,
  coverage_end     DATE,
  created_at       TIMESTAMP_NTZ(3),
  updated_at       TIMESTAMP_NTZ(3),
  _source_file     VARCHAR,
  _loaded_at       TIMESTAMP_LTZ
);

CREATE TABLE IF NOT EXISTS HEALTH_DEMO.BRONZE.INSURANCE_CLAIMS (
  claim_id         VARCHAR,
  member_id        VARCHAR,
  provider_npi     VARCHAR,
  service_date     DATE,
  billed_amount    NUMBER(12,2),
  paid_amount      NUMBER(12,2),
  claim_status     VARCHAR,
  created_at       TIMESTAMP_NTZ(3),
  updated_at       TIMESTAMP_NTZ(3),
  _source_file     VARCHAR,
  _loaded_at       TIMESTAMP_LTZ
);

-- The row counts taken at the source during each full copy
CREATE TABLE IF NOT EXISTS HEALTH_DEMO.BRONZE.SOURCE_ROW_COUNTS (
  table_name       VARCHAR,
  row_count        NUMBER,
  counted_at       TIMESTAMP_NTZ(3),
  _source_file     VARCHAR,
  _loaded_at       TIMESTAMP_LTZ
);
