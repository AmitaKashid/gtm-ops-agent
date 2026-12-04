'use strict';
// Public client configuration is supplied by the same-origin API.
let issuer, clientId;
let routingLedgerEnabled = false, lastRoutingInput = null;
const redirectUri = location.origin + '/workspace-app';
async function loadConfig() {
  if (issuer && clientId) return;
  const allowedLoopback = location.protocol === 'http:' && ['127.0.0.1', 'localhost', '[::1]'].includes(location.hostname);
  if (location.protocol !== 'https:' && !allowedLoopback) throw new Error('Secure connection required.');
  const response = await fetch('/workspace-config', {cache:'no-store'});
  if (!response.ok) throw new Error('Workspace sign-in is not configured.');
  const config = await response.json();
  issuer = config.issuer; clientId = config.client_id;
  routingLedgerEnabled = config.routing_ledger_enabled === true; $('routing-ledger').hidden = !routingLedgerEnabled;
  $('hubspot-card').hidden = config.hubspot_review_enabled !== true;
}
let accessToken = null;
let organizations = [];
let sessionVersion = 0;
let accountRequestVersion = 0;
let crmRequestVersion = 0;
let dealRequestVersion = 0;
let workspaceScanVersion = 0;
let routingVersion = 0;
let hubspotVersion = 0;
const $ = id => document.getElementById(id);
const b64 = bytes => btoa(String.fromCharCode(...bytes)).replace(/\+/g, '-').replace(/\//g, '_').replace(/=+$/, '');
function message(text, error = false) { const box = $('message'); box.textContent = text; box.classList.toggle('error', error); }
function randomString() { return b64(crypto.getRandomValues(new Uint8Array(32))); }

async function signIn() {
  await loadConfig();
  const verifier = randomString(), state = randomString();
  const challenge = b64(new Uint8Array(await crypto.subtle.digest('SHA-256', new TextEncoder().encode(verifier))));
  sessionStorage.setItem('gtm_pkce_verifier', verifier);
  sessionStorage.setItem('gtm_pkce_state', state);
  const params = new URLSearchParams({client_id:clientId, redirect_uri:redirectUri, response_type:'code', scope:'openid', state, code_challenge:challenge, code_challenge_method:'S256'});
  location.assign(issuer + '/protocol/openid-connect/auth?' + params);
}

async function finishSignIn() {
  const params = new URLSearchParams(location.search);
  if (!params.has('code') && !params.has('error')) return false;
  const code = params.get('code'), returnedState = params.get('state');
  const expectedState = sessionStorage.getItem('gtm_pkce_state'), verifier = sessionStorage.getItem('gtm_pkce_verifier');
  sessionStorage.removeItem('gtm_pkce_state'); sessionStorage.removeItem('gtm_pkce_verifier');
  history.replaceState(null, '', location.pathname);
  if (!code || !expectedState || !verifier || returnedState !== expectedState) throw new Error('Sign-in could not be verified. Please try again.');
  await loadConfig();
  const body = new URLSearchParams({grant_type:'authorization_code', client_id:clientId, code, code_verifier:verifier, redirect_uri:redirectUri});
  const response = await fetch(issuer + '/protocol/openid-connect/token', {method:'POST', headers:{'Content-Type':'application/x-www-form-urlencoded'}, body});
  if (!response.ok) throw new Error('Sign-in failed. Please try again.');
  const data = await response.json();
  if (!data.access_token) throw new Error('No access token was returned.');
  accessToken = data.access_token; // Memory only: never persist tokens in web storage.
  return true;
}

async function api(path, options = {}) {
  const token = accessToken;
  const response = await fetch(path, {...options, headers:{...options.headers, Authorization:'Bearer ' + token}});
  if (token !== accessToken) throw new Error('Your workspace session changed.');
  if (response.status === 401) { accessToken = null; $('workspace').hidden = true; $('sign-in').hidden = false; $('sign-out').hidden = true; throw new Error('Your session has expired. Please sign in again.'); }
  if (response.status === 403) throw new Error('You do not have permission for this action.');
  if (!response.ok) throw new Error('The workspace could not complete your request. Try again.');
  return response.json();
}

async function loadAccounts() {
  const organization = $('organization').value;
  if (!organization) return;
  const requestVersion = ++accountRequestVersion, currentSession = sessionVersion;
  $('account-status').textContent = 'Loading…';
  const accounts = await api('/workspace/organizations/' + encodeURIComponent(organization) + '/accounts');
  if (requestVersion !== accountRequestVersion || currentSession !== sessionVersion || organization !== $('organization').value) return;
  const accountSelect = $('deal-account'); accountSelect.replaceChildren();
  for (const account of accounts) { const option = document.createElement('option'); option.value = account.id; option.textContent = account.name; accountSelect.append(option); }
  const container = $('account-list'); container.replaceChildren();
  if (!accounts.length) { container.className = 'table-wrap empty'; container.textContent = 'No accounts yet. Add a fictional company to get started.'; }
  else {
    container.className = 'table-wrap';
    const table = document.createElement('table'), head = document.createElement('thead'), tr = document.createElement('tr'), th = document.createElement('th'), body = document.createElement('tbody');
    th.textContent = 'Account name'; tr.append(th); head.append(tr); table.append(head);
    for (const account of accounts) { const row = document.createElement('tr'), cell = document.createElement('td'); cell.textContent = account.name; row.append(cell); body.append(row); }
    table.append(body); container.append(table);
  }
  $('account-status').textContent = accounts.length + (accounts.length === 1 ? ' account' : ' accounts');
  const selected = organizations.find(item => item.id === organization);
  const canWrite = selected && ['owner','admin','member'].includes(selected.role);
  $('account-name').disabled = !canWrite; $('account-form').querySelector('button').disabled = !canWrite;
  $('deal-submit').disabled = !canWrite || !accounts.length;
}

async function loadDeals() {
  const organization = $('organization').value;
  if (!organization) return;
  const version = ++dealRequestVersion, currentSession = sessionVersion;
  $('deals-status').textContent = 'Loading…';
  const deals = await api('/workspace/organizations/' + encodeURIComponent(organization) + '/deals');
  if (version !== dealRequestVersion || currentSession !== sessionVersion || organization !== $('organization').value) return;
  const container = $('deal-list'); container.replaceChildren();
  if (!deals.length) { container.className = 'table-wrap empty'; container.textContent = 'No deals yet.'; }
  else {
    container.className = 'table-wrap';
    const table = document.createElement('table'), body = document.createElement('tbody');
    for (const deal of deals) { const row = document.createElement('tr'); for (const value of [deal.name, deal.company, deal.stage, deal.owner_name || 'Unassigned']) { const cell = document.createElement('td'); cell.textContent = value; row.append(cell); } body.append(row); }
    table.append(body); container.append(table);
  }
  $('deals-status').textContent = deals.length + (deals.length === 1 ? ' deal' : ' deals');
}

async function loadWorkspace() {
  const currentSession = sessionVersion;
  const result = await api('/workspace/organizations');
  if (currentSession !== sessionVersion) return;
  organizations = result;
  const select = $('organization'); select.replaceChildren();
  for (const org of organizations) { const option = document.createElement('option'); option.value = org.id; option.textContent = org.name; select.append(option); }
  $('sign-in').hidden = true; $('sign-out').hidden = false;
  if (!organizations.length) { $('workspace').hidden = true; message('This user has no workspace membership. Ask an administrator to add one.'); return; }
  $('workspace').hidden = false; $('workspace-org-id').textContent = 'Selected organization ID: ' + select.value; message('Signed in. Use fictional data in this workspace preview.');
  await loadAccounts();
  if (currentSession === sessionVersion) await loadDeals();
}

$('sign-in').addEventListener('click', () => signIn().catch(() => message('Could not start sign-in. Check the workspace configuration and try again.', true)));
$('sign-out').addEventListener('click', () => { $('workspace-org-id').textContent = ''; sessionVersion++; accountRequestVersion++; crmRequestVersion++; dealRequestVersion++; workspaceScanVersion++; hubspotVersion++; $('hubspot-result').textContent = ''; $('hubspot-review').disabled = false; clearRouting(); accessToken = null; organizations = []; $('organization').replaceChildren(); $('account-list').replaceChildren(); $('deal-account').replaceChildren(); $('deal-list').replaceChildren(); $('account-status').textContent = ''; $('deals-status').textContent = ''; for (const id of ['account-name','deal-name','deal-stage','deal-owner','deal-value','deal-email','deal-phone','deal-contact-date','deal-stage-date']) $(id).value = ''; $('crm-result').textContent = ''; $('crm-workspace-result').textContent = ''; $('workspace').hidden = true; $('sign-in').hidden = false; $('sign-out').hidden = true; message('Signed out of this workspace. Your identity-provider session may still be active.'); });
$('organization').addEventListener('change', () => { $('workspace-org-id').textContent = 'Selected organization ID: ' + $('organization').value; accountRequestVersion++; dealRequestVersion++; crmRequestVersion++; workspaceScanVersion++; hubspotVersion++; $('hubspot-result').textContent = ''; $('hubspot-review').disabled = false; clearRouting(); $('account-list').replaceChildren(); $('deal-account').replaceChildren(); $('deal-list').replaceChildren(); $('account-status').textContent = ''; $('deals-status').textContent = ''; for (const id of ['account-name','deal-name','deal-stage','deal-owner','deal-value','deal-email','deal-phone','deal-contact-date','deal-stage-date']) $(id).value = ''; $('crm-result').textContent = ''; $('crm-workspace-result').textContent = ''; $('deal-submit').disabled = true; Promise.all([loadAccounts(), loadDeals()]).catch(err => message(err.message, true)); });
function clearRouting() {
  routingVersion++;
  for (const id of ['routing-domain','routing-size','routing-owner']) $(id).value = '';
  $('routing-customer').value = 'unknown'; $('routing-opportunity').value = 'unknown';
  $('routing-result').textContent = ''; lastRoutingInput = null;
  $('routing-record').disabled = true; $('routing-record').textContent = 'Record decision'; $('routing-record-result').textContent = '';
}
for (const name of ['input', 'change']) $('routing-form').addEventListener(name, () => {
  routingVersion++; lastRoutingInput = null; $('routing-record').disabled = true;
  $('routing-record-result').textContent = ''; $('routing-result').textContent = 'Run preview after changing the fields.';
});
$('routing-form').addEventListener('submit', async event => {
  event.preventDefault();
  const organization = $('organization').value, currentSession = sessionVersion, version = ++routingVersion;
  if (!organization || !accessToken) return;
  lastRoutingInput = null; $('routing-record').disabled = true; $('routing-record-result').textContent = '';
  const now = new Date().toISOString(), value = id => $(id).value;
  const boolean = id => value(id) === 'unknown' ? null : value(id) === 'yes';
  const input = {event_id: randomString(), event_type:value('routing-event'), occurred_at:now, country:value('routing-country'), company_domain:value('routing-domain').trim() || null, employee_count:value('routing-size') ? Number(value('routing-size')) : null, known_customer:boolean('routing-customer'), open_opportunity:boolean('routing-opportunity'), existing_owner:value('routing-owner').trim() || null};
  const button = $('routing-submit'); button.disabled = true; $('routing-result').textContent = 'Evaluating…';
  try {
    const result = await api('/workspace/organizations/' + encodeURIComponent(organization) + '/routing/preview', {method:'POST', headers:{'Content-Type':'application/json'}, body:JSON.stringify({as_of:now, events:[input]})});
    if (currentSession !== sessionVersion || version !== routingVersion || organization !== $('organization').value) return;
    const item = result.results[0];
    lastRoutingInput = input; $('routing-record').disabled = !routingLedgerEnabled; $('routing-record').textContent = 'Record decision';
    $('routing-result').textContent = `Proposed route: ${item.decision.replaceAll('_', ' ')}. Reason: ${item.reason.replaceAll('_', ' ')}.${item.owner ? ' Owner: ' + item.owner + '.' : ''} Preview only; no action taken.`;
  } catch (err) { if (currentSession === sessionVersion && version === routingVersion && organization === $('organization').value) $('routing-result').textContent = 'Could not preview the route. Check the fields and try again.'; }
  finally { button.disabled = false; }
});
$('routing-record').addEventListener('click', async () => {
  const organization = $('organization').value, currentSession = sessionVersion, version = ++routingVersion;
  const input = lastRoutingInput;
  if (!organization || !accessToken || !input || !routingLedgerEnabled) return;
  const button = $('routing-record'); button.disabled = true; $('routing-record-result').textContent = 'Recording…';
  try {
    const result = await api('/workspace/organizations/' + encodeURIComponent(organization) + '/routing/events', {method:'POST', headers:{'Content-Type':'application/json'}, body:JSON.stringify(input)});
    if (currentSession !== sessionVersion || version !== routingVersion || organization !== $('organization').value || input !== lastRoutingInput) return;
    $('routing-record-result').textContent = `${result.replayed ? 'Replayed the existing decision' : 'Recorded a new decision'}: ${result.decision.replaceAll('_', ' ')}. No external action was taken.`;
    button.textContent = 'Replay same event';
  } catch (err) { if (currentSession === sessionVersion && version === routingVersion && organization === $('organization').value) $('routing-record-result').textContent = 'Could not record this decision. Check that the ledger is configured and try again.'; }
  finally { if (currentSession === sessionVersion && version === routingVersion && input === lastRoutingInput) button.disabled = false; }
});
$('hubspot-review').addEventListener('click', async () => {
  const organization = $('organization').value, currentSession = sessionVersion, version = ++hubspotVersion;
  if (!organization || !accessToken) return;
  const button = $('hubspot-review'); button.disabled = true;
  $('hubspot-result').textContent = 'Reviewing test-account fields…';
  try {
    const data = await api('/workspace/organizations/' + encodeURIComponent(organization) + '/hubspot/review', {method:'POST'});
    if (currentSession !== sessionVersion || version !== hubspotVersion || organization !== $('organization').value) return;
    const r = data.result;
    $('hubspot-result').textContent = `Read ${r.deals_read} deals; ${r.candidates} have fields to verify (${r.checks_count} checks). ${r.truncated ? 'Additional records were not reviewed. ' : ''}${r.note}`;
  } catch (error) {
    if (currentSession === sessionVersion && version === hubspotVersion && organization === $('organization').value) $('hubspot-result').textContent = 'HubSpot review unavailable. Check your permissions and integration settings.';
  } finally { if (version === hubspotVersion) button.disabled = false; }
});
$('crm-scan').addEventListener('click', async () => {
  const organization = $('organization').value, currentSession = sessionVersion, requestVersion = ++crmRequestVersion;
  if (!organization || !accessToken) return;
  const button = $('crm-scan'); button.disabled = true;
  $('crm-result').textContent = 'Running sample scan…';
  try {
    const result = await api('/workspace/organizations/' + encodeURIComponent(organization) + '/crm/sample-scan', {method:'POST'});
    if (currentSession !== sessionVersion || requestVersion !== crmRequestVersion || organization !== $('organization').value) return;
    if (!result.completed || result.error) throw new Error('The sample scan could not be completed.');
    $('crm-result').textContent = `Scanned ${result.total_deals_count} sample deal(s). ${result.problematic_deals_count} need attention; ${result.total_alerts_count} issues found. No notifications sent.`;
  } catch (err) {
    if (currentSession === sessionVersion && requestVersion === crmRequestVersion && organization === $('organization').value) $('crm-result').textContent = 'The sample scan could not be completed. Try again.';
  } finally { button.disabled = false; }
});
$('account-form').addEventListener('submit', async event => {
  event.preventDefault(); const input = $('account-name'), name = input.value.trim();
  if (!name) { message('Enter an account name.', true); return; }
  const button = event.currentTarget.querySelector('button'); button.disabled = true;
  try { await api('/workspace/organizations/' + encodeURIComponent($('organization').value) + '/accounts', {method:'POST', headers:{'Content-Type':'application/json'}, body:JSON.stringify({name})}); input.value = ''; message('Account added.'); await loadAccounts(); }
  catch(err) { message(err.message, true); }
  finally { const selected = organizations.find(item => item.id === $('organization').value); button.disabled = !selected || !['owner','admin','member'].includes(selected.role); }
});
$('deal-form').addEventListener('submit', async event => {
  event.preventDefault(); const organization = $('organization').value, currentSession = sessionVersion;
  const value = $('deal-value').value;
  const body = {account_id:$('deal-account').value, name:$('deal-name').value.trim(), stage:$('deal-stage').value.trim(), owner_name:$('deal-owner').value.trim(), deal_value:value === '' ? null : value, contact_email:$('deal-email').value.trim() || null, contact_phone:$('deal-phone').value.trim() || null, last_contact_date:$('deal-contact-date').value, stage_changed_date:$('deal-stage-date').value};
  $('deal-submit').disabled = true;
  try {
    await api('/workspace/organizations/' + encodeURIComponent(organization) + '/deals', {method:'POST', headers:{'Content-Type':'application/json'}, body:JSON.stringify(body)});
    if (currentSession !== sessionVersion || organization !== $('organization').value) return;
    for (const id of ['deal-name','deal-stage','deal-owner','deal-value','deal-email','deal-phone','deal-contact-date','deal-stage-date']) $(id).value = '';
    message('Deal added.'); await loadDeals();
  } catch (err) { if (currentSession === sessionVersion && organization === $('organization').value) message('Could not add the deal. Check the fields and try again.', true); }
  finally { const selected = organizations.find(item => item.id === $('organization').value); $('deal-submit').disabled = !selected || !['owner','admin','member'].includes(selected.role) || !$('deal-account').value; }
});
$('crm-workspace-scan').addEventListener('click', async () => {
  const organization = $('organization').value, currentSession = sessionVersion, version = ++workspaceScanVersion;
  if (!organization || !accessToken) return;
  const button = $('crm-workspace-scan'); button.disabled = true; $('crm-workspace-result').textContent = 'Scanning workspace deals…';
  try {
    const result = await api('/workspace/organizations/' + encodeURIComponent(organization) + '/crm/scan', {method:'POST'});
    if (currentSession !== sessionVersion || version !== workspaceScanVersion || organization !== $('organization').value) return;
    if (!result.completed || result.error) throw new Error('Scan failed');
    $('crm-workspace-result').textContent = `Scanned ${result.total_deals_count} deal(s). ${result.problematic_deals_count} need attention; ${result.total_alerts_count} issues found. No notifications sent.`;
    for (const notification of Object.values(result.owner_notifications || {})) for (const alert of notification.alerts || []) { const item = document.createElement('p'); item.textContent = `${alert.deal_name}: ${alert.recommended_action}`; $('crm-workspace-result').append(item); }
  } catch (err) { if (currentSession === sessionVersion && version === workspaceScanVersion && organization === $('organization').value) $('crm-workspace-result').textContent = 'Could not run the scan. Add a deal and try again.'; }
  finally { button.disabled = false; }
});
finishSignIn().then(signedIn => signedIn && loadWorkspace()).catch(err => message(err.message, true));
