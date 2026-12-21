const fs = require('node:fs')
const assert = require('node:assert/strict')
const read = path => fs.readFileSync(path, 'utf8')
const fixture = {eventId:'C', listId:'weekly', schemaVersion:'v1'}
const {signupStatus, pushSignup} = Function(read('web/signup.js')+'\nreturn {signupStatus,pushSignup}')()
const web = Function('signup','return ('+read('web/gtm-variable.js').replace('{{DLV - signup}}','signup')+')()')
const server = Function('require',read('server/verdict.js'))
const tag = Function('require','data',read('server/audit.js'))
const map = s => ({event_name:'newsletter_signup',event_id:s.eventId,list_id:s.listId,schema_version:s.schemaVersion})
const verdict = e => server(k => ({getEventData:key=>e[key],getType:x=>typeof x})[k])
for (const [fields,expected] of [
  [{},'OK'],[{eventId:123},'BAD_ID'],[{eventId:''},'BAD_ID'],[{eventId:undefined},'BAD_ID'],
  [{eventId:'a@b.test'},'BAD_ID'],[{eventId:'C\n'},'BAD_ID'],[{eventId:'x'.repeat(65)},'BAD_ID'],
  [{eventId:'x'.repeat(64)},'OK'],[{schemaVersion:'v2'},'BAD_VERSION'],[{listId:'unknown'},'BAD_LIST']
]) {
  const s = {...fixture,...fields}
  for (const result of [signupStatus(s),web(s),verdict(map(s))]) assert.equal(result,expected)
  const dl=[]
  assert.equal(pushSignup(dl,s),expected)
  assert.equal(dl.length,expected==='OK'?1:0)
}
const dl=[]
pushSignup(dl,{...fixture,email:'not-collected@example.org'})
assert.deepEqual(dl,[{event:'newsletterSignup',signup:fixture}])
assert.equal(verdict({event_name:'other'}),'OTHER')
const rows={bronze:[],rejected_events:[]}
const ads=[]; const logs=[]
async function receive(e,t,rights,fail=false,override) {
  const v=override||verdict(e)
  if (v==='OTHER') return
  // Simulated independent trigger decisions. There is deliberately no real outbound call.
  if (v==='OK' && rights.ads) ads.push(e.event_id)
  if (!(v==='OK'?rights.analytics:rights.diagnostics)) return
  let pending; const outcomes=[]
  const sandbox={
    getEventData:key=>e[key],getTimestampMillis:()=>t,logToConsole:x=>logs.push(x),
    BigQuery:{insert:(target,batch,opts)=>{
      assert.equal(target.datasetId,'sgtm_demo')
      if (!fail) rows[target.tableId].push(...batch)
      pending=fail?Promise.reject(new Error('simulated')):Promise.resolve()
      return pending
    }}
  }
  tag(k=>sandbox[k],{verdict:v,gtmOnSuccess:()=>outcomes.push('ok'),gtmOnFailure:()=>outcomes.push('fail')})
  if (pending) await pending.catch(()=>{})
  assert.deepEqual(outcomes,[(fail||override)?'fail':'ok'])
}
async function run(){
  const allowed={analytics:true,diagnostics:true,ads:false}
  const event=(id,list='weekly')=>map({...fixture,eventId:id,listId:list})
  await receive(event('A'),100,allowed)
  await receive(event('C'),200,allowed)
  await receive(event('C'),300,allowed)
  await receive(event(''),400,{...allowed,ads:true})
  await receive(event('blocked'),500,{})
  await receive(event('bad@value'),510,{})
  assert.deepEqual(ads,[])
  assert.deepEqual(rows.rejected_events,[{event_name:'newsletter_signup',received_ms:400,reason:'BAD_ID'}])
  assert.deepEqual(rows.bronze.map(r=>r.event_id),['A','C','C'])
  const initial=JSON.parse(JSON.stringify(rows))
  await receive(event('D'),600,allowed,true)
  await receive(event('D'),610,allowed,false,'BAD_TEMPLATE')
  assert.deepEqual(logs,['NEWSLETTER_REJECTED BAD_ID','NEWSLETTER_WRITE_FAILED bronze','NEWSLETTER_CONFIG_ERROR'])
  await receive(event('E'),700,{ads:true})
  await receive(event('E'),800,{ads:true})
  assert.deepEqual(ads,['E','E'])
  assert.deepEqual(rows,initial)
  process.stdout.write(JSON.stringify(initial))
}
run().catch(e=>{console.error(e);process.exitCode=1})
