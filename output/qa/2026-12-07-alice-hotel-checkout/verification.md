# 2026-12-07 · Hotel sandbox checkout in Alice

## Ordinary chat

Open the existing Mac Alice text conversation and ask to test-book a hotel. Include the city, check-in and check-out dates, adult count and test guest nationality. An example is “帮我测试预订香港酒店，12月15日入住17日退房，1位成人，国籍代码HK”. Select the hotel, review the room and verified total, then select “Confirm test payment and book”. The card uses a fictional guest and the published Stripe test Visa. A confirmed purchase shows the original Nuitée hotel confirmation and the verified test payment state.

## Verification

- Checked the sealed application at `fb7579104acd6cbb76ae29f6f51f36027e3d0648` in isolated Chrome at 1190 × 780. The request used the regular text composer and a fixture for the model's tool call. The actual Nuitée Hotels sandbox and its Stripe test payment handled search, prebook, card authorization, the booking and independent status reads.
- Selected Cordis, Hong Kong, Superior, for 2026-12-15 to 2026-12-17. The approved total and the verified supplier and processor amount were HK$2,740.24. One approval yielded one sandbox booking. Nuitée returned `CONFIRMED` with a hotel confirmation code and the original Stripe test intent read as `succeeded`. The same test login loaded the completed receipt after refreshing with text history enabled.
- The backend regression tests reject altered amounts and other logins. They verify that a repeated status request and a lost booking acknowledgement recover the original booking without another booking submission.
- The related backend suite passed all 230 checks. All 450 frontend checks, the production Web build, Ruff and Git diff whitespace validation also passed. The backend suite reported a Starlette TestClient deprecation.
- The regular Mac server on port 8831 was updated to this build. The served build identity and the operator's settings, sessions and stored messages were checked after startup. The data opened with 150 existing tables and one new hotel checkout table. The previous executable is retained for rollback.

## Scope

Hotel checkout uses the ordinary signed-in text surface and the original Nuitée sandbox quote. The application reuses the existing provider-hosted Stripe test card component, with booking tied to the specific approved quote and account. Production quote access still requires supplier enrollment. Spoken hotel checkout and the production transaction were outside this acceptance.

Reviewed the project entry instructions, current product and handoff sections, recent travel decisions and the prior hotel capability evidence. Checked the hotel supplier, protected reviews, conversation history, checkout UI and release validation. Updated the [product contract](../../../product.md), [handoff](../../../handoff.md), [decisions](../../../decision-log.md), [work log](../../../work-log.md) and [provider notes](../../../desk-companion/docs/live-flight-agent.md).

[Nuitée booking API](https://docs.nuitee.com/reference/post_rates-book) · [Booking lookup](https://docs.nuitee.com/reference/get_bookings) · [Stripe Elements integration](https://docs.nuitee.com/docs/direct-stripe-integration-stripe-elements)
