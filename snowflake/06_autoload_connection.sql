-- Lets Snowflake hear about new files. Azure Event Grid puts a message in a
-- storage queue for every new file in the landing container, and Snowflake
-- reads that queue. No keys: Snowflake uses its own identity, which has to be
-- approved in Azure once.

CREATE NOTIFICATION INTEGRATION IF NOT EXISTS HEALTH_QUEUE
  ENABLED = TRUE
  TYPE = QUEUE
  NOTIFICATION_PROVIDER = AZURE_STORAGE_QUEUE
  AZURE_STORAGE_QUEUE_PRIMARY_URI = 'https://{{STORAGE_ACCOUNT}}.queue.core.windows.net/landing-events'
  AZURE_TENANT_ID = '{{AZURE_TENANT_ID}}';
