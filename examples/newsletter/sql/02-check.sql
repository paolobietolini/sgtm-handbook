-- One row per issue type and diagnostic code. Inspect issue_count for volume.
-- Run after the hour has closed. End is exclusive. @run_time is supplied by BigQuery.
WITH bounds AS (
  SELECT UNIX_MILLIS(TIMESTAMP_SUB(@run_time, INTERVAL 1 HOUR)) AS lo,
         UNIX_MILLIS(@run_time) AS hi
), recent AS (
  SELECT DISTINCT b.event_id
  FROM sgtm_demo.bronze AS b CROSS JOIN bounds AS w
  WHERE b.received_ms >= w.lo AND b.received_ms < w.hi
), issues AS (
  SELECT reason AS code
  FROM sgtm_demo.rejected_events CROSS JOIN bounds AS w
  WHERE received_ms >= w.lo AND received_ms < w.hi
  UNION ALL
  SELECT CASE WHEN b.list_count > 1 THEN 'CONFLICT' ELSE 'DUPLICATE' END
  FROM sgtm_demo.by_id AS b JOIN recent AS r ON b.event_id = r.event_id
  WHERE b.observations > 1
)
SELECT code, COUNT(*) AS issue_count
FROM issues GROUP BY code;
