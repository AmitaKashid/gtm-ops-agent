const fs = require('node:fs'), assert = require('node:assert/strict');
const workflow = JSON.parse(fs.readFileSync('n8n/workflows/hubspot_gtm_local_review.json', 'utf8'));
assert.equal(workflow.active, false);
const transform = workflow.nodes.find(n => n.name === 'Minimize to field presence');
const endpoint = workflow.nodes.find(n => n.name === 'Run GTM CRM review');
assert.equal(endpoint.parameters.url, 'http://api:8000/integrations/n8n/crm-review');
assert.equal(endpoint.parameters.genericAuthType, 'httpBearerAuth');
assert.equal(endpoint.parameters.jsonBody, '={{ $json }}');
assert.equal(endpoint.credentials, undefined);
const run = response => new Function('$input', transform.parameters.jsCode)({first:()=>({json:response})})[0].json;
const result = run({results:[
  {id:'private-id', properties:{hubspot_owner_id:'private-owner', amount:'0', dealname:'private-name'}},
  {id:'id-2', properties:{hubspot_owner_id:null, amount:' '}}
], paging:{next:{after:'secret-cursor'}}});
assert.deepEqual(result, {records:[{owner_returned:true,amount_returned:true}, {owner_returned:false,amount_returned:false}], truncated:true});
assert(!JSON.stringify(result).includes('private'));
assert.throws(()=>run({results:[{properties:{amount:45}}]}), /type/);
assert.throws(()=>run({results:Array(101).fill({properties:{}})}), /Invalid/);
assert.throws(()=>run({results:[{properties:[]}]}), /Invalid/);
console.log('n8n local GTM payload minimization and template checks passed (offline)');
