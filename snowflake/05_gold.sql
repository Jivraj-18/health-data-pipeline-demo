-- Gold: business-ready answers, built only from SILVER.
-- These are views, so they are up to date as soon as silver is rebuilt.
-- No names, birth dates, ZIP codes, or patient and member codes.
--
-- Definitions, used everywhere:
--   cost              paid_amount on Paid claims
--   total paid        the sum of cost; denied claims count as $0
--   average paid      total paid / PAID stays only
--   denial rate       denied / (paid + denied)
--   awaiting payment  Pending claims: counted separately, and left out of
--                     every dollar total, the average and the denial rate
--   average nights    stays with a discharge date only
--
-- Every view has VISIT_TYPE. For hospital stays, use visit_type = 'Inpatient'.

CREATE SCHEMA IF NOT EXISTS HEALTH_DEMO.GOLD;

-- One row per visit linked to a claim
CREATE OR REPLACE VIEW HEALTH_DEMO.GOLD.STAY_COSTS AS
SELECT
  v.visit_type,
  h.hospital_name,
  v.visit_reason,
  v.admit_date,
  v.discharge_date,
  DATEDIFF(day, v.admit_date, v.discharge_date) AS nights,
  p.plan_name,
  c.billed_amount,
  c.paid_amount,
  c.claim_status,
  pm.match_type,
  IFF(c.claim_status = 'Paid', c.paid_amount, 0) AS cost
FROM HEALTH_DEMO.SILVER.CLAIM_VISITS cv
JOIN HEALTH_DEMO.SILVER.CLAIMS c ON c.claim_id = cv.claim_id
JOIN HEALTH_DEMO.SILVER.VISITS v ON v.visit_id = cv.visit_id
JOIN HEALTH_DEMO.SILVER.HOSPITALS h ON h.hospital_id = v.hospital_id
JOIN HEALTH_DEMO.SILVER.PERSON_MATCH pm ON pm.member_id = c.member_id
JOIN HEALTH_DEMO.SILVER.MEMBERS m ON m.member_id = c.member_id
JOIN HEALTH_DEMO.SILVER.PLANS p ON p.plan_id = m.plan_id
WHERE cv.status = 'matched';

CREATE OR REPLACE VIEW HEALTH_DEMO.GOLD.COST_BY_REASON AS
SELECT
  visit_type,
  visit_reason,
  COUNT(*) AS stays,
  COUNT_IF(claim_status = 'Paid') AS paid_stays,
  COUNT_IF(claim_status = 'Denied') AS denied_stays,
  COUNT_IF(claim_status = 'Pending') AS awaiting_payment_stays,
  AVG(nights) AS average_nights,
  SUM(IFF(claim_status <> 'Pending', billed_amount, 0)) AS total_billed,
  SUM(cost) AS total_paid,
  DIV0NULL(total_paid, paid_stays) AS average_paid,
  DIV0NULL(denied_stays, paid_stays + denied_stays) AS denial_rate,
  SUM(IFF(claim_status = 'Pending', billed_amount, 0)) AS awaiting_payment_billed
FROM HEALTH_DEMO.GOLD.STAY_COSTS
GROUP BY visit_type, visit_reason;

CREATE OR REPLACE VIEW HEALTH_DEMO.GOLD.COST_BY_REASON_HOSPITAL AS
SELECT
  visit_type,
  visit_reason,
  hospital_name,
  COUNT(*) AS stays,
  COUNT_IF(claim_status = 'Paid') AS paid_stays,
  COUNT_IF(claim_status = 'Denied') AS denied_stays,
  COUNT_IF(claim_status = 'Pending') AS awaiting_payment_stays,
  AVG(nights) AS average_nights,
  SUM(IFF(claim_status <> 'Pending', billed_amount, 0)) AS total_billed,
  SUM(cost) AS total_paid,
  DIV0NULL(total_paid, paid_stays) AS average_paid,
  DIV0NULL(denied_stays, paid_stays + denied_stays) AS denial_rate,
  SUM(IFF(claim_status = 'Pending', billed_amount, 0)) AS awaiting_payment_billed
FROM HEALTH_DEMO.GOLD.STAY_COSTS
GROUP BY visit_type, visit_reason, hospital_name;

-- By month admitted. A month is partial if the data doesn't cover all of it.
CREATE OR REPLACE VIEW HEALTH_DEMO.GOLD.COST_BY_HOSPITAL_MONTH AS
WITH covered AS (
  SELECT MIN(admit_date) AS first_day, MAX(admit_date) AS last_day FROM HEALTH_DEMO.SILVER.VISITS
)
SELECT
  s.visit_type,
  s.hospital_name,
  DATE_TRUNC(month, s.admit_date)::DATE AS month,
  MAX(DATE_TRUNC(month, s.admit_date) < c.first_day OR LAST_DAY(s.admit_date) > c.last_day) AS is_partial_month,
  COUNT(*) AS stays,
  COUNT_IF(s.claim_status = 'Paid') AS paid_stays,
  COUNT_IF(s.claim_status = 'Denied') AS denied_stays,
  COUNT_IF(s.claim_status = 'Pending') AS awaiting_payment_stays,
  AVG(s.nights) AS average_nights,
  SUM(IFF(s.claim_status <> 'Pending', s.billed_amount, 0)) AS total_billed,
  SUM(s.cost) AS total_paid,
  DIV0NULL(total_paid, paid_stays) AS average_paid,
  DIV0NULL(denied_stays, paid_stays + denied_stays) AS denial_rate,
  SUM(IFF(s.claim_status = 'Pending', s.billed_amount, 0)) AS awaiting_payment_billed
FROM HEALTH_DEMO.GOLD.STAY_COSTS s
CROSS JOIN covered c
GROUP BY s.visit_type, s.hospital_name, DATE_TRUNC(month, s.admit_date);

-- Stays that MAY be added once people are reviewed. They come from suggested
-- matches that nobody has confirmed, so treat the numbers as "up to".
CREATE OR REPLACE VIEW HEALTH_DEMO.GOLD.AWAITING_REVIEW AS
WITH possible AS (
  SELECT DISTINCT v.visit_id, v.visit_type, v.visit_reason, c.claim_id, c.billed_amount
  FROM HEALTH_DEMO.SILVER.MATCH_SUGGESTIONS s
  JOIN HEALTH_DEMO.SILVER.CLAIM_VISITS cv ON cv.member_id = s.member_id AND cv.status = 'person pending review'
  JOIN HEALTH_DEMO.SILVER.CLAIMS c ON c.claim_id = cv.claim_id
  JOIN HEALTH_DEMO.SILVER.HOSPITALS h ON h.npi = c.provider_npi
  JOIN HEALTH_DEMO.SILVER.VISITS v
    ON v.patient_id = s.patient_id AND v.hospital_id = h.hospital_id
   AND c.service_date >= v.admit_date
   AND (v.discharge_date IS NULL OR c.service_date <= v.discharge_date)
  WHERE s.status = 'pending'
)
SELECT visit_type, visit_reason, COUNT(DISTINCT visit_id) AS possible_stays, SUM(billed_amount) AS possible_billed
FROM possible
GROUP BY visit_type, visit_reason;

-- How far the numbers can be trusted, one row per check
CREATE OR REPLACE VIEW HEALTH_DEMO.GOLD.DATA_TRUST AS
SELECT 'rows' AS section, table_name AS item, raw_rows, clean_rows, rejected_rows, superseded_rows, balanced,
       NULL::NUMBER AS item_count, NULL::NUMBER(18,2) AS billed_amount
FROM HEALTH_DEMO.SILVER.BALANCE_CHECK
UNION ALL
SELECT 'people', 'exact', NULL, NULL, NULL, NULL, NULL, COUNT_IF(match_type = 'exact'), NULL
FROM HEALTH_DEMO.SILVER.PERSON_MATCH
UNION ALL
SELECT 'people', 'reviewed', NULL, NULL, NULL, NULL, NULL, COUNT_IF(match_type = 'reviewed'), NULL
FROM HEALTH_DEMO.SILVER.PERSON_MATCH
UNION ALL
SELECT 'people', 'awaiting review', NULL, NULL, NULL, NULL, NULL, COUNT(DISTINCT patient_id), NULL
FROM HEALTH_DEMO.SILVER.MATCH_SUGGESTIONS WHERE status = 'pending'
UNION ALL
SELECT 'claims', CASE cv.status WHEN 'matched' THEN 'linked' WHEN 'person pending review' THEN 'awaiting review'
                                WHEN 'out of network' THEN 'out of network' ELSE 'not linked' END,
       NULL, NULL, NULL, NULL, NULL, COUNT(*), SUM(c.billed_amount)
FROM HEALTH_DEMO.SILVER.CLAIM_VISITS cv
JOIN HEALTH_DEMO.SILVER.CLAIMS c ON c.claim_id = cv.claim_id
GROUP BY 2
UNION ALL
SELECT 'claims', 'all clean claims', NULL, NULL, NULL, NULL, NULL, COUNT(*), SUM(billed_amount)
FROM HEALTH_DEMO.SILVER.CLAIMS;

-- When the newest data in silver was loaded
CREATE OR REPLACE VIEW HEALTH_DEMO.GOLD.DATA_AS_OF AS
SELECT CONVERT_TIMEZONE('UTC', MAX(_loaded_at))::TIMESTAMP_NTZ AS loaded_at_utc
FROM (
  SELECT _loaded_at FROM HEALTH_DEMO.SILVER.PATIENTS
  UNION ALL SELECT _loaded_at FROM HEALTH_DEMO.SILVER.VISITS
  UNION ALL SELECT _loaded_at FROM HEALTH_DEMO.SILVER.MEMBERS
  UNION ALL SELECT _loaded_at FROM HEALTH_DEMO.SILVER.CLAIMS
);
