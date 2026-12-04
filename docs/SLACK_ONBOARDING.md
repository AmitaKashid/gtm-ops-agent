# Slack onboarding: current scope and sandbox path

The public onboarding chat extracts a fictional request, asks for missing
information and produces a review plan. A Slack request produces a simulated
invitation event. The simulation does not call Slack, create an invitation,
post a message, or record an approval. It is not production onboarding.

Slack documents a basic [developer sandbox](https://docs.slack.dev/tools/developer-sandboxes/)
for developers without a paid plan. Basic sandbox limits and signup requirements
may change. Create a sandbox through the Slack Developer Program and use test
accounts only; do not enter credentials in the public application or Git.

Slack's documented [admin.users.invite](https://docs.slack.dev/reference/methods/admin.users.invite/)
requires an Enterprise environment and an appropriately authorized user token.
No connector for this operation is enabled in the application today.

Before enabling real invitations, implement and test all of the following:

- Authenticated workspace access and organization-scoped Slack installation.
- Durable, expiring, single-use approvals bound to the exact invitation and
  the reviewer, including authorization checks at execution time.
- An idempotency strategy, duplicate detection, retries and audit events with
  credential and personal-data protection.
- Provider errors, revocation, rate limits and integration tests against the
  sandbox, followed by a security review.

A successful local or simulated test is not evidence that these protections or
a real invitation are operating. The public demo must never receive a Slack
admin token.
