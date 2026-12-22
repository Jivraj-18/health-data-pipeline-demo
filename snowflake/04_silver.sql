-- Silver: cleaned data, matched people, and claims linked to visits.
--
-- Run this file once to set up, then rebuild silver at any time with:
--   CALL HEALTH_DEMO.SILVER.BUILD();
--
-- The build only reads BRONZE and REVIEW. It writes only to SILVER.

CREATE SCHEMA IF NOT EXISTS HEALTH_DEMO.SILVER;

-- =============================================================================
-- 1. Check every bronze row
--
-- Each view shows all the rows of one bronze table plus a REASON:
--   NULL          the row is good
--   'superseded'  a newer version of the row arrived in another file
--   'duplicate'   the same key appears more than once in the same file
--   other text    what is wrong with the row
--
-- The newest version of a row is the one with the latest updated_at, then the
-- latest load. This works for full copies and for files of changed rows only.
-- =============================================================================

CREATE OR REPLACE VIEW HEALTH_DEMO.SILVER.CHECKED_HOSPITALS AS
WITH ranked AS (
  SELECT *,
    ROW_NUMBER() OVER (PARTITION BY hospital_id ORDER BY updated_at DESC, _loaded_at DESC, _source_file DESC) AS _version,
    FIRST_VALUE(_source_file) OVER (PARTITION BY hospital_id ORDER BY updated_at DESC, _loaded_at DESC, _source_file DESC) AS _newest_file
  FROM HEALTH_DEMO.BRONZE.HOSPITAL_HOSPITALS
)
SELECT *, CASE
    WHEN hospital_id IS NULL THEN 'missing hospital_id'
    WHEN _version > 1 AND _source_file = _newest_file THEN 'duplicate'
    WHEN _version > 1 THEN 'superseded'
  END AS reason
FROM ranked;

CREATE OR REPLACE VIEW HEALTH_DEMO.SILVER.CHECKED_PATIENTS AS
WITH ranked AS (
  SELECT *,
    ROW_NUMBER() OVER (PARTITION BY patient_id ORDER BY updated_at DESC, _loaded_at DESC, _source_file DESC) AS _version,
    FIRST_VALUE(_source_file) OVER (PARTITION BY patient_id ORDER BY updated_at DESC, _loaded_at DESC, _source_file DESC) AS _newest_file
  FROM HEALTH_DEMO.BRONZE.HOSPITAL_PATIENTS
)
SELECT *, CASE
    WHEN patient_id IS NULL THEN 'missing patient_id'
    WHEN _version > 1 AND _source_file = _newest_file THEN 'duplicate'
    WHEN _version > 1 THEN 'superseded'
  END AS reason
FROM ranked;

CREATE OR REPLACE VIEW HEALTH_DEMO.SILVER.CHECKED_VISITS AS
WITH ranked AS (
  SELECT *,
    ROW_NUMBER() OVER (PARTITION BY visit_id ORDER BY updated_at DESC, _loaded_at DESC, _source_file DESC) AS _version,
    FIRST_VALUE(_source_file) OVER (PARTITION BY visit_id ORDER BY updated_at DESC, _loaded_at DESC, _source_file DESC) AS _newest_file
  FROM HEALTH_DEMO.BRONZE.HOSPITAL_VISITS
)
SELECT r.*, CASE
    WHEN r.visit_id IS NULL THEN 'missing visit_id'
    WHEN r._version > 1 AND r._source_file = r._newest_file THEN 'duplicate'
    WHEN r._version > 1 THEN 'superseded'
    WHEN p.patient_id IS NULL THEN 'unknown patient'
    WHEN h.hospital_id IS NULL THEN 'unknown hospital'
    WHEN r.discharge_date < r.admit_date THEN 'ends before it begins'
  END AS reason
FROM ranked r
LEFT JOIN HEALTH_DEMO.SILVER.CHECKED_PATIENTS p ON p.patient_id = r.patient_id AND p.reason IS NULL
LEFT JOIN HEALTH_DEMO.SILVER.CHECKED_HOSPITALS h ON h.hospital_id = r.hospital_id AND h.reason IS NULL;

CREATE OR REPLACE VIEW HEALTH_DEMO.SILVER.CHECKED_PLANS AS
WITH ranked AS (
  SELECT *,
    ROW_NUMBER() OVER (PARTITION BY plan_id ORDER BY updated_at DESC, _loaded_at DESC, _source_file DESC) AS _version,
    FIRST_VALUE(_source_file) OVER (PARTITION BY plan_id ORDER BY updated_at DESC, _loaded_at DESC, _source_file DESC) AS _newest_file
  FROM HEALTH_DEMO.BRONZE.INSURANCE_PLANS
)
SELECT *, CASE
    WHEN plan_id IS NULL THEN 'missing plan_id'
    WHEN _version > 1 AND _source_file = _newest_file THEN 'duplicate'
    WHEN _version > 1 THEN 'superseded'
  END AS reason
FROM ranked;

CREATE OR REPLACE VIEW HEALTH_DEMO.SILVER.CHECKED_MEMBERS AS
WITH ranked AS (
  SELECT *,
    ROW_NUMBER() OVER (PARTITION BY member_id ORDER BY updated_at DESC, _loaded_at DESC, _source_file DESC) AS _version,
    FIRST_VALUE(_source_file) OVER (PARTITION BY member_id ORDER BY updated_at DESC, _loaded_at DESC, _source_file DESC) AS _newest_file
  FROM HEALTH_DEMO.BRONZE.INSURANCE_MEMBERS
)
SELECT r.*, CASE
    WHEN r.member_id IS NULL THEN 'missing member_id'
    WHEN r._version > 1 AND r._source_file = r._newest_file THEN 'duplicate'
    WHEN r._version > 1 THEN 'superseded'
    WHEN p.plan_id IS NULL THEN 'unknown plan'
  END AS reason
FROM ranked r
LEFT JOIN HEALTH_DEMO.SILVER.CHECKED_PLANS p ON p.plan_id = r.plan_id AND p.reason IS NULL;

CREATE OR REPLACE VIEW HEALTH_DEMO.SILVER.CHECKED_CLAIMS AS
WITH ranked AS (
  SELECT *,
    ROW_NUMBER() OVER (PARTITION BY claim_id ORDER BY updated_at DESC, _loaded_at DESC, _source_file DESC) AS _version,
    FIRST_VALUE(_source_file) OVER (PARTITION BY claim_id ORDER BY updated_at DESC, _loaded_at DESC, _source_file DESC) AS _newest_file
  FROM HEALTH_DEMO.BRONZE.INSURANCE_CLAIMS
)
SELECT r.*, CASE
    WHEN r.claim_id IS NULL THEN 'missing claim_id'
    WHEN r._version > 1 AND r._source_file = r._newest_file THEN 'duplicate'
    WHEN r._version > 1 THEN 'superseded'
    WHEN r.member_id IS NULL THEN 'missing member_id'
    WHEN m.member_id IS NULL THEN 'unknown member'
    WHEN r.billed_amount < 0 THEN 'negative billed amount'
  END AS reason
FROM ranked r
LEFT JOIN HEALTH_DEMO.SILVER.CHECKED_MEMBERS m ON m.member_id = r.member_id AND m.reason IS NULL;

-- =============================================================================
-- 2. Build
-- =============================================================================

CREATE OR REPLACE PROCEDURE HEALTH_DEMO.SILVER.BUILD()
RETURNS OBJECT
LANGUAGE SQL
EXECUTE AS OWNER
AS
$$
DECLARE
  summary OBJECT;
BEGIN
  -- Clean tables: only the good rows
  CREATE OR REPLACE TABLE HEALTH_DEMO.SILVER.HOSPITALS AS
    SELECT * EXCLUDE (_version, _newest_file, reason) FROM HEALTH_DEMO.SILVER.CHECKED_HOSPITALS WHERE reason IS NULL;
  CREATE OR REPLACE TABLE HEALTH_DEMO.SILVER.PATIENTS AS
    SELECT * EXCLUDE (_version, _newest_file, reason) FROM HEALTH_DEMO.SILVER.CHECKED_PATIENTS WHERE reason IS NULL;
  CREATE OR REPLACE TABLE HEALTH_DEMO.SILVER.VISITS AS
    SELECT * EXCLUDE (_version, _newest_file, reason) FROM HEALTH_DEMO.SILVER.CHECKED_VISITS WHERE reason IS NULL;
  CREATE OR REPLACE TABLE HEALTH_DEMO.SILVER.PLANS AS
    SELECT * EXCLUDE (_version, _newest_file, reason) FROM HEALTH_DEMO.SILVER.CHECKED_PLANS WHERE reason IS NULL;
  CREATE OR REPLACE TABLE HEALTH_DEMO.SILVER.MEMBERS AS
    SELECT * EXCLUDE (_version, _newest_file, reason) FROM HEALTH_DEMO.SILVER.CHECKED_MEMBERS WHERE reason IS NULL;
  CREATE OR REPLACE TABLE HEALTH_DEMO.SILVER.CLAIMS AS
    SELECT * EXCLUDE (_version, _newest_file, reason) FROM HEALTH_DEMO.SILVER.CHECKED_CLAIMS WHERE reason IS NULL;

  -- Rejected rows: kept in full, with the reason
  CREATE OR REPLACE TABLE HEALTH_DEMO.SILVER.REJECTED_ROWS AS
    SELECT 'hospitals' AS table_name, hospital_id AS row_key, reason, _source_file, OBJECT_CONSTRUCT(*) AS row_data
      FROM HEALTH_DEMO.SILVER.CHECKED_HOSPITALS WHERE reason <> 'superseded'
    UNION ALL SELECT 'patients', patient_id, reason, _source_file, OBJECT_CONSTRUCT(*)
      FROM HEALTH_DEMO.SILVER.CHECKED_PATIENTS WHERE reason <> 'superseded'
    UNION ALL SELECT 'visits', visit_id, reason, _source_file, OBJECT_CONSTRUCT(*)
      FROM HEALTH_DEMO.SILVER.CHECKED_VISITS WHERE reason <> 'superseded'
    UNION ALL SELECT 'plans', plan_id, reason, _source_file, OBJECT_CONSTRUCT(*)
      FROM HEALTH_DEMO.SILVER.CHECKED_PLANS WHERE reason <> 'superseded'
    UNION ALL SELECT 'members', member_id, reason, _source_file, OBJECT_CONSTRUCT(*)
      FROM HEALTH_DEMO.SILVER.CHECKED_MEMBERS WHERE reason <> 'superseded'
    UNION ALL SELECT 'claims', claim_id, reason, _source_file, OBJECT_CONSTRUCT(*)
      FROM HEALTH_DEMO.SILVER.CHECKED_CLAIMS WHERE reason <> 'superseded';

  -- Balance check: every bronze row must be accounted for. Counted from the
  -- finished tables, not from the views that filled them.
  CREATE OR REPLACE TABLE HEALTH_DEMO.SILVER.BALANCE_CHECK AS
    WITH raw AS (
      SELECT 'hospitals' AS table_name, COUNT(*) AS n FROM HEALTH_DEMO.BRONZE.HOSPITAL_HOSPITALS
      UNION ALL SELECT 'patients', COUNT(*) FROM HEALTH_DEMO.BRONZE.HOSPITAL_PATIENTS
      UNION ALL SELECT 'visits', COUNT(*) FROM HEALTH_DEMO.BRONZE.HOSPITAL_VISITS
      UNION ALL SELECT 'plans', COUNT(*) FROM HEALTH_DEMO.BRONZE.INSURANCE_PLANS
      UNION ALL SELECT 'members', COUNT(*) FROM HEALTH_DEMO.BRONZE.INSURANCE_MEMBERS
      UNION ALL SELECT 'claims', COUNT(*) FROM HEALTH_DEMO.BRONZE.INSURANCE_CLAIMS
    ), clean AS (
      SELECT 'hospitals' AS table_name, COUNT(*) AS n FROM HEALTH_DEMO.SILVER.HOSPITALS
      UNION ALL SELECT 'patients', COUNT(*) FROM HEALTH_DEMO.SILVER.PATIENTS
      UNION ALL SELECT 'visits', COUNT(*) FROM HEALTH_DEMO.SILVER.VISITS
      UNION ALL SELECT 'plans', COUNT(*) FROM HEALTH_DEMO.SILVER.PLANS
      UNION ALL SELECT 'members', COUNT(*) FROM HEALTH_DEMO.SILVER.MEMBERS
      UNION ALL SELECT 'claims', COUNT(*) FROM HEALTH_DEMO.SILVER.CLAIMS
    ), superseded AS (
      SELECT 'hospitals' AS table_name, COUNT_IF(reason = 'superseded') AS n FROM HEALTH_DEMO.SILVER.CHECKED_HOSPITALS
      UNION ALL SELECT 'patients', COUNT_IF(reason = 'superseded') FROM HEALTH_DEMO.SILVER.CHECKED_PATIENTS
      UNION ALL SELECT 'visits', COUNT_IF(reason = 'superseded') FROM HEALTH_DEMO.SILVER.CHECKED_VISITS
      UNION ALL SELECT 'plans', COUNT_IF(reason = 'superseded') FROM HEALTH_DEMO.SILVER.CHECKED_PLANS
      UNION ALL SELECT 'members', COUNT_IF(reason = 'superseded') FROM HEALTH_DEMO.SILVER.CHECKED_MEMBERS
      UNION ALL SELECT 'claims', COUNT_IF(reason = 'superseded') FROM HEALTH_DEMO.SILVER.CHECKED_CLAIMS
    ), rejected AS (
      SELECT table_name, COUNT(*) AS n FROM HEALTH_DEMO.SILVER.REJECTED_ROWS GROUP BY table_name
    )
    SELECT raw.table_name, raw.n AS raw_rows, clean.n AS clean_rows,
           COALESCE(rejected.n, 0) AS rejected_rows, superseded.n AS superseded_rows,
           raw_rows = clean_rows + rejected_rows + superseded_rows AS balanced
    FROM raw
    JOIN clean ON clean.table_name = raw.table_name
    JOIN superseded ON superseded.table_name = raw.table_name
    LEFT JOIN rejected ON rejected.table_name = raw.table_name;

  -- Everyone who could be the same person, with any decision already made.
  --   Round 1: name, birth date and ZIP agree
  --   Round 2: only the first name differs
  --   Round 3: only the ZIP differs
  CREATE OR REPLACE TABLE HEALTH_DEMO.SILVER.MATCH_CANDIDATES AS
    WITH decisions AS (
      SELECT patient_id, member_id, UPPER(decision) AS decision
      FROM HEALTH_DEMO.REVIEW.MATCH_DECISIONS
      QUALIFY ROW_NUMBER() OVER (PARTITION BY patient_id, member_id ORDER BY decided_at DESC) = 1
    ), pairs AS (
      SELECT p.patient_id, m.member_id,
             p.first_name AS patient_first_name, m.first_name AS member_first_name,
             p.last_name AS patient_last_name, m.last_name AS member_last_name,
             p.birth_date AS patient_birth_date, m.birth_date AS member_birth_date,
             p.zip_code AS patient_zip, m.zip_code AS member_zip,
             COALESCE(UPPER(TRIM(p.first_name)) = UPPER(TRIM(m.first_name)), FALSE) AS same_first,
             COALESCE(TRIM(p.zip_code) = TRIM(m.zip_code), FALSE) AS same_zip
      FROM HEALTH_DEMO.SILVER.PATIENTS p
      JOIN HEALTH_DEMO.SILVER.MEMBERS m
        ON UPPER(TRIM(m.last_name)) = UPPER(TRIM(p.last_name)) AND m.birth_date = p.birth_date
    )
    SELECT pairs.*, CASE WHEN same_first AND same_zip THEN 1 WHEN same_zip THEN 2 ELSE 3 END AS round,
           d.decision
    FROM pairs
    LEFT JOIN decisions d ON d.patient_id = pairs.patient_id AND d.member_id = pairs.member_id
    WHERE same_first OR same_zip;

  -- Confirmed matches. A person's decision comes first; then full agreement,
  -- but only if neither side has another full match.
  CREATE OR REPLACE TABLE HEALTH_DEMO.SILVER.PERSON_MATCH AS
    WITH reviewed AS (
      SELECT patient_id, member_id
      FROM HEALTH_DEMO.SILVER.MATCH_CANDIDATES
      WHERE decision = 'APPROVED'
      QUALIFY COUNT(*) OVER (PARTITION BY patient_id) = 1 AND COUNT(*) OVER (PARTITION BY member_id) = 1
    ), exact AS (
      SELECT c.patient_id, c.member_id
      FROM HEALTH_DEMO.SILVER.MATCH_CANDIDATES c
      WHERE c.round = 1 AND c.decision IS NULL
        AND NOT EXISTS (SELECT 1 FROM reviewed r WHERE r.patient_id = c.patient_id)
        AND NOT EXISTS (SELECT 1 FROM reviewed r WHERE r.member_id = c.member_id)
      QUALIFY COUNT(*) OVER (PARTITION BY c.patient_id) = 1 AND COUNT(*) OVER (PARTITION BY c.member_id) = 1
    )
    SELECT patient_id, member_id, 'reviewed' AS match_type FROM reviewed
    UNION ALL
    SELECT patient_id, member_id, 'exact' FROM exact;

  -- Suggestions for a person to decide. Pending ones are never used as matches.
  CREATE OR REPLACE TABLE HEALTH_DEMO.SILVER.MATCH_SUGGESTIONS AS
    WITH open_pairs AS (
      SELECT c.*, 'pending' AS status,
             COUNT(*) OVER (PARTITION BY c.patient_id) AS members_possible,
             COUNT(*) OVER (PARTITION BY c.member_id) AS patients_possible,
             LISTAGG(c.member_id || ' ' || c.member_first_name, ', ') WITHIN GROUP (ORDER BY c.member_id)
               OVER (PARTITION BY c.patient_id) AS member_list,
             LISTAGG(c.patient_id || ' ' || c.patient_first_name, ', ') WITHIN GROUP (ORDER BY c.patient_id)
               OVER (PARTITION BY c.member_id) AS patient_list
      FROM HEALTH_DEMO.SILVER.MATCH_CANDIDATES c
      WHERE c.decision IS DISTINCT FROM 'REJECTED'
        AND NOT EXISTS (SELECT 1 FROM HEALTH_DEMO.SILVER.PERSON_MATCH m WHERE m.patient_id = c.patient_id)
        AND NOT EXISTS (SELECT 1 FROM HEALTH_DEMO.SILVER.PERSON_MATCH m WHERE m.member_id = c.member_id)
    ), decided AS (
      SELECT c.*, IFF(c.decision = 'REJECTED', 'rejected', 'approved') AS status,
             1 AS members_possible, 1 AS patients_possible, NULL AS member_list, NULL AS patient_list
      FROM HEALTH_DEMO.SILVER.MATCH_CANDIDATES c
      WHERE c.decision = 'REJECTED'
         OR EXISTS (SELECT 1 FROM HEALTH_DEMO.SILVER.PERSON_MATCH m
                    WHERE m.patient_id = c.patient_id AND m.member_id = c.member_id AND m.match_type = 'reviewed')
    )
    SELECT patient_id, member_id, status,
           CASE WHEN members_possible > 1 OR patients_possible > 1 THEN 'ambiguous'
                WHEN round = 2 THEN 'first name differs'
                WHEN round = 3 THEN 'ZIP differs'
                ELSE 'all details agree' END AS reason_type,
           CASE reason_type
                WHEN 'ambiguous' THEN 'ambiguous: '
                  || IFF(members_possible > 1, patient_id || ' could be ' || member_list, '')
                  || IFF(members_possible > 1 AND patients_possible > 1, '; ', '')
                  || IFF(patients_possible > 1, member_id || ' could be ' || patient_list, '')
                WHEN 'first name differs' THEN 'first name differs: ' || patient_first_name || ' / ' || member_first_name
                WHEN 'ZIP differs' THEN 'ZIP differs: ' || COALESCE(patient_zip, 'blank') || ' / ' || COALESCE(member_zip, 'blank')
                ELSE reason_type END AS reason,
           patient_first_name, patient_last_name, patient_birth_date, patient_zip,
           member_first_name, member_last_name, member_birth_date, member_zip
    FROM (SELECT * FROM open_pairs UNION ALL SELECT * FROM decided);

  -- One row per clean claim: the visit it belongs to, or why there is none.
  -- If more than one visit fits, none is chosen.
  CREATE OR REPLACE TABLE HEALTH_DEMO.SILVER.CLAIM_VISITS AS
    WITH fits AS (
      SELECT c.claim_id, MIN(v.visit_id) AS visit_id, COUNT(*) AS visits_found
      FROM HEALTH_DEMO.SILVER.CLAIMS c
      JOIN HEALTH_DEMO.SILVER.PERSON_MATCH pm ON pm.member_id = c.member_id
      JOIN HEALTH_DEMO.SILVER.HOSPITALS h ON h.npi = c.provider_npi
      JOIN HEALTH_DEMO.SILVER.VISITS v
        ON v.patient_id = pm.patient_id AND v.hospital_id = h.hospital_id
       AND c.service_date >= v.admit_date
       AND (v.discharge_date IS NULL OR c.service_date <= v.discharge_date)
      GROUP BY c.claim_id
    ), pending AS (
      SELECT DISTINCT member_id FROM HEALTH_DEMO.SILVER.MATCH_SUGGESTIONS WHERE status = 'pending'
    )
    SELECT c.claim_id, c.member_id, pm.patient_id,
           IFF(f.visits_found = 1, f.visit_id, NULL) AS visit_id,
           CASE WHEN h.hospital_id IS NULL THEN 'out of network'
                WHEN f.visits_found = 1 THEN 'matched'
                WHEN f.visits_found > 1 THEN 'more than one visit fits'
                WHEN pm.patient_id IS NOT NULL THEN 'no visit found'
                WHEN p.member_id IS NOT NULL THEN 'person pending review'
                ELSE 'person not matched' END AS status
    FROM HEALTH_DEMO.SILVER.CLAIMS c
    LEFT JOIN HEALTH_DEMO.SILVER.HOSPITALS h ON h.npi = c.provider_npi
    LEFT JOIN HEALTH_DEMO.SILVER.PERSON_MATCH pm ON pm.member_id = c.member_id
    LEFT JOIN pending p ON p.member_id = c.member_id
    LEFT JOIN fits f ON f.claim_id = c.claim_id;

  summary := (SELECT OBJECT_CONSTRUCT(
    'balanced', (SELECT BOOLAND_AGG(balanced) FROM HEALTH_DEMO.SILVER.BALANCE_CHECK),
    'rejected_rows', (SELECT COUNT(*) FROM HEALTH_DEMO.SILVER.REJECTED_ROWS),
    'exact_matches', (SELECT COUNT_IF(match_type = 'exact') FROM HEALTH_DEMO.SILVER.PERSON_MATCH),
    'reviewed_matches', (SELECT COUNT_IF(match_type = 'reviewed') FROM HEALTH_DEMO.SILVER.PERSON_MATCH),
    'pending_suggestions', (SELECT COUNT_IF(status = 'pending') FROM HEALTH_DEMO.SILVER.MATCH_SUGGESTIONS),
    'claims_matched', (SELECT COUNT_IF(status = 'matched') FROM HEALTH_DEMO.SILVER.CLAIM_VISITS)
  ));
  RETURN summary;
END;
$$;
