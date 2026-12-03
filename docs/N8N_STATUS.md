# n8n workflow status

The JSON files are inactive importable templates, not evidence that an n8n
instance has imported, published or executed them. Hostnames such as
`http://api:8000` are Docker-network addresses and do not work as public URLs.
The public demo blocks the legacy competitor endpoint; the hosted workspace
has additional authentication boundaries. Slack nodes require credentials.

| Template | Offline finding | Live evidence |
| --- | --- | --- |
| Lead, email | Notifications now require `completed: true`; input is mapped as a JSON object. | No end-to-end execution verified. |
| Meeting | Sends only on `completed: true`; input is mapped as a JSON object. | No end-to-end execution verified. |
| CRM | Scheduled body contains fixed example records and a fixed 2026 date. It does not read HubSpot. | No end-to-end execution verified. |
| Competitor | Uses fixed websites and a fixed 2026 date. The public demo blocks this endpoint. | No end-to-end execution verified. |
| HubSpot inventory | Read-only first page; no retry or pagination in template. | Operator reported one local successful manual run; a timed execution remains unverified. |
| HubSpot to CRM review | Sends presence flags to the optional local bridge. | Operator reported a local manual result; scheduled execution remains unverified. |

Do not activate these exports against real accounts without authentication,
error handling, a safe target and an explicit review of outbound actions. The
changes to inactive templates do not alter any already imported n8n workflow;
they must be imported or updated separately and tested there. Never embed
credentials in workflow files.
