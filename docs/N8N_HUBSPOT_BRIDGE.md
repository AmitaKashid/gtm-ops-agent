# Local HubSpot → n8n → GTM review

This opt-in experiment reads up to the first 100 deals from a fictional HubSpot
test account. An n8n Code node converts the two fields to presence booleans;
the local FastAPI service applies the same CRM review rule as the HubSpot CLI
and returns an aggregate. The API receives neither owner IDs nor amounts. The
n8n execution may still retain the original HubSpot response: use fictional
data and review access and retention before using any sensitive data.

The bridge is disabled unless `APP_ENV=development`, `PUBLIC_DEMO` is not
`true`, `N8N_CRM_REVIEW_ENABLED=true`, and a separate valid token is configured.
It is not a public or production service; Docker's API port is bound to the
host loopback interface and the n8n-to-API connection uses HTTP on the local
Docker network. Do not expose it on Render, put the bridge token in a browser,
or use it as multi-user authentication. No HubSpot writes or notifications occur.

## Setup

1. In `C:\Users\User\gtm-ops-agent`, create a random bridge token locally:

   ```cmd
   .venv\Scripts\python.exe -c "import secrets; print(secrets.token_urlsafe(32))"
   ```

   Keep that value private and do not send it in chat. It is separate from the
   HubSpot service key. Add the following entries to your local ignored `.env`
   file, replacing the placeholder with that token. If an entry already exists,
   edit it instead of creating duplicates. `APP_ENV=development` is already set
   on the Docker Compose API service.

   ```text
   PUBLIC_DEMO=false
   N8N_CRM_REVIEW_ENABLED=true
   N8N_CRM_REVIEW_TOKEN=<your-new-random-token>
   ```

2. Rebuild and restart the API, preserving your existing n8n data volume:

   ```cmd
   cd /d C:\Users\User\gtm-ops-agent
   docker compose up -d --build api
   docker compose ps
   ```

   Keep Docker Desktop and n8n running. Do not delete the n8n data volume.
3. In n8n, create a **new workflow** and import
   `n8n/workflows/hubspot_gtm_local_review.json`. This is a separate workflow;
   importing its JSON does not change the existing published workflow.
4. Open **Read test deals**, select the existing HubSpot test-account Bearer
   credential. Open **Run GTM CRM review**, create a separate Bearer Auth
   credential containing the bridge token from `.env` (not the HubSpot key).
   The URL `http://api:8000` is internal to the Compose network.
5. Save and run the **Manual test** trigger. Inspect the final **Run GTM CRM
   review** node. Confirm the number of deals and candidates against the CLI.
   If `truncated` is true the first-page report is incomplete. An absent value
   is a candidate for verification, not a confirmed missing CRM field.
6. To schedule the new workflow, verify the workflow timezone is
   `Europe/Berlin`, and publish it. If replacing the older inventory schedule,
   unpublish that schedule to avoid duplicate daily HubSpot reads. Verify a
   later scheduled execution while the computer and containers are running.

`401` means the bridge credentials do not match; `404` means it is disabled or
the API is not in the required local development configuration; `422` means the
payload shape is invalid. If n8n cannot connect, check `docker compose ps` and
that the API container was rebuilt after setting `.env`. Never share tokens or
raw HubSpot data when reporting a failure.

The public CRM demo remains a separate fictional example. This local workflow
is a working integration only after a real n8n manual execution is observed;
mock tests and successful builds do not prove external service connectivity.
