# Newsletter sign-ups · TRK-142

Companion example for [part 3](https://paolobietolini.com/posts/running-server-side-gtm-in-production-data-contracts-governance/) of the [sgtm-handbook](../../README.md) series, 21 December 2026. The existing deployments require no change for the offline demo.

## Run locally

From the repository root, with Node.js 20+ and Python 3.10+ and no external packages, run

```sh
cd examples/newsletter
python3 tests/check.py
```

No network, account or advertising endpoint is involved. The test executes the site function, the web variable with its GTM binding substituted and both server template bodies under Node with mocked APIs. Python runs the analytical SQL in an in-memory SQLite database. It adapts the view creation syntax and replaces the BigQuery time bounds with integers. It does not emulate Google's template sandbox, GTM trigger evaluation, Cloud Run, BigQuery ingestion or notifications.

| Fixture | Expected result |
| --- | --- |
| Browser A, B, C and server A, C, C | The separate reconciliation query finds B missing and C twice. |
| The same records as tables, compared by `sql/04-compare.sql` | B with 1 and 0, C with 1 and 2. A is not returned. |
| Server A, C, C with analytics enabled and ads off | Three Bronze rows, two Silver rows, two weekly sign-ups, zero ad attempts. |
| Missing ID at the server with diagnostics allowed | One `BAD_ID` row, no raw value, no advertising event. |
| All uses off | No sink invoked. |
| Duplicate E with advertising enabled, analytics off | Two simulated ad attempts. Warehouse deduplication cannot prevent either. |
| One more C, this time monthly | Conflict, C excluded from Silver and Gold. Weekly falls to one. |
| Simulated write failure | Fixed error marker and failure callback. No event body in logs. |

The browser table in `sql/03-try.sql` is an independent fixture, not a live feed. The server alone cannot infer a missing B from A, C, C. That takes a second record, written by the site. See [Find lost sign-ups](#find-lost-sign-ups).

## Contract v1

A confirmed new subscription gets one opaque ID from the subscription service. A retry reuses it. A later resubscription gets a fresh ID. The example uses one tenant and one source. In a combined dataset also group and join on tenant and source. No email, user ID, full payload, URL or consent string is needed.

| Site field | Event data in sGTM | Rule |
| --- | --- | --- |
| `event` | `event_name` | `newsletterSignup` maps to `newsletter_signup` |
| `signup.eventId` | `event_id` | String of 1–64 ASCII letters, digits, underscores or hyphens, unique across lists |
| `signup.listId` | `list_id` | `weekly` or `monthly` |
| `signup.schemaVersion` | `schema_version` | Literal string `v1` |

An ID must not embed personal details. Format validation alone cannot establish that it is opaque, genuine or unique. Use one authoritative producer. The diagnostic priority is version, ID, then list. Extra fields are ignored in the sample projection. A new list requires a coordinated update to all three checks and tests.

## Website and web GTM

1. Load `web/signup.js` as a classic script in a test site. After a successful **new** subscription, where collection is permitted, pass a fresh complete object. The signup itself must succeed independently of tracking. Use the same data layer name as the web container.
   
   ```js
   window.dataLayer = window.dataLayer || []
   const result = pushSignup(window.dataLayer, {
     eventId: 'C', listId: 'weekly', schemaVersion: 'v1'
   })
   ```

   If the status differs from `OK`, count the fixed status in your permitted site diagnostics. This is a return value only. A blocked push will never reach server logging.
2. In web GTM create a Data Layer Variable named `DLV - signup` pointing at `signup`, **version 1** so the whole object is replaced. Copy `web/gtm-variable.js` into a Custom JavaScript variable named `Signup verdict`. The double braces bind the GTM variable. This is GTM code, not a standalone JavaScript file. For each of the three outbound fields, read the corresponding property of that same object. For example, use `function () { var s = {{DLV - signup}}; return s && s.eventId; }` for the ID. Do not mix in values from a different event.
3. Use a Custom Event trigger `newsletterSignup` with `Signup verdict equals OK` and the applicable permission checks. Map only the three fields in the table to the GA4 event `newsletter_signup` on a test stream routed to your tagging server. Use the debug session to verify the resulting event data, including string types. Numeric-looking strings can change representation during transport. Prefer an opaque prefix such as `sub_` on real IDs.

   Then open the browser's network panel and check the host of the request. It must be your tagging domain, not `google-analytics.com`. In the live test, `server_container_url` in the settings of the Google tag was ignored for one GA4 property, and the hits went straight to Google. Adding `server_container_url` as a parameter of the `newsletter_signup` event tag sent that event to the server. Page views still went to Google. The cause is not known.
4. Send a valid test event, then a deliberately malformed push with `signup: {listId:'weekly',schemaVersion:'v1'}` directly in the isolated test fixture. It must not reuse the previous ID. The producer must always include the whole `signup` object on this event, even when empty. Omitting the entire object can retain previous GTM state. The producer in this example never emits incomplete objects. Separately count permitted web rejections if other producers can bypass it.

## Server container on Cloud Run

Use an isolated test project and the [gcloud deployment](../../deploy/gcloud/README.md) or an existing test service. Cloud services may incur charges. Use test destinations only. Preview can send real traffic.

1. In the runtime project create a disposable BigQuery dataset `sgtm_demo`. Use an appropriate location and retention period. Run `sql/00-tables.sql` then `sql/01-views.sql` using GoogleSQL in that project. Use a fresh dataset because the views are replaced. Give only the runtime identities that write test data permission to insert into the two tables. Check which identity handles Preview.
2. In the server container create a custom variable template. Paste `server/verdict.js` in the Code tab. Allow read access only to `event_name`, `event_id`, `list_id`, `schema_version`. Create a variable from it called `Signup verdict`. Verify in Preview that the intended GA4 client claims the request. Scope all routes below to that client, test stream and exact event name.
3. Create a custom **tag** template from `server/audit.js`. Add a text input named `verdict` and bind it to `{{Signup verdict}}` in the tag configuration. Grant read access to `event_name`, `event_id` and `list_id`. Allow BigQuery writes only to `GOOGLE_CLOUD_PROJECT`, dataset `sgtm_demo`, tables `bronze` and `rejected_events`. With no project ID in the code, the API uses the `GOOGLE_CLOUD_PROJECT` setting of the tagging service. The two Cloud Run examples in `deploy/` set it. If your service does not have it, no row is written, the server still answers 200 and `NEWSLETTER_WRITE_FAILED` is not logged. Enable production logging explicitly if the fixed diagnostic codes should appear outside Preview.
4. Use the conditions below on **every** route that can forward this event. Check broad catch-all tags and remove overlapping triggers. In GTM, separate firing triggers are alternatives. Put all required conditions for each route together. The example does not implement a consent management platform. Use the site's authoritative eligibility decisions for each purpose. Deny when unknown. Never infer eligibility solely from the presence of a valid ID.

| Route | Combined conditions, in addition to the client, stream and event checks |
| --- | --- |
| Audit tag, accepted row | Verdict is `OK` and analytics storage for this use is allowed |
| Same audit tag, rejected row | Verdict matches `^(BAD_VERSION|BAD_ID|BAD_LIST)$` and rejection diagnostics are allowed |
| Existing GA4 destination | Verdict is `OK` and the GA4 use is allowed |
| Existing Meta test destination | Verdict is `OK` and this advertising use is allowed |

The template files are Code-tab bodies, not exported containers. The two audit triggers are mutually exclusive. Destination tags have their own permissions and do not wait for a successful warehouse write. Confirm the effective event field allowlist separately for each vendor. Configure and verify the destination's own duplicate handling before any live use. No real ad request or destination-side guarantee is included.

## Monitor and verify

- In the server Preview check accepted C twice, missing ID, a bad list, an unsupported version and a valid event with ads disabled. Use a test source that reaches the server directly for malformed cases because the site validator stops them. Confirm one audit write per eligible arrival, each outgoing request and the corresponding test destination response. Repeat outside Preview on a test deployment.
- In Cloud Logging select the tagging service and filter for `"NEWSLETTER_REJECTED"`. Create a [counter](https://docs.cloud.google.com/logging/docs/logs-based-metrics/counter-metrics). For the separate filter `"NEWSLETTER_WRITE_FAILED" OR "NEWSLETTER_CONFIG_ERROR"` configure a [log-based alert](https://docs.cloud.google.com/logging/docs/alerting/log-based-alerts) to the named owner. Verify delivery by simulating a failed write only in the isolated test project. The marker contains no event ID.
- [Schedule](https://docs.cloud.google.com/bigquery/docs/scheduling-queries) `sql/02-check.sql` hourly with the built-in `@run_time` parameter. It reads the server's records only, so it finds rejections, repeats and conflicts, but not lost sign-ups. Set a destination table, or the run fails with `A destination table must be set with SELECT statements`. See the command below. [Notify on a result row count above zero](https://docs.cloud.google.com/bigquery/docs/create-alert-scheduled-query), scoped to this scheduled query. The query returns one row per issue code. `issue_count` counts rejected observations or affected IDs. Monitor job failures separately. A stopped producer can yield zero alerts. Keep the independent browser check from [part 2](https://paolobietolini.com/posts/running-server-side-gtm-in-production-testing-updates-observability/).
- Expect a delay. In the live test, the row count alert opened seven minutes after the query ran. The alert for a failed write sent its email within a minute, but missed failures logged in the first two minutes after it was created.
- This small example scans the retained history for each ID, including repeats across hour boundaries. Rows arriving after a window has closed need a backfill or a delayed, overlapping window with alert suppression. A later conflict can revise a prior total. Set the retention period to cover the intended comparison window. Before scaling up, review scan costs, partitioning and a persistent per-ID state model.

Create the scheduled query from this directory. The dataset and the query must be in the same location.

```sh
python3 -c 'import json; print(json.dumps({
  "query": open("sql/02-check.sql").read(),
  "destination_table_name_template": "check_result",
  "write_disposition": "WRITE_TRUNCATE"}))' > /tmp/newsletter-check.json

bq mk --transfer_config \
  --project_id=your-project-id \
  --location=your-dataset-location \
  --data_source=scheduled_query \
  --display_name="Newsletter check" \
  --target_dataset=sgtm_demo \
  --schedule="every 1 hours" \
  --params="$(cat /tmp/newsletter-check.json)"
```

`WRITE_TRUNCATE` keeps only the latest result. Logged in as a service account, also pass `--service_account_name`.

### Find lost sign-ups

`sql/04-compare.sql` compares the server's rows with the site's own record, `sgtm_demo.web_signups`. It returns one row for each ID that is not in both exactly once.

1. After each confirmation, write the time and the ID to `web_signups`. Use the same condition as the accepted row on the server, or every sign-up without permission will look lost. The write must not go through sGTM, because a request that gets lost would then be missing from both records. This example does not include that endpoint. It depends on your site.
2. Schedule the query with the command above. Change the file to `sql/04-compare.sql`, the destination table to `compare_result` and the display name. Give it its own alert on a row count above zero.
3. Test the alert twice: once with only a missing B, once with only a repeated C. Together, C alone can set it off and hide that B is not caught.

An ID stays in the window for two runs, so a mismatch can alert twice. A server row that arrives more than an hour late is reported as lost until it arrives. The query has run in the offline test, not on BigQuery yet. A sign-up missing from both records does not show up here. For that, compare with the subscription service's own list.

## Review before release

The list owner defines a new subscription. Engineering owns ID creation. Analytics checks the mapping, views and test destination counts. Agree who handles alerts once the implementation is handed over. Record the names, contract version, GTM versions and test results on the release ticket. Retain the previous published versions and isolate the example so a rollback does not affect unrelated tags.

References: [sGTM APIs](https://developers.google.com/tag-platform/tag-manager/server-side/api), [template permissions](https://developers.google.com/tag-platform/tag-manager/server-side/permissions), [server Preview](https://developers.google.com/tag-platform/tag-manager/server-side/debug).
