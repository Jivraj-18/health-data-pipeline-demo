-- Connects Snowflake to the files in Blob Storage. No passwords or keys:
-- Snowflake gets its own identity, which Azure is then asked to trust.
-- Safe to rerun. To change the integration later, use ALTER, because
-- recreating it breaks its link to the stage.

CREATE DATABASE IF NOT EXISTS HEALTH_DEMO;
CREATE SCHEMA IF NOT EXISTS HEALTH_DEMO.BRONZE;

-- Who may connect, and to which location
CREATE STORAGE INTEGRATION IF NOT EXISTS HEALTH_BLOB
  TYPE = EXTERNAL_STAGE
  STORAGE_PROVIDER = 'AZURE'
  ENABLED = TRUE
  AZURE_TENANT_ID = '{{AZURE_TENANT_ID}}'
  STORAGE_ALLOWED_LOCATIONS = ('azure://{{STORAGE_ACCOUNT}}.blob.core.windows.net/landing/');

-- Where the files are, and what kind they are
CREATE STAGE IF NOT EXISTS HEALTH_DEMO.BRONZE.LANDING
  STORAGE_INTEGRATION = HEALTH_BLOB
  URL = 'azure://{{STORAGE_ACCOUNT}}.blob.core.windows.net/landing/'
  FILE_FORMAT = (TYPE = PARQUET);
