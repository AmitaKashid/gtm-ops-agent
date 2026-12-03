# HubSpot to CRM presence review

The existing read-only HubSpot CLI can optionally apply the application's CRM
presence check to two fields: the returned owner ID and deal amount. It emits
aggregate counts only; no deal ID, individual field value, or credential is
printed. The same client limits requests to 500 records, paginates, retries
bounded transient failures, and performs no writes.

## Run with fictional test data

Create a read-only test-account credential as described in
[HubSpot read-only setup](HUBSPOT_READ_ONLY.md). Keep the token in an ignored
`.env`, never in Git or a shared terminal transcript. In Windows Command Prompt:

```cmd
cd /d C:\Users\User\gtm-ops-agent
.venv\Scripts\python.exe -m integrations.hubspot --max-records 100 --crm-review
```

Compare the result with your test account. `review_candidates` counts distinct
records for which owner or amount was unreturned or empty. It is not a count of
confirmed defects: an unavailable property and an empty value both need manual
verification. A zero amount is present. `truncated: true` means more results
exist beyond the requested limit. The connector does not verify account type;
confirm the target is your fictional test account. Each run is a fresh read.

The source request does not obtain customer-contact timestamps, stage-entry
dates, or associated contact information. The stale-deal, stuck-stage,
contact-email and contact-phone checks are therefore **not evaluated**. In
particular, `hs_lastmodifieddate` must not be used as a contact date. Neither
this command nor the n8n inventory makes a CRM write, stores the report, sends
notifications, nor feeds the public demo. This CLI and the n8n workflow are
separate integrations. Results from mocked tests do not establish live behavior.
