-- Synthetic reconciliation, including B. No existing tables required.
WITH observations AS (
  SELECT 'A' AS event_id, 'web' AS stage UNION ALL
  SELECT 'B', 'web' UNION ALL
  SELECT 'C', 'web' UNION ALL
  SELECT 'A', 'server' UNION ALL
  SELECT 'C', 'server' UNION ALL
  SELECT 'C', 'server'
)
SELECT event_id,
       SUM(CASE WHEN stage = 'web' THEN 1 ELSE 0 END) AS browser_count,
       SUM(CASE WHEN stage = 'server' THEN 1 ELSE 0 END) AS server_count
FROM observations
GROUP BY event_id
ORDER BY event_id;
