# GTM Ops Agent

A demonstration workspace for lead analysis, email triage, meeting summaries, and CRM hygiene. A FastAPI service runs the workflows and serves a dashboard; a separate GitHub Pages copy can connect to the same service.

## Recruiter walkthrough

1. Open the [public demo](https://gtm-ops-agent.onrender.com/) or [GitHub Pages](https://amitakashid.github.io/gtm-ops-agent/). Select **Explore the GTM flow**, change the fictional signals, and run a scenario. No sign-in or model-provider key is required; the hosted API may take time to wake up.
2. Compare new prospects, existing customers and unknown status. See the route and reason, within-request replay handling, and CRM field review. These examples do not access HubSpot or change CRM data.
3. Explore the [evaluation](evaluation/CRM_RULES_BENCHMARK.md) and [engineering case study](docs/PORTFOLIO.md). The [workspace](https://gtm-ops-workspace.onrender.com/workspace-app) is a separate, membership-restricted preview.

## Design at a glance

```mermaid
flowchart TD
  A[Public example dashboard] --> B[FastAPI demo endpoint]
  C[Authenticated workspace] --> D[Workspace API and membership check]
  B --> E[Deterministic routing policy]
  D --> E
  D --> F[Organization data in PostgreSQL]
```

The routing policy makes a proposal; it does not persist event IDs across requests or take external actions. Lead, email and meeting analysis call an LLM provider and may be unavailable when its quota or configuration is exhausted. More detail: [engineering case study](docs/PORTFOLIO.md).

## Try the demo

Lead, email and meeting pages offer selectable, editable fictional examples. Live analysis uses the configured model and shows actual returned results; meeting results include extracted tasks, owners and deadlines. Prepared outcomes are illustrations and do not reflect edits. The CRM sample scan uses rule-based analysis. Competitor snapshot comparison and conversational onboarding planning run through the API using fictional inputs. The onboarding chat calls the configured model and shows a clearly labeled onboarding simulation, including Slack invitations when requested. No Slack or Google Workspace API call is made. External website scanning, real approvals and provisioning remain disabled in the hosted public demo.

Use fictional information only. Review generated output before relying on it. The free service may take a minute to wake after inactivity, and usage may be limited.

| Workflow | Demo behavior |
| --- | --- |
| Lead analysis | Estimates follow-up priority and drafts a response using the submitted message. No external company research is performed; qualification requires verification. |
| Email triage | Classifies manually entered email content and may draft a reply. It does not send the reply. |
| Meeting intelligence | Analyzes a pasted transcript and prepares a summary and action items. It does not create tasks in external systems by itself. |
| CRM hygiene | Scans editable sample deals with deterministic rules and shows each deal, calculation and alert. The demo does not connect to a CRM. |
| Competitor intelligence | Compare submitted feature and price snapshots; no website is fetched or verified. |
| HR onboarding | Describe a fictional request, answer follow-up questions, review the plan and run a simulation; no real action is taken. |

The demo is not a production system: there is no user authentication or tenant isolation, the request limit is in memory, and external provider access can fail or run out of quota. Do not submit personal, confidential, or customer information.

## Run locally on Windows

Requires Python 3.13 and a configured model provider. In Command Prompt:

```cmd
cd C:\Users\User\gtm-ops-agent
uv venv --python 3.13 .venv
uv pip install --python .venv\Scripts\python.exe -r requirements.txt
copy .env.example .env
```

Edit `.env` privately with your provider configuration. Keep `.env` and API keys out of Git and public messages. Set `GROQ_MODEL` to a model your account can access. Then:

```cmd
.venv\Scripts\python.exe -m uvicorn api.main:app --host 127.0.0.1 --port 8010
```

Open `http://127.0.0.1:8010/` for the dashboard, `/docs` for the API reference, and `/health` for a basic process health check. A healthy response does not verify every provider or workflow.

## Test

```cmd
.venv\Scripts\python.exe -m pytest tests -q
```

The [3 December 2026 CI run](https://github.com/AmitaKashid/gtm-ops-agent/actions/runs/47214399478) on commit `2f59af9` passed 187 tests, including PostgreSQL-backed checks. Automated tests include mocked providers; a passing test suite alone does not establish that external services are configured or that generated content is accurate.

To measure meeting action extraction against five synthetic development cases after deploying the reliability patch, run:

```cmd
.venv\Scripts\python.exe -m evaluation.meeting_actions --api-base https://gtm-ops-agent.onrender.com --output meeting-evaluation.json
```

This reports strict lexical task, owner, and deadline matches and separately counts unavailable runs. A correct paraphrase can fail the lexical check; five synthetic cases do not establish production accuracy. The command calls the configured model and results may vary. Do not publish claims until a run has been reviewed.

The [sandbox validation](evaluation/SANDBOX_VALIDATION.md) checks 648 combinations of fictional inputs against an explicit decision table. The [CRM rule evaluation](evaluation/CRM_RULES_BENCHMARK.md) records a reproducible before-and-after experiment on 32 synthetic edge cases. Its limitations and raw results are included; the numbers are not estimates of real-world accuracy.

The onboarding simulation includes a Slack invitation proposal. The [Slack onboarding guide](docs/SLACK_ONBOARDING.md) explains the developer sandbox and the work required for real invitations.

## HubSpot read-only review

The public CRM field-review page includes editable **fictional presence flags**, evaluated using the same insight rules as the connector; it does not access your HubSpot account. An operator can run `python -m integrations.hubspot --insights` with a privately configured read-only token. Results use record positions, not CRM identifiers, and unreturned properties require verification. The connector does not verify account type; no CRM write is performed. Last-modified is not customer-contact time. See [HubSpot read-only guide](docs/HUBSPOT_READ_ONLY.md).

## n8n workflows

See the [workflow status and limitations](docs/N8N_STATUS.md) for what has and has not been verified.

`n8n/workflows/` contains inactive workflow exports; importing, configuring and publishing a workflow is required to run it. A local n8n HubSpot inventory and a separate CLI review were run on three operator-reported test-account deals. The [n8n-to-GTM bridge](docs/N8N_HUBSPOT_BRIDGE.md) is disabled by default; the operator reported a local manual test using a HubSpot test account. A scheduled run has not been verified. A published local workflow runs only while its host and n8n are running. It does not update the public demo or write to HubSpot. See the [integration guide](docs/HUBSPOT_READ_ONLY.md).

## Licensing

See [LICENSE](LICENSE) for license terms and notices.

### Inbound routing preview and research

The signed-in workspace includes a fictional-data inbound routing preview. It proposes a route and explains the rule; it does not verify inputs, persist results, send messages, update a CRM or deduplicate across requests. Run `python -m benchmarks.inbound.run` for the reproducible synthetic demonstration. See [GTM engine research and roadmap](docs/GTM_ENGINE_RESEARCH.md) for the architecture choices, limitations and next milestones.
