# Building a measurable GTM engine

Research snapshot: 3 December 2026. This is a portfolio roadmap, not a claim that the system is ready for customer data.

## What the research suggests

| Source | Relevant design | Implication for this project |
| --- | --- | --- |
| [Clay: GTM engineering guide](https://www.clay.com/guides/how-to-do-gtm-engineering) | Source records, enrich, research, verify, then route. Provider waterfalls stop after a successful result. | Focus on a complete inbound use case. Keep enrichment and verification separate from model-generated research. |
| [HubSpot: lead scoring](https://knowledge.hubspot.com/lead-scoring/create-lead-scores) | Scoring can use both fit and engagement criteria. | Represent company fit and intent separately; calibrate thresholds against labeled outcomes before making predictive claims. |
| [n8n: execution history and retry](https://docs.n8n.io/workflows/executions/all-executions/) | Workflow runs can be inspected and retried. | A retry must not create another CRM action; build durable idempotency before connecting real actions. |
| [n8n: human approval](https://docs.n8n.io/integrations/builtin/app-nodes/n8n-nodes-base.gmail/message-operations/) | Workflows can pause for approval. | Put a human approval gate before external messages or changes to customer systems. |
| [European Commission: GDPR principles](https://commission.europa.eu/law/law-topic/data-protection/information-business-and-organisations/principles-gdpr_en) | Personal data processing requires purpose limitation, minimization, storage limits and safeguards. | Specify the purpose and retention for each field; use fictional data until privacy and legal requirements are reviewed. |

These are product documentation and legal guidance, not independent performance benchmarks. German outreach and personal-data processing require a context-specific legal assessment; the project does not establish legal compliance.

## Why Germany is a useful context

[Destatis reported on 24 November 2026](https://www.destatis.de/DE/Presse/Pressemitteilungen/2026/11/PD26_408_52911.html) that 37% of surveyed German enterprises with at least 10 employees used AI in 2026, versus 26% in 2025. Of enterprises already using AI, 35% reported using it for marketing or sales. Among the non-users that had considered AI, 61% cited privacy concerns and 47% cited incompatibility with existing systems; multiple responses were allowed. These are adoption statistics, not demand forecasts or results achieved by this project. They motivate transparent decisions, integration with existing systems, data minimization and usable operational controls.

## Current state

The project has an authenticated organization workspace, manually entered accounts and deals, a CRM hygiene scan and a hosted public demo. The workspace routing preview evaluates a maximum of 100 fictional, caller-supplied events under one illustrative rule set. It reports a reason, holds missing information for review, detects repeated IDs within the same request and marks all variants of an ID as conflicts if their payloads differ. It neither verifies the supplied facts nor reads a CRM, saves a run, sends messages, assigns sales representatives or performs external actions. Duplicate detection does not extend across requests. Scoring thresholds are examples, not evidence of commercial performance. The n8n templates are not a connected, activated production workflow.

Two interfaces currently exist: the public demo shows sample agent workflows, while the signed-in workspace manages organization data. The separate paths reflect how features were introduced; they do not represent integrated navigation or a single production application.

## Roadmap and acceptance evidence

1. **One coherent experience.** Make the signed-in workspace the main destination. Integrate navigation to CRM, routing and activity, with a clearly labeled public demo. Show decision reasons, input provenance, unavailable providers and errors. Test sign-in, session expiration, changing organizations and accessibility on desktop and mobile.
2. **Durable event processing.** Store event source, source event ID, organization and input hash; enforce a database uniqueness constraint and define behavior for conflicting payloads. Atomically claim and record jobs and use an outbox for external actions. Implement bounded retry with backoff, dead-letter review and observable run states. Test concurrent replay, crash recovery and tenant isolation with a real test database. Exactly-once delivery across systems is not guaranteed by a local database constraint; downstream idempotency must be tested.
3. **Real CRM in read-only mode.** Add one HubSpot test account connector, least-privilege OAuth scopes, signed webhooks and validated timestamps. Match known accounts and active opportunities before routing. Track source and freshness of each field, and maintain missing/unknown distinct from false. Test expired credentials, malformed data, pagination and provider outages. Do not write to a CRM in this step.
4. **Approval and controlled activation.** Implement organization membership and authorization for approvals, expiry, an audit trail, and idempotent downstream updates. Exercise with a sandbox and then connect one n8n workflow after credentials and ownership are configured. Verify duplicate deliveries, denied approvals and retries. Do not activate email or CRM changes just because a template exists.
5. **Evaluation and iteration.** Create independently reviewed fictional or permissioned labeled examples, separate development from held-out cases, and compare a simple baseline with each version. Record route-level precision/recall, unknowns sent to review, duplicate/conflict handling, p50/p95 latency, failure rate, and provider cost per completed run. Report sample size, error bars where applicable, versions, hardware and excluded failures. Measure human review time or pipeline impact only during a real, authorized study.
6. **Security and operations.** Threat-model tenant boundaries and outbound integrations; restrict rate and spending, redact logs, rotate credentials, test restores, define retention and deletion, review hosting regions/subprocessors and establish alerts. Complete security, privacy and legal reviews before using real customer data. A free-tier prototype is not a production SLA.

## What can be measured today

Run `python -m benchmarks.inbound.run` from the repository root. The current 15 synthetic cases were written alongside the rules; matching them is a regression check, not an independent accuracy estimate. A deliberately constructed 5x replay makes 75 events from those 15 cases. Within that one request, 15 initial decisions and 60 duplicates are reported. This is not a measured reduction in real duplicate messages, cost or processing time; the preview performs no external actions. The output includes a dataset hash so future runs can identify the exact cases.

Useful future portfolio claims must state the baseline, dataset, method and scope. For example: “Implemented an organization-scoped routing preview with rule reasons and batch conflict detection; validated 15 synthetic scenarios and a 75-event replay.” Do not present synthetic case matching as production accuracy or business ROI.
