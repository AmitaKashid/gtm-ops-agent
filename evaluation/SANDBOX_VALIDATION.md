# Public GTM sandbox: systematic rule validation

The public sandbox accepts seven bounded selections and constructs all other
facts as fixed fictional values. It executes the existing routing and CRM
presence-review functions in memory. It never connects to HubSpot, sends
messages, or persists events. The repeated event example is limited to one
request and does not demonstrate cross-request deduplication.

## Method

`tests/test_public_sandbox.py::test_all_648_bounded_scenarios_follow_the_documented_policy`
enumerates the Cartesian product of customer status (3), opportunity status
(3), territory (3), company size (3), intent (2), owner presence (2) and
amount presence (2): **648 combinations**. For every combination the test
checks the route and reason against a separately written reference decision
table, confirms the second identical event is marked duplicate within the
batch, and checks whether the single synthetic deal is a review candidate.

The decision table is written by the project authors from the same illustrative
policy; it is not independently labeled or representative of customer traffic.
A passing test does not prove live CRM correctness, security compliance,
production capacity, or improved sales outcomes. The field presence rule
marks an unreturned or empty value for verification, not as a confirmed defect.

At this policy version, the 648 combinations produce 4 sales, 12 nurture,
36 existing-owner, 216 customer-success, and 380 review proposals. Across
all combinations, 486 have at least one of owner or amount unavailable and
are review candidates. The grid weights choices evenly for coverage; these
counts are not market distributions. Every synthetic repeated event was
marked duplicate within its request.

## Reproduce

```cmd
cd /d C:\Users\User\gtm-ops-agent
.venv\Scripts\python.exe -m pytest tests\test_public_sandbox.py -v
node tests\public-sandbox-smoke.cjs
```

The matrix test reports failure if any route, reason, replay or CRM candidate
mismatches. Browser smoke checks exercise success, a stale response, and an API
failure. They do not measure real network latency or require external services.
The broader suite contains mocked integrations and environment-dependent tests;
report skipped tests separately. The live HubSpot integration is a separate,
operator-run local test, not a feature of this public sandbox.
