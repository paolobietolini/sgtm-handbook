// Server tag template, Code tab. Text field "verdict" must be bound to the variable.
// Fire only on the newsletter route when diagnostics are permitted.
// Accepted observations need separate analytics permission in the trigger.
const read = require('getEventData');
const now = require('getTimestampMillis');
const bq = require('BigQuery');
const log = require('logToConsole');
const v = data.verdict;
if (read('event_name') !== 'newsletter_signup') {
  data.gtmOnSuccess();
  return;
}
const ok = v === 'OK';
const known = v === 'BAD_LIST' || v === 'BAD_ID' || v === 'BAD_VERSION';
if (!ok && !known) {
  log('NEWSLETTER_CONFIG_ERROR');
  data.gtmOnFailure();
  return;
}
const table = ok ? 'bronze' : 'rejected_events';
const row = {received_ms: now(), event_name: 'newsletter_signup'};
if (ok) {
  row.event_id = read('event_id');
  row.list_id = read('list_id');
  row.schema_version = 'v1';
} else {
  row.reason = v;
  log('NEWSLETTER_REJECTED ' + v);
}
const target = {datasetId: 'sgtm_demo', tableId: table};
bq.insert(target, [row], {ignoreUnknownValues: false, skipInvalidRows: false})
  .then(() => { data.gtmOnSuccess(); }, () => {
    log('NEWSLETTER_WRITE_FAILED ' + table);
    data.gtmOnFailure();
  });
