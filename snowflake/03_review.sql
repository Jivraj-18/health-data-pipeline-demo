-- People's decisions about suggested matches. Kept outside SILVER, and never
-- rebuilt, so that rebuilding the data can't lose anyone's work.

CREATE SCHEMA IF NOT EXISTS HEALTH_DEMO.REVIEW;

CREATE TABLE IF NOT EXISTS HEALTH_DEMO.REVIEW.MATCH_DECISIONS (
  patient_id  VARCHAR       NOT NULL,
  member_id   VARCHAR       NOT NULL,
  decision    VARCHAR       NOT NULL,   -- APPROVED or REJECTED
  decided_by  VARCHAR       NOT NULL DEFAULT CURRENT_USER(),
  decided_at  TIMESTAMP_LTZ NOT NULL DEFAULT CURRENT_TIMESTAMP(),
  note        VARCHAR
);
-- If a pair is decided more than once, the latest decision counts.
