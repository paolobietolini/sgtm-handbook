-- GoogleSQL. In the current test project, create sgtm_demo in your chosen location first.
CREATE TABLE IF NOT EXISTS sgtm_demo.bronze (
  received_ms INT64 NOT NULL, event_name STRING NOT NULL,
  event_id STRING NOT NULL, list_id STRING NOT NULL, schema_version STRING NOT NULL
);
CREATE TABLE IF NOT EXISTS sgtm_demo.rejected_events (
  received_ms INT64 NOT NULL, event_name STRING NOT NULL, reason STRING NOT NULL
);
-- Written by your site, never through sGTM. Only 04-compare.sql reads it.
CREATE TABLE IF NOT EXISTS sgtm_demo.web_signups (
  confirmed_ms INT64 NOT NULL, event_id STRING NOT NULL
);
