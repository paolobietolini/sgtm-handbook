// Call once the subscription service confirms a new signup.
// The caller supplies the same opaque ID on a retry. Never create it on page load.
function signupStatus(s) {
  if (!s || s.schemaVersion !== 'v1') return 'BAD_VERSION'
  if (typeof s.eventId !== 'string' || !/^[A-Za-z0-9_-]{1,64}$/.test(s.eventId)) return 'BAD_ID'
  if (s.listId !== 'weekly' && s.listId !== 'monthly') return 'BAD_LIST'
  return 'OK'
}
function pushSignup(dataLayer, signup) {
  const status = signupStatus(signup)
  if (status === 'OK') {
    dataLayer.push({event: 'newsletterSignup', signup: {
      eventId: signup.eventId, listId: signup.listId, schemaVersion: signup.schemaVersion
    }})
  }
  // The host can count rejections by status. Never block the actual form.
  return status
}
