# HubSpot: read-only developer test-account preview

## Purpose and current status

This standalone operator tool requests up to 500 deals from HubSpot and reports aggregate field coverage: stage, owner, amount (including zero), and last-modified presence. It makes **GET requests only**. It does not create or update deals, send messages, store records, expose credentials to a browser, connect to the public dashboard, or automatically activate n8n. It is not a CRM hygiene score or an indication of revenue impact.

The API is pinned to HubSpot's documented [September 2026 deal list endpoint](https://developers.hubspot.com/docs/api-reference/latest/crm/objects/deals/get-deals). Only four deal properties are requested. Unreturned/empty values are not proof that the CRM field is missing; a property can also be unavailable or omitted. Last modified is **not** last customer contact: do not infer stale-contact age from it.

The client requests fixed `https://api.hubapi.com` URLs, does not follow redirects or provider-supplied page links, limits pages and results, rejects repeated cursors or duplicate IDs, and retries transient failures at most twice. It respects numeric short `Retry-After` values; when the delay is over five seconds or cannot be parsed, it stops and asks the operator to retry later. The error message contains neither provider response bodies nor credentials. The CLI behavior is tested with mock HTTP responses. The operator also reported a run against a HubSpot test account on 3 December 2026: 3 deals, 1 page, no truncation and 1 review candidate due to an unreturned or empty amount. The connector does not verify account type; an unreturned field is not a confirmed defect.

## Set up a free test account

According to [HubSpot](https://developers.hubspot.com/developer-platform-basics), you can create a free developer account and a separate developer test account with sample data. Confirm current conditions in HubSpot before signing up. Use **fictional data only**. Do not connect a real company's CRM to this preview.

Create a service key for the test account with `crm.objects.deals.read` only, following the [current HubSpot developer platform](https://developers.hubspot.com/). HubSpot is retiring creation of legacy non-project private apps; available controls may differ by account and current platform version. Treat the key like a password. Do not paste it in chat, add it to Git, or put it in a public dashboard.

## Run on your PC

In the existing ignored `.env` file, privately add a `HUBSPOT_ACCESS_TOKEN` entry. Preserve your existing entries. Then in Command Prompt:

```cmd
cd /d C:\Users\User\gtm-ops-agent
.venv\Scripts\python.exe -m integrations.hubspot --max-records 100
```

The result shows counts only; no names, deal IDs, emails, token or individual amounts are printed. The program cannot verify whether an account is a test or production account: the operator must confirm the target. An empty account yields zero records; add or use fictional sample deals in HubSpot to exercise the report. API access, rate limits and account features depend on HubSpot's current terms and plan.

To run offline tests without a HubSpot key:

```cmd
.venv\Scripts\python.exe -m pytest tests\test_hubspot_readonly.py -q
```

## Why the n8n workflows are inactive

The five JSON files under `n8n/workflows` are export templates with `active: false`. Merely storing or mounting these files does not import, publish or run workflows. Several target `http://api:8000`, a Docker Compose network address, and use Slack nodes that require credentials. That address is not a public URL for the hosted workspace. The hosted workspace also intentionally blocks unauthenticated legacy workflow endpoints. A running n8n instance, imported workflow, correct authenticated target, permissions and a published trigger are required.

Start with **one** controlled workflow: a schedule or manual trigger reads fictional HubSpot deals, generates a review report, and records the outcome. Validate permission scope, errors, retries and duplicate behavior in the test account first. Add approval before any CRM writes or outbound messages. Do not describe the workflow as active until an execution is observed. A developer test account, a running n8n instance and its configuration are still required.

## Next evidence

Measure against a fixed, reviewed fictional dataset: number of deals read, API requests, failures, field coverage, percentage explicitly marked unknown, retries and scan duration. Keep mock tests separate from real HubSpot integration results. Compare with a baseline only on the same records, and avoid claims about time saved or sales outcomes without an actual study.

## Optional n8n workflow

`n8n/workflows/hubspot_readonly_inventory.json` is an importable **draft** with a manual trigger and a daily 09:00 Europe/Berlin schedule. It requests the first 100 deals and shows aggregate field coverage in the execution result; `truncated` indicates another page. It does not write to HubSpot or send a notification. Unlike the CLI it does not paginate or retry. Verify the effective workflow timezone in n8n after import; a local trigger test displayed America/New_York despite the export specifying Europe/Berlin.

To activate after creating a fictional test account: start your own n8n instance, import the JSON file, create a **Bearer Auth** credential containing the test-account service key, select it in **Read test deals**, and run the manual trigger. Inspect the result, then publish the workflow and confirm a scheduled execution in n8n. The schedule runs only while the n8n instance is running. The workflow is not live merely because the JSON is committed. n8n execution history may retain the raw HubSpot response; use fictional data and configure access and retention before using any real data. On 3 December 2026, a screenshot of a local n8n instance showed this workflow published and green checks for the schedule trigger, HTTP request, and summary node. The operator reported an aggregate result of 3 deals, with stage, owner and last-modified returned for 3, amount returned for 2, and `truncated: false`; the operator also reported setting the timezone to Europe/Berlin. The screenshot does not independently confirm the account, values, timezone or a timed execution. The imported workflow is local to that n8n instance; the repository JSON remains inactive by default.

The optional [local n8n-to-GTM bridge](N8N_HUBSPOT_BRIDGE.md) connects a new n8n workflow to the CRM presence rule using only field-presence flags. It is disabled by default; a real end-to-end execution has not yet been verified.


## Per-record presence insights

For an operator-controlled test account, `.venv\Scripts\python.exe -m integrations.hubspot --insights` produces a record-position breakdown and suggested verification checks from the same bounded read-only fetch. These positions are not durable IDs and cannot be used as links back to a HubSpot record. Missing or unreturned fields are not proof of defects. The tool does not write CRM records, create tasks, send notifications or classify deals based on last customer contact. The public dashboard uses fictional, user-editable flags and never accesses the operator's token or account.

## Optional hosted workspace test-account review

The authenticated workspace can optionally run the same read-only review for
one configured organization. It is disabled by default. Configuration belongs
on the workspace service, never in the public dashboard or Git:

- `WORKSPACE_HUBSPOT_ENABLED=true`
- `WORKSPACE_HUBSPOT_ORGANIZATION_ID=<one workspace organization UUID>`
- `WORKSPACE_HUBSPOT_ACCESS_TOKEN=<read-only test-account token>`

Only an authenticated owner or admin of that organization may invoke the
endpoint. It reads at most 100 records; `truncated` means more may exist. It
returns field-presence insights only; no HubSpot changes are made. A production
rollout still requires a real security and privacy review, a durable audit trail,
separate per-tenant credentials and integration testing. Do not configure this
against a real company's CRM for the public demo. The GitHub Pages demo uses
fictional inputs and cannot access the credential.
