function () {
  var s = {{DLV - signup}};
  if (!s || s.schemaVersion !== 'v1') return 'BAD_VERSION';
  if (typeof s.eventId !== 'string' || !/^[A-Za-z0-9_-]{1,64}$/.test(s.eventId)) return 'BAD_ID';
  if (s.listId !== 'weekly' && s.listId !== 'monthly') return 'BAD_LIST';
  return 'OK';
}
