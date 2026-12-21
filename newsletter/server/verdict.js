// Server variable template, Code tab. Read only the four paths below.
const read = require('getEventData');
const getType = require('getType');
if (read('event_name') !== 'newsletter_signup') return 'OTHER';
if (read('schema_version') !== 'v1') return 'BAD_VERSION';
const id = read('event_id');
const chars = 'abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789_-';
if (getType(id) !== 'string' || id.length < 1 || id.length > 64) return 'BAD_ID';
for (let i = 0; i < id.length; i++) {
  if (chars.indexOf(id.charAt(i)) < 0) return 'BAD_ID';
}
const list = read('list_id');
if (list !== 'weekly' && list !== 'monthly') return 'BAD_LIST';
return 'OK';
