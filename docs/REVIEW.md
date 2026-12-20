# Submission review

## Method

The original 61 tests passed before changes. A separate set of 45 adversarial cases initially produced 30 failures. These examples deliberately target likely weaknesses, so the failure share is not a production error estimate. Four more scheduling checks, two complete fixture and export checks and three review tests brought the suite to 115. Three subsequent browser regression tests cover filter persistence, selection after reprioritization and export consistency, bringing the total to 118. The tests in test_fixture_audit.py enumerate expected decisions independently from the runtime classifier. No runtime rule branches on the sample message IDs, reference numbers, dates or row positions.

The replay below was checked against the downloaded inbox and ticket export. Times are local to the 11 December 2026 snapshot, UTC+05:30. Dates below are in December 2026. An appointment indicates a planned slot only.

| Email | Source evidence | Checked outcome |
|---|---|---|
| m01 | SR-40112, received 08:02 | 11th 10:00–13:00, later today. Replaced by m07 |
| m02 | KH-77821, mixer return | Refund referral, no payment claim |
| m03 | SR-39877, closed on export, repeat leak and consumer forum | Senior review, phone masked. No repeat booking |
| m04 | SR-40130, unassigned | Hinglish explanation without arrival date |
| m05 | SR-40087 | 12th 14:00–17:00 |
| m06 | Supplier payment reminder | Accounts only |
| m07 | SR-40112, received 09:41 | Same visit still in future. Related to m01, replaced by m15 |
| m08 | SR-40141, awaiting documents | Identity number masked, restricted, no attachment verification |
| m09 | SR-40155 | 15th 10:00–13:00 |
| m10 | SR-40102, awaiting part | No invented delivery estimate |
| m11 | Burning smell from microwave | Critical safety review without a technical reply |
| m12 | SR-40099 | 12th 10:00–13:00, replaced by m22 |
| m13 | SR-40126, planned 12th 14:00–17:00 | Dispatch review, no cancellation claim |
| m14 | SR-4011 | Incomplete. No partial match or disclosure |
| m15 | SR-40112, 12:22 during 10:00–13:00 | Third contact, senior review. No inference of missed appointment |
| m16 | Platform sales pitch | Excluded from customer queue |
| m17 | SR-40144, asks about tomorrow | 12th 14:00–17:00 matches next calendar day |
| m18 | KH-77960, return and money back | Refund referral without a payment claim |
| m19 | SR-40118 | 13th 10:00–13:00 |
| m20 | SR-40093, closed, alleged extra payment | Senior review. No assumption of guilt |
| m21 | SR-40160 | Well formed but absent. Request verification |
| m22 | SR-40099, asks about tomorrow | 12th 10:00–13:00. Latest suggestion for m12 group |
| m23 | Installation for third-party purchase | Booking team, no invented link or price |
| m24 | Lowercase spaced SR-40133 | Hinglish, 14th 14:00–17:00 |

## What changed

- Expanded hazard, repair failure, rescheduling and payment language. Uncertain order and promotional cases no longer receive automatic service clarification or dismissal. Checked additional English, Hindi and Hinglish phrasing.
- Masked passport-like IDs, grouped card numbers and additional Aadhaar formats. Prevented ticket assembly across subject and body and rejected additional malformed suffixes.
- Replaced the prior history scan with a latest-contact index. Kept explicit senders separate, excluded vendor and promotional contacts and preserved escalation context. A shared provider thread can connect a reference-free safety report without giving it the previous ticket's details.
- Added a conservative 24-hour snapshot limit for routine drafts and checks for conflicting ISO dates, numeric time ranges and inconsistent pending statuses. The threshold is a pilot assumption requiring client agreement.
- Added independent checks of every checked-in JSON and CSV row and all sample appointment windows. Tested leap day, offset conversion and window boundaries.
- Changed review callbacks to read current editor state. Corrections and escalations block drafts and can raise priority. Closed decisions leave the work queue and remain accessible in Inbox. Metrics use current decisions. Resets preserve the audit trail without inflating current edit counts.

## Limits of the evidence

All data is fictional. The repeated contacts are hypotheses. No verified customer ownership, live field system, production safety routing, authentication, real delivery or live model evaluation was available. Historical draft records remain visible for audit. No escalation button actually notifies an external team. Pattern-based extraction can miss unfamiliar phrasing, dates or private information. Before using real cases, require access controls, a verified sender-to-ticket relationship, a live status check, approved safety scripts and monitoring by a named owner. Evaluate a separately labeled sample before estimating coverage.
