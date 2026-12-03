# CRM hygiene: rule evaluation

## Decision and scope

The CRM hygiene workflow is deterministic: it does not call an LLM. This
experiment checks whether its alert types follow an explicit rule policy on
synthetic deals. It is an in-process graph experiment, not an HTTP, database,
cloud, production-load, or LLM benchmark.

The policy for this experiment is: a **known** last-contact date at least seven
days before the scan is stale; a **known** stage-change date at least fourteen
days before the scan is stuck; missing contact email, phone, owner, or deal value
is incomplete. Zero is considered a present deal value. Missing, invalid, and
future contact or stage dates are incomplete data, not evidence of a particular
number of days. This is an explicit product policy for the experiment; a real
company may choose different requirements.

`datasets/crm_rules_v1.json` contains 32 assistant-authored synthetic cases,
including boundaries and combinations. The cases and policy were created
alongside the fix after inspecting the implementation: **this is a targeted
regression set, not an independent holdout, human-labeled dataset, or evidence
of accuracy on real CRM data**. A separate, independently reviewed dataset is
needed before making generalization claims.

## Results from one run

| Measure | Before | After |
|---|---:|---:|
| Exact issue-set matches | 25 / 32 (78.1%) | 32 / 32 (100%) |
| Issue-level micro precision | 26 / 29 (89.7%) | 32 / 32 (100%) |
| Issue-level micro recall | 26 / 32 (81.3%) | 32 / 32 (100%) |
| Incomplete-data recall | 11 / 17 (64.7%) | 17 / 17 (100%) |
| Cases with an unsupported stale age | 2 / 3 unknown-contact cases | 0 / 3 |
| Graph errors across repeated invocations | 0 | 0 |

The seven originally mismatched cases were a zero-valued deal, three unknown or
future contact dates, and three unknown or future stage dates. The original code
used the fabricated value 999 when the contact date was missing or malformed.
The revision marks missing, malformed, or future dates as incomplete and avoids
claiming a known age; it also treats numeric zero as present.

A deliberately limited comparator that flags only known contact dates >=7 days
old matched 10 / 32 issue sets, with 8 / 32 issue-level recall. It cannot detect
incomplete or stuck deals by design; it is a simple scope comparison, not a
competing CRM product or a fair standalone detector of those issue types.

## Method and reproducibility

The two committed JSON reports were produced on the same machine and dataset,
before and after the code change, with three warm-up calls and 20 calls per case
(640 timed calls per version). Each logical case counts once in the quality
metrics. Micro precision and recall sum true positives, false positives and
false negatives across the three issue types. Exact match requires the full set
of issue types to match. Repeat consistency compares issue types, not every
field, owner message, or priority.

The reports record dataset SHA-256, source-file SHA-256 values, code revision,
Python and LangGraph versions, per-case expectations, results, errors and
in-process p50/p95. The p95 is the nearest-rank value. Latency varies by host
and load: the reported measurements exclude HTTP, authentication, PostgreSQL,
network, deployment cold starts and model calls. Do not describe them as
end-to-end latency, user time saved, monetary savings, or real-world accuracy.

```cmd
cd /d C:\Users\User\gtm-ops-agent
.venv\Scripts\python.exe -m evaluation.crm_rules_benchmark --repeats 20 --output evaluation\results\crm-local.json
```

The command runs locally and requires the project's installed dependencies; it
does not call an LLM provider or contact an external service. It exits nonzero
when the graph errors; mismatched case labels are reported for investigation,
not hidden. `crm-local.json` is a new local measurement and will differ in
timings and machine metadata. Do not put real customer data into this dataset.

To improve the evidence, assemble a separately reviewed, fixed holdout with
representative data and explicit labels, test the API and hosted workspace
under a documented load, and report cost and reliability only when measured.
