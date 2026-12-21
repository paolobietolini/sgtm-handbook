-- Exactly one source and one tenant. event_id is unique per confirmed signup.
CREATE OR REPLACE VIEW sgtm_demo.by_id AS
SELECT event_id, MIN(received_ms) AS first_seen_ms,
       COUNT(*) AS observations, COUNT(DISTINCT list_id) AS list_count,
       MIN(list_id) AS candidate_list
FROM sgtm_demo.bronze
WHERE event_name = 'newsletter_signup' AND schema_version = 'v1'
GROUP BY event_id;

CREATE OR REPLACE VIEW sgtm_demo.silver AS
SELECT event_id, first_seen_ms, candidate_list AS list_id, observations
FROM sgtm_demo.by_id
WHERE list_count = 1;

CREATE OR REPLACE VIEW sgtm_demo.conflicts AS
SELECT event_id, observations, list_count
FROM sgtm_demo.by_id
WHERE list_count > 1;

CREATE OR REPLACE VIEW sgtm_demo.gold AS
SELECT list_id, COUNT(*) AS unique_signups
FROM sgtm_demo.silver
GROUP BY list_id;
