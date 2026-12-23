-- Sign-ups that the site and the server do not both record exactly once.
-- Finds lost sign-ups, which 02-check.sql cannot see. Needs rows in web_signups.
-- Run hourly. Each run picks the IDs seen between three hours and one hour ago:
-- late rows get an hour to arrive, and consecutive runs overlap by an hour.
WITH bounds AS (
  SELECT UNIX_MILLIS(TIMESTAMP_SUB(@run_time, INTERVAL 3 HOUR)) AS lo,
         UNIX_MILLIS(TIMESTAMP_SUB(@run_time, INTERVAL 1 HOUR)) AS hi
), observations AS (
  SELECT event_id, confirmed_ms AS seen_ms, 1 AS web, 0 AS server
  FROM sgtm_demo.web_signups
  UNION ALL
  SELECT event_id, received_ms, 0, 1
  FROM sgtm_demo.bronze
  WHERE event_name = 'newsletter_signup' AND schema_version = 'v1'
), recent AS (
  SELECT DISTINCT o.event_id
  FROM observations AS o CROSS JOIN bounds AS w
  WHERE o.seen_ms >= w.lo AND o.seen_ms < w.hi
)
SELECT o.event_id, SUM(o.web) AS web_hits, SUM(o.server) AS server_hits
FROM observations AS o JOIN recent AS r ON o.event_id = r.event_id
GROUP BY o.event_id
HAVING SUM(o.web) <> 1 OR SUM(o.server) <> 1;
