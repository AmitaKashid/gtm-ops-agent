# GTM Ops Agent: engineering case study

## Problem and scope

A sales team needs to decide whether an inbound event concerns a new prospect, an existing customer, or an active opportunity. Incomplete information and retried events complicate that decision. This prototype explores explainable routing and CRM data-quality checks in an organization-scoped workspace. It uses fictional data; it is not a production CRM or an active outbound automation.

## Try it

- [Public demo](https://gtm-ops-agent.onrender.com/): select **Explore the GTM flow**, change fictional selections and run a scenario. The example uses fixed fictional inputs and returns a proposed decision and rule reason. No sign-in, model call, database write, CRM write or message is involved. A free-tier service can take time to wake.
- [GitHub Pages](https://amitakashid.github.io/gtm-ops-agent/): the same demo interface, configured to call the Render API. The service must be reachable and permit the Pages origin.
- [Signed-in workspace](https://gtm-ops-workspace.onrender.com/workspace-app): membership is required. This preview supports accounts, deals, CRM scans and a caller-supplied routing preview. Access is not provided to public demo visitors automatically.

## HubSpot read-only experiment

On 3 December 2026 the operator reported a local test-account CLI run with
3 deals over 1 page, no truncation and 1 review candidate because its amount
was unreturned or empty. The connector does not verify account type; an
unreturned value is not proof of a defect. The public CRM review demonstrates
the same rule with fixed fictional records, not live HubSpot data. The optional
[n8n-to-GTM bridge](N8N_HUBSPOT_BRIDGE.md) sends only presence flags to the
local API and requires a separate token; the operator reported a manual run
on three test-account deals. An automatic scheduled run remains to be verified. No CRM changes or notifications are performed.

## How the routing slice works

1. The public endpoint accepts one of three scenario names and constructs a fixed fictional event server-side. The workspace endpoint accepts a bounded batch after identity and organization membership checks.
2. Both call the same policy in `gtm_engine/routing.py`. A decision contains a route, a reason and an optional existing owner. Illustrative rules check event freshness, customer and opportunity status, DACH territory, supplied company size and event type.
3. Within a batch, identical event IDs and payloads are marked duplicate; if the same ID has different payloads, all variants are marked conflict. IDs are not retained across calls. No event is sent to another system.
4. Workspace data uses PostgreSQL and organization membership checks; the public sample endpoint does not read or write that data.

**Choice:** deterministic policy makes the rules testable and explanations reproducible. **Tradeoff:** the threshold is illustrative, input facts are unverified and the policy cannot predict conversion. An LLM is used in other workflows; it is not used to make the routing decision.

## Evidence and limits

| Measure | Observed | Scope |
| --- | --- | --- |
| Sandbox decision, replay and field review | 648/648 combinations | Synthetic grid checked against a project-authored reference table; [method](../evaluation/SANDBOX_VALIDATION.md). |
| CRM exact issue-set matches | 25/32 before, 32/32 after | 32 synthetic cases authored alongside the change; targeted regression evidence, not independent accuracy. |
| CRM incomplete-data recall | 11/17 before, 17/17 after | Same synthetic dataset and policy. |
| Routing rule scenarios | 15/15 matched | Synthetic cases written alongside policy, not independently labeled. |
| Routing replay | 75 inputs: 15 initial decisions, 60 duplicates | Repeated each case five times within one batch; no persistent idempotency and no real messages avoided. |

The [CRM experiment](../evaluation/CRM_RULES_BENCHMARK.md) provides methodology, raw result links and reproducibility instructions. Run the routing benchmark using `python -m benchmarks.inbound.run`. The numerical comparison is not evidence of revenue impact, real-world accuracy, saved work or production latency.

## Engineering decisions and next experiments

- Unknown is distinct from false: missing customer status routes to review rather than silently treating a customer as a new prospect.
- All conflicting payloads for a repeated ID are held instead of selecting whichever arrived first. Batch conflict detection is distinct from the optional, disabled-by-default database ledger described below.
- The public sample endpoint never accepts arbitrary lead information. The workspace requires sign-in and organization membership. These controls do not establish production-grade security or privacy compliance.
- The optional ledger has been exercised in a PostgreSQL test; it is not evidence of production operation. A read-only HubSpot CLI and a separate n8n inventory were run on three fictional test-account deals. The n8n-to-GTM bridge was reported working in a local manual test; the scheduled execution has not been verified. Next: explicit human approval before any external write, a separately reviewed holdout, and hosted latency/failure measurements.

## Resume wording grounded in the evidence

> Developed an organization-scoped GTM operations prototype with explainable inbound routing and CRM hygiene checks; evaluated a CRM rule revision on 32 synthetic edge cases, improving exact issue-set matches from 25 to 32. [Project repository](https://github.com/AmitaKashid/gtm-ops-agent)

Describe the cases as synthetic and authored alongside the changes when discussing the result. Review and adapt the wording to accurately reflect your own contribution and be prepared to explain the implementation and evaluation.

## Durable routing ledger (optional preview)

An optional, disabled-by-default workspace feature records a minimal decision
fingerprint in PostgreSQL. It reuses the first result for the same organization
and event key, rejects a changed payload with that key, and bounds storage at
1,000 events per organization. A transaction lock and a unique index protect
concurrent inserts. The raw input and owner name are not stored, although a
fingerprint is not anonymous. See [operations](../workspace_db/OPERATIONS.md)
for required migrations, grants, safeguards and limitations. It does not
perform external actions, provide a queue, or establish exactly-once delivery.
The [CI run](https://github.com/AmitaKashid/gtm-ops-agent/actions/runs/47211408928) used PostgreSQL 16 and passed 176 tests, including a test with 12 concurrent submissions that checks one first decision and 11 replays. This is a controlled synthetic test, not a production load test or hosted-deployment claim.
