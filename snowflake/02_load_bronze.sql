-- Loads the Parquet files into bronze tables, exactly as they arrived.
--
-- Used only for the first setup, before the pipes existed. Don't run it now: the
-- pipes don't share its memory of loaded files, so a file could load twice.
--
-- Safe to rerun: COPY INTO skips files it has already loaded.
--
-- Every file is a full copy of its table, so after a second pipeline run a
-- bronze table holds two copies. _SOURCE_FILE tells them apart, and later
-- steps must use only the newest.

USE SCHEMA HEALTH_DEMO.BRONZE;

CREATE TABLE IF NOT EXISTS HOSPITAL_HOSPITALS (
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

CREATE TABLE IF NOT EXISTS HOSPITAL_PATIENTS (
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

CREATE TABLE IF NOT EXISTS HOSPITAL_VISITS (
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

CREATE TABLE IF NOT EXISTS INSURANCE_PLANS (
  plan_id          VARCHAR,
  plan_name        VARCHAR,
  monthly_premium  NUMBER(10,2),
  created_at       TIMESTAMP_NTZ(3),
  updated_at       TIMESTAMP_NTZ(3),
  _source_file     VARCHAR,
  _loaded_at       TIMESTAMP_LTZ
);

CREATE TABLE IF NOT EXISTS INSURANCE_MEMBERS (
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

CREATE TABLE IF NOT EXISTS INSURANCE_CLAIMS (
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

-- The row counts taken at the source during each copy
CREATE TABLE IF NOT EXISTS SOURCE_ROW_COUNTS (
  table_name       VARCHAR,
  row_count        NUMBER,
  counted_at       TIMESTAMP_NTZ(3),
  _source_file     VARCHAR,
  _loaded_at       TIMESTAMP_LTZ
);

COPY INTO HOSPITAL_HOSPITALS FROM @LANDING/hospital/hospitals/
  FILE_FORMAT = (TYPE = PARQUET USE_LOGICAL_TYPE = TRUE) MATCH_BY_COLUMN_NAME = CASE_INSENSITIVE
  INCLUDE_METADATA = (_source_file = METADATA$FILENAME, _loaded_at = METADATA$START_SCAN_TIME);

COPY INTO HOSPITAL_PATIENTS FROM @LANDING/hospital/patients/
  FILE_FORMAT = (TYPE = PARQUET USE_LOGICAL_TYPE = TRUE) MATCH_BY_COLUMN_NAME = CASE_INSENSITIVE
  INCLUDE_METADATA = (_source_file = METADATA$FILENAME, _loaded_at = METADATA$START_SCAN_TIME);

COPY INTO HOSPITAL_VISITS FROM @LANDING/hospital/visits/
  FILE_FORMAT = (TYPE = PARQUET USE_LOGICAL_TYPE = TRUE) MATCH_BY_COLUMN_NAME = CASE_INSENSITIVE
  INCLUDE_METADATA = (_source_file = METADATA$FILENAME, _loaded_at = METADATA$START_SCAN_TIME);

COPY INTO INSURANCE_PLANS FROM @LANDING/insurance/plans/
  FILE_FORMAT = (TYPE = PARQUET USE_LOGICAL_TYPE = TRUE) MATCH_BY_COLUMN_NAME = CASE_INSENSITIVE
  INCLUDE_METADATA = (_source_file = METADATA$FILENAME, _loaded_at = METADATA$START_SCAN_TIME);

COPY INTO INSURANCE_MEMBERS FROM @LANDING/insurance/members/
  FILE_FORMAT = (TYPE = PARQUET USE_LOGICAL_TYPE = TRUE) MATCH_BY_COLUMN_NAME = CASE_INSENSITIVE
  INCLUDE_METADATA = (_source_file = METADATA$FILENAME, _loaded_at = METADATA$START_SCAN_TIME);

COPY INTO INSURANCE_CLAIMS FROM @LANDING/insurance/claims/
  FILE_FORMAT = (TYPE = PARQUET USE_LOGICAL_TYPE = TRUE) MATCH_BY_COLUMN_NAME = CASE_INSENSITIVE
  INCLUDE_METADATA = (_source_file = METADATA$FILENAME, _loaded_at = METADATA$START_SCAN_TIME);

COPY INTO SOURCE_ROW_COUNTS FROM @LANDING/_counts/
  FILE_FORMAT = (TYPE = PARQUET USE_LOGICAL_TYPE = TRUE) MATCH_BY_COLUMN_NAME = CASE_INSENSITIVE
  INCLUDE_METADATA = (_source_file = METADATA$FILENAME, _loaded_at = METADATA$START_SCAN_TIME);

-- Did every row arrive? One line per file: source count, loaded count, result
WITH loaded AS (
  SELECT _source_file, COUNT(*) AS n FROM HOSPITAL_HOSPITALS GROUP BY 1
  UNION ALL SELECT _source_file, COUNT(*) FROM HOSPITAL_PATIENTS GROUP BY 1
  UNION ALL SELECT _source_file, COUNT(*) FROM HOSPITAL_VISITS GROUP BY 1
  UNION ALL SELECT _source_file, COUNT(*) FROM INSURANCE_PLANS GROUP BY 1
  UNION ALL SELECT _source_file, COUNT(*) FROM INSURANCE_MEMBERS GROUP BY 1
  UNION ALL SELECT _source_file, COUNT(*) FROM INSURANCE_CLAIMS GROUP BY 1
)
SELECT c.table_name, c.row_count AS source_rows, COALESCE(l.n, 0) AS loaded_rows,
       IFF(c.row_count = COALESCE(l.n, 0), 'match', 'MISMATCH') AS result, c.counted_at
FROM SOURCE_ROW_COUNTS c
LEFT JOIN loaded l ON l._source_file = REPLACE(c._source_file, '_counts/', '')
ORDER BY c.counted_at::DATE, c.table_name;
