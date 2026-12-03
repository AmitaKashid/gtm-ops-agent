# CRM hygiene: rule evaluation

This benchmark runs the real CRM hygiene graph over 32 assistant-authored
synthetic cases. It checks stale, stuck, and incomplete issue types against
explicit labels, plus whether an unknown contact date generates a claimed age.
It does not call an LLM, HTTP service, external provider, or database.

The example policy treats known contact dates >=7 days as stale, known stage
dates >=14 days as stuck, and missing email, phone, owner, or value as incomplete.
Zero is a present value. Missing, invalid, or future dates are incomplete data;
they do not prove a specific age. The dataset was created while inspecting the
implementation and is not an independently reviewed holdout or evidence of
accuracy on real customer data.

The baseline run in `results/crm-rules-before.json` matched 25/32 exact issue
sets (78.1%), with micro precision 26/29 and micro recall 26/32. Two of three
unknown-contact cases generated an unsupported stale age. A simple stale-only
comparator matched 10/32 issue sets; it cannot detect other issue types by design.
The complete JSON includes the labels, predictions, source hashes and timings.

```cmd
cd /d C:\Users\User\gtm-ops-agent
.venv\Scripts\python.exe -m evaluation.crm_rules_benchmark --repeats 20 --output evaluation\results\crm-local.json
```

The script uses three warm-ups and, by default, five calls per case; the command
above uses twenty. Each case counts once in the quality metrics. The JSON also
records in-process p50 and nearest-rank p95, which exclude network, API,
database, provider and hosted cold-start latency. Timings vary with machine and
load and do not measure costs, user time savings or production performance.
Run only on fictional data. Independently reviewed holdouts and deployed-system
measurements are required before making general claims.
