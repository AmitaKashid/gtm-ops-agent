const assert = require('node:assert/strict');
const fs = require('node:fs');
const vm = require('node:vm');

class Element {
  constructor() { this.value = ''; this.textContent = ''; this.children = []; this.hidden = false; this.listeners = {}; this.classList = {toggle() {}}; }
  addEventListener(name, callback) { this.listeners[name] = callback; }
  replaceChildren(...children) { this.children = children; this.textContent = ''; }
  append(...children) { this.children.push(...children); }
  querySelector() { return this.button ||= new Element(); }
}
const elements = {};
const element = id => elements[id] ||= new Element();
const pending = [];
const context = vm.createContext({
  document: {getElementById: element, createElement: () => new Element()},
  location: {search: '', pathname: '/workspace-app', origin: 'https://workspace.example'},
  sessionStorage: {getItem() {return null;}, removeItem() {}, setItem() {}},
  fetch: (url, options) => new Promise(resolve => pending.push({url, options, resolve})),
  URLSearchParams, TextEncoder, console,
});
vm.runInContext(fs.readFileSync('workspace_ui/app.js', 'utf8'), context);
const response = data => ({status: 200, ok: true, json: async () => data});

(async () => {
  vm.runInContext("accessToken='token'; organizations=[{id:'a', role:'member'}, {id:'b', role:'member'}]", context);
  element('organization').value = 'a';
  const first = vm.runInContext('loadAccounts()', context);
  element('organization').value = 'b';
  const second = vm.runInContext('loadAccounts()', context);
  assert(pending[0].url.endsWith('/a/accounts'));
  assert(pending[1].url.endsWith('/b/accounts'));
  pending[1].resolve(response([{name: 'Second account'}]));
  await second;
  pending[0].resolve(response([{name: 'Stale first account'}]));
  await first;
  const table = element('account-list').children[0];
  assert.equal(table.children[1].children[0].children[0].textContent, 'Second account');
  assert.equal(element('account-status').textContent, '1 account');

  const third = vm.runInContext('loadAccounts()', context).catch(error => error);
  element('sign-out').listeners.click();
  pending[2].resolve(response([{name: 'Private account'}]));
  await third;
  assert.equal(element('workspace').hidden, true);
  assert.equal(element('account-list').children.length, 0);
  assert.equal(vm.runInContext('accessToken', context), null);
  vm.runInContext("accessToken='token'; organizations=[{id:'a', role:'member'}]", context);
  element('organization').value = 'a';
  const scan = element('crm-scan').listeners.click();
  assert(pending[3].url.endsWith('/a/crm/sample-scan'));
  pending[3].resolve(response({completed:true, total_deals_count:1, problematic_deals_count:1, total_alerts_count:3}));
  await scan;
  assert.match(element('crm-result').textContent, /3 issues found/);
  const staleScan = element('crm-scan').listeners.click();
  element('sign-out').listeners.click();
  pending[4].resolve(response({completed:true, total_deals_count:1, problematic_deals_count:1, total_alerts_count:3}));
  await staleScan;
  assert.equal(element('crm-result').textContent, '');
  vm.runInContext("accessToken='token'; organizations=[{id:'a', role:'member'}, {id:'b', role:'member'}]", context);
  element('organization').value = 'a';
  const dealLoadA = vm.runInContext('loadDeals()', context);
  element('organization').value = 'b';
  const dealLoadB = vm.runInContext('loadDeals()', context);
  pending[6].resolve(response([{name:'Current deal', company:'Example', stage:'Proposal', owner_name:'Alex'}]));
  await dealLoadB;
  pending[5].resolve(response([{name:'Stale deal', company:'Other', stage:'Discovery', owner_name:'Bob'}]));
  await dealLoadA;
  assert.equal(element('deal-list').children[0].children[0].children[0].children[0].textContent, 'Current deal');
  element('deal-name').value = 'Private deal';
  element('sign-out').listeners.click();
  assert.equal(element('deal-name').value, '');
  assert.equal(element('deal-list').children.length, 0);
  context.crypto = require('node:crypto').webcrypto;
  context.btoa = value => Buffer.from(value, 'binary').toString('base64');
  vm.runInContext("accessToken='token'; organizations=[{id:'a', role:'member'}]", context);
  element('organization').value = 'a';
  element('routing-event').value = 'demo_request'; element('routing-country').value = 'DE';
  element('routing-domain').value = 'example.com'; element('routing-size').value = '50';
  element('routing-customer').value = 'no'; element('routing-opportunity').value = 'no';
  const routing = element('routing-form').listeners.submit({preventDefault() {}});
  assert(pending[7].url.endsWith('/a/routing/preview'));
  pending[7].resolve(response({results:[{decision:'sales', reason:'qualified_demo_request', owner:null}]}));
  await routing;
  assert.match(element('routing-result').textContent, /Proposed route: sales/);
  const staleRouting = element('routing-form').listeners.submit({preventDefault() {}});
  element('sign-out').listeners.click();
  pending[8].resolve(response({results:[{decision:'sales', reason:'qualified_demo_request', owner:null}]}));
  await staleRouting;
  assert.equal(element('routing-result').textContent, '');
  assert.equal(element('routing-domain').value, '');
  vm.runInContext("accessToken='token'; organizations=[{id:'a', role:'member'}]; routingLedgerEnabled=true; lastRoutingInput={event_id:'one', event_type:'demo_request'}", context);
  element('organization').value='a';
  element('routing-form').listeners.input();
  assert.equal(vm.runInContext('lastRoutingInput',context),null);
  assert.equal(element('routing-record').disabled,true);
  vm.runInContext("lastRoutingInput={event_id:'one', event_type:'demo_request'}", context);
  const record=element('routing-record').listeners.click();
  assert(pending[9].url.endsWith('/a/routing/events'));
  pending[9].resolve(response({decision:'sales',replayed:false})); await record;
  assert.match(element('routing-record-result').textContent,/Recorded a new decision/);
  const replay=element('routing-record').listeners.click();
  assert.equal(pending[9].options.body,pending[10].options.body);
  pending[10].resolve(response({decision:'sales',replayed:true})); await replay;
  assert.match(element('routing-record-result').textContent,/Replayed the existing decision/);
  const staleRecord=element('routing-record').listeners.click();
  element('sign-out').listeners.click();
  pending[11].resolve(response({decision:'sales',replayed:true})); await staleRecord;
  assert.equal(element('routing-record-result').textContent,'');
  assert.equal(vm.runInContext('lastRoutingInput',context),null);
  const saved = {};
  context.sessionStorage = {getItem: key => saved[key], setItem: (key, value) => {saved[key] = value;}, removeItem: key => {delete saved[key];}};
  context.crypto = require('node:crypto').webcrypto;
  context.btoa = value => Buffer.from(value, 'binary').toString('base64');
  context.location = {protocol:'https:', hostname:'workspace.example', origin:'https://workspace.example', pathname:'/workspace-app', assign: value => {context.destination = value;}};
  context.fetch = async url => { assert.equal(url, '/workspace-config'); return response({issuer:'https://identity.example/realms/test', client_id:'web'}); };
  await vm.runInContext('signIn()', context);
  const target = new URL(context.destination);
  assert.equal(target.origin, 'https://identity.example');
  assert.equal(target.searchParams.get('redirect_uri'), 'https://workspace.example/workspace-app');
  assert.equal(target.searchParams.get('code_challenge_method'), 'S256');
  assert(saved.gtm_pkce_verifier && saved.gtm_pkce_state);
  console.log('Workspace ignores stale responses, clears data on sign-out, and starts hosted PKCE sign-in.');
})().catch(error => { console.error(error); process.exit(1); });
