# Scaling the supervised pilot

1,800 messages/week × 52 = 93,600/year. Dividing by 12 gives 7,800 per average month. Even with weekday concentration that's about 360 per workday. Measure peak arrivals and the oldest waiting case before adding workers.

## Next deployment

1. Connect one read-only Gmail API or Microsoft Graph mailbox for Outlook. Use notifications plus periodic reconciliation from a saved cursor, or start with polling. Persist a unique mailbox and provider message ID before acknowledging intake. Reconcile duplicates independently of probable conversation links.
2. Use a small application and one background worker with a durable database job table. Lease work transactionally, give urgent cases priority and limit concurrent requests. Retry transient failures with jittered exponential backoff and a cap. Quarantine exhausted jobs for staff replay. Alert on ingestion gaps, queue age, failures and ticket lookup misses.
3. Read live ticket and refund systems through separate least-privilege accounts. Verify sender ownership against the customer record and refresh the status before disclosure. Route failures to staff. Keep cancellations and money movements outside the worker.
4. Replace local reviewer labels with authenticated roles, restricted document access and named owners. Keep encryption, backups, access logs and redacted decision history. Agree retention periods with Kelvin, automate deletion including backup expiry and test restoration. Keep raw mail in the source system.
5. Shadow staff first. Label a representative holdout by language, intent and severity. Compare safety recall, disclosure errors, grounded facts, correction rates, time per case and missed contacts by version. Review every critical miss. Enable only approved, verified routine categories after signed acceptance criteria. A later delivery service would need a unique outbound key, reconciliation for uncertain sends, sampling, rollback and an emergency switch that immediately returns every case to review.

## Monthly planning model

All prices and timings below are illustrative USD assumptions, independent of vendor quotes. They exclude integration work, taxes, licenses and human review unless stated. Hosting = instances × monthly rate + storage/backups. Assume one $20 instance plus $5 for storage. Maintenance is incremental engineering time at $30/hour.

| Option | Calculation | Monthly estimate |
|---|---|---:|
| Rules and templates | $25 hosting + 1 hour maintenance | $55.00 |
| Existing local model machine | $25 hosting + $10 hardware allowance + 0.12 kW × 50 inference hours × $0.15/kWh + 2 hours maintenance | $95.90 |
| Optional hosted model | $25 hosting + 1.5 hours maintenance + $1.56 model calls | $71.56 |

For a hypothetical hosted workload, assume half of messages use one call each, excluding retries. Input = 7,800 × 0.5 × 400 = 1,560,000 tokens. Output = 7,800 × 0.5 × 100 = 390,000 tokens. Cost = input millions × $0.50 + output millions × $2 = $1.56. Reprice with measured usage and approved terms before choosing a vendor. No hosted provider is connected.

Human hours = monthly messages × minutes per message / 60. At four minutes each, the baseline is 520 hours. If 40% take two minutes with suggestions and the rest still take four, review takes 416 hours. Potential saving = 7,800 × 40% × (4 − 2) / 60 = 104 hours. Multiply hours by the loaded hourly rate for labour cost. This assumes no extra escalation workload. Validate with a timed pilot. One sample day cannot establish coverage or savings.
