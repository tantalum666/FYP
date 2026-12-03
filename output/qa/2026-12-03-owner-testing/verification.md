# Group 2 · Owner-initiated tests on the daily Mac

On 3 December 2026 the owner requested unrestricted manual testing. At 22:26 Hong Kong time the usual Mac rejected a voice call with `OPENAI_DAILY_BUDGET_REACHED` during local startup. It had not contacted the voice provider. The ordinary policy required enough available allocation for a US$2.50 reservation. Pending estimates from earlier requests were counted separately from measured usage.

## Current behavior

The trusted Mac installation opts into `DESK_OPENAI_OWNER_TESTING=meter_only`. An authenticated owner's voice, ordinary text, retained chat and newly commissioned owner-bound computer work can start without meeting the local daily, monthly or per-session spending ceilings. The old daily text/computer attempt cap also no longer blocks those OpenAI tests. Owner voice keeps its selected model, the one-minute silence behavior and existing transport lifetime. The original authorization term, login validation, privacy and transaction approval checks still apply.

Usage is recorded in the original ledger using the existing attempt IDs and charge kinds. An atomic marker identifies an owner test. Missing receipts retain their provisional accounting, complete receipts settle against the same attempts, and closing the mode leaves those records available. A scheduled job, delegated agent or another login cannot acquire this mode by sending a JSON flag. Background requests use the existing local budget. Usage-only testing disables the local spending cutoff for the owner; it does not change the provider account or its billing.

## Acceptance

| Ordinary entry or failure case | Observed outcome |
| --- | --- |
| Daily Mac microphone below the previous full-call minimum | The browser’s normal microphone action connected to GPT-Live 1.1 and the enrolled A3 v9 voice. A synthetic Mandarin microphone asked for “紫色雨伞”. The reply included those words, and the browser acknowledged playback of 1.9 seconds of returned audio. The provider supplied its final usage receipt and the original local attempt settled. |
| Exhausted daily and monthly test ledgers | The owner’s test started and recorded usage even above the original reserve. The same account in a separate worker still refused unbudgeted background spending. Duplicate attempt IDs and revoked sessions remained rejected. |
| Ordinary HTTP chat and SSE chat above the old call count | Both returned the configured test-provider answer. Unknown, agent and expired owner sessions could not select the exception. |
| A manual turn crosses Hong Kong midnight | The continuation could finish against its original scope and settle usage. The authorization term boundary remained effective. |

Installed application `0ba88ab5f882350e68bdf31502f7999f6ce9cd1d` on port 8831 with the prior conversations and sessions preserved. Checked 204 backend cases covering voice, text, billing, browser jobs, scheduled work and owner authority, all 450 frontend cases, TypeScript checking, the production build and affected-file Ruff checks. The real audio check used prerecorded synthetic input with a fresh browser profile. No room recording or purchase was involved.

Read the current FYP entry rules, current product and handoff, the recent voice and budget decisions, operator and ordinary text Sessions guides, the preceding daily voice incident and the actual reservation calls and protected ledger. Compared the installed transport's handling of final usage with the official Realtime cost documentation. Only the daily Mac operator configuration was changed. The source keeps the default governed mode for other deployments. [Anonymous check](checks.json) · [Operator guide](../../../desk-companion/docs/operator-guide.md) · [OpenAI Realtime usage](https://developers.openai.com/api/docs/guides/realtime-costs).
