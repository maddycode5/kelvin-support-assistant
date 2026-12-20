# Kelvin — Intelligent Customer Support Assistant

Three people handle roughly 1,800 emails a week at Kelvin Home Appliances. This local prototype sorts the inbox, prepares grounded replies and puts urgent cases first. Local reviews stay on the host machine. The public demo isolates each browser session. There is no delivery integration.

**24 messages processed · 10 active drafts · 5 priority cases · 0 emails sent**

[Client note](CLIENT_NOTE.md) · [Audit of all 24 decisions](docs/REVIEW.md) · [Results](outputs/processed_emails.json) · [CSV](outputs/processed_emails.csv) · [Metrics](outputs/summary.json) · [Demo script](docs/DEMO_SCRIPT.md)

![Kelvin Support showing five priority cases and the supervised pilot banner](docs/overview.jpg)

## Public demo

Use `public_demo.py` as the Streamlit Community Cloud entry point with Python 3.13. It uses a separate in-memory SQLite database per visitor session. Refreshing clears the session. Model access and server-side file saving are disabled. The local `app.py` workflow below retains review history.

## Quick start

Use Python 3.11 or later. Tested on Windows with Python 3.13.3. From the project root run the standard-library pipeline with no package installation.

```sh
python main.py
```

This regenerates all three files in outputs/ and prints aggregate counts. Use a different output folder to keep the checked-in example intact when trying a different fictional input.

```sh
python main.py --input data/client-inbox.json --output tmp/replay
python run.py
```

The second command creates .venv, installs pinned direct dependencies locally and starts Streamlit. The first installation requires internet access and may take several minutes. Open the loopback URL printed in the terminal, usually [Kelvin Support](http://127.0.0.1:8501). Stop with Ctrl+C. On macOS or Linux use python3 if needed.

### Manual setup and tests

Windows PowerShell, without changing execution policy

```powershell
python -m venv .venv
.\.venv\Scripts\python -m pip install -r requirements.txt
.\.venv\Scripts\python -m pytest -q
.\.venv\Scripts\python -m streamlit run app.py --server.address 127.0.0.1
```

Linux or macOS

```sh
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python -m pytest -q
python -m streamlit run app.py --server.address 127.0.0.1
```

**119 tests passed** on the verified Windows run. Pytest covers synthetic inputs, the sanitized fixture, validation, mock model failures, temporary SQLite state and Streamlit navigation and review actions. No network or model is required for tests. The [110-second walkthrough](docs/DEMO_SCRIPT.md) is ready to record. No video is included.

## What the data supports

The [fictional input](data/client-inbox.json) has descriptive text, a client_brief object, an inbox array and an open_tickets_export object with an exported_at string and a tickets array. All 24 messages have unique string IDs, offset-aware timestamps, subjects and bodies. The brief calls this Thursday. The records are dated Friday, 11 December 2026. Replay uses the supplied timestamps.

- The 13 unique tickets include eight scheduled, two closed, one awaiting parts, one unassigned and one awaiting documents. Three lack dates and slots. The “open” export includes completed visit windows. A closed record cannot establish that the issue is resolved.
- The 07:00 IST export precedes the 08:02–16:40 inbox by 62 to 580 minutes. No live tracking, verified senders, reliable thread IDs, attachments, refund ledger or booking procedures were supplied. Never infer authority from possession of a reference.
- Sixteen emails matched an exact service ticket. Six needed no service lookup. One reference was incomplete and one well-formed key was absent. Neither received a guessed appointment. KH orders stay separate.
- Two messages contained sensitive identifiers. Two used Romanized Hindi mixed with English. One vendor reminder and one sales pitch illustrate why blanket customer responses are unsafe.

### Actual replay

| Measure | Result |
|---|---|
| Risk | 1 critical, 4 high, 7 medium, 12 low |
| Recommendations | 9 routine drafts, 2 grouped follow-ups, 2 clarification requests, 4 human reviews, 1 urgent escalation, 1 restricted review, 2 refunds, 1 accounts, 1 booking, 1 ignored promotion |
| Queue | 13 drafts generated, 3 superseded, 10 active. 20 cases await staff review including those 10 drafts |
| Follow-ups | m07 and m15 follow m01. The third contact escalated during the visit window. m22 replaces m12 |
| Future candidates | 7 current low-risk first-contact drafts without privacy flags. All still require identity and freshness checks |
| Failures and deliveries | 0 processing failures and 0 deliveries |

For example, m24 asks “sr 40133 kab hoga please batao”. Exact lookup returned SR-40133. The generated suggestion reads

> Hamare record mein SR-40133 ki visit 14 December 2026 ko 2:00 PM se 5:00 PM ke beech scheduled hai. Exact arrival time ka live update available nahi hai.

## How a decision is made

```mermaid
flowchart LR
  A[JSON] --> B[Validate and sort]
  B --> C[Mask identifiers]
  C --> D[Language and intent]
  D --> E[Exact ticket lookup]
  E --> F[Prior contacts]
  F --> G[Risk and routing]
  G --> H[Template and validation]
  H --> I[JSON and CSV]
  H --> J[Streamlit review]
  J --> K[(SQLite audit)]
```

Python dataclasses and regular expressions keep the core reproducible. The dashboard uses Streamlit and pandas. See [architecture and boundaries](docs/ARCHITECTURE.md).

Rules run in this order. Secondary intents and privacy flags survive routing.

1. Immediate hazards go to product safety, with no technical advice. Sensitive documents or attachment mentions require restricted review. Invalid input or suspected instruction overrides require manual inspection.
2. Misconduct, repeated failures and serious complaints go to senior staff. Cancellations require authorized dispatch review. Refunds go to the finance specialists.
3. Route supplier reminders to accounts, remove promotions from customer replies and send installation enquiries to booking.
4. Hold unsupported or low-confidence enquiries, unclear payment or order questions, mixed promotions and ambiguous records. Escalate repeated unresolved contact. Request verification for invalid, missing or absent routine references.
5. Hold closed tickets, unknown states, conflicting relative dates and missing or elapsed scheduled windows. Otherwise use the latest related contact, or draft for the matched scheduled, unassigned or awaiting-part record.

P1 is critical, P2 high, P3 medium and P4 low. Confidence describes rule evidence. It is uncalibrated. Related contacts require a matching provider thread or an exact shared reference plus context within seven days. Sender metadata must agree, including whether it is missing. Earlier decisions use only past evidence. Supersession changes the final queue while preserving original drafts. Planned dates are absolute and checked against receipt time. Routine drafting pauses if the snapshot is over 24 hours old at receipt. This conservative pilot assumption needs client approval. ISO dates and numeric time ranges are checked for conflicts. Natural-language date coverage is limited.

## Review and privacy

Search Inbox or filter by risk, intent, action, ticket state, language, review status, privacy or follow-up. Use Open message for details. Review Queue shows outstanding cases. Completed reviews remain in Inbox. A correction can elevate urgency and blocks approval. Escalations includes financial referrals. Reviewers can change the opening, save, approve, reject, escalate, correct classification, mark reviewed or reset. Only verified text variants pass validation. A correction is recorded separately and blocks approval. Reset appends a new event. Inspect Audit History or download reviewed files in Settings. If a browser blocks downloads, choose **Save both files locally** in Settings. This writes identical JSON and CSV files to a timestamped folder under local_exports/ on the machine running Streamlit. The folder is excluded from Git. Running the CLI leaves reviews untouched.

The public fixture masks the two fictional phone and identity values before publication. Tests use synthetic examples to exercise redaction. Outputs mask recognizable Aadhaar-like numbers, phones, email addresses, PAN patterns, Indian passport-like identifiers and some 16-digit card formats. CSV cells with formula prefixes are escaped. The app never inspects attachments. Patterns may miss names, addresses, unusual formats or obfuscated identifiers and can flag harmless text. The local reviewer selector provides attribution only. SQLite is local and unencrypted. Escalation records a routing decision locally and does not page anyone. Restricted review requires staff discipline. Do not load real mail or publish custom exports. The dashboard uses only the immutable sample. Custom inputs are CLI-only.

### Optional Ollama

Off by default. Set environment variables before starting the process. [.env.example](.env.example) documents defaults and is not automatically loaded. In PowerShell use `$env:USE_LLM="true"` or on Unix use `export USE_LLM=true`. Set OLLAMA_MODEL (default llama3.2:1b), OLLAMA_BASE_URL (default http://localhost:11434) and OLLAMA_TIMEOUT (default 3 seconds) as needed.

Only loopback HTTP is accepted. Eligible drafts expose intent and language alone to select a greeting. A strict integer choice cannot supply dates, change routing or send mail. Invalid or unavailable responses fall back to templates. The adapter was tested with mocks only. Use Settings to check local model availability.

## Next iteration

Start with verified customer ownership, read-only live ticket refresh and an approved urgent incident process. Measure edits, missed safety cases, disclosure errors and review time on a larger independently labeled sample before enabling any delivery. [Scaling and cost](docs/SCALING_AND_COST.md) models 7,800 messages/month and compares three illustrative options. Sample coverage is not an accuracy or savings estimate.

## Development disclosure

Codex inspected the supplied fixture, implemented the pipeline and dashboard, wrote tests, ran the replay, debugged the review workflow, checked browser layouts and drafted the documentation. The business rules and pilot assumptions still require Kelvin's approval.
