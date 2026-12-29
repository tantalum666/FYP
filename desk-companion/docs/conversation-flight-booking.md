# Flight booking in Alice’s ordinary conversation

The everyday Mac uses [Nuitée Connect](live-flight-agent.md) for new flight searches and verification. Ask for test flights to try the simulated ticketing flow. The original test merchant, captured total and issued test ticket are individually verified in [the current acceptance record](../../output/qa/2026-12-12-commerce-continuity/verification.md).

## Historical LetsFG test path

The following older commands belong to installations with the previous supplier enabled.

In the [classroom agency checkout](classroom-commerce.md), Nuitée Air supplies the test ticket and FYP collects the traveller’s exact fare on its separately enrolled Stripe test account. The normal live seller and older hosted test-card lane continue to use their existing original orders.

For a real ticket, the separate [live supplier connection and booking contract](live-flight-agent.md) covers original offers, return journeys, checked baggage, owner approval and independently verified payment.

An owner can ask Alice to book one fictional adult on a one-way base fare in HKD. Supply the airports and date. A flight number, airline, nonstop requirement or maximum HKD total narrows the search. If the sandbox has no exact match or cannot verify a required checked weight, Alice asks for a change. A real-market price lookup continues through the existing public research tools. [Conversation acceptance](../../output/qa/2026-11-19-alice-flight-conversation/verification.md) · [LetsFG sandbox contract](https://letsfg.co/developers/docs/api-sandbox/index.html).

## Hong Kong fare amounts

An imported Kiwi result supplies its currency and integer minor units. Chinese chat and the quote card show a listed amount such as **HK$3,389.59**. Mandarin and Cantonese read the same amount as **三千三百八十九点五九港元**. A zero directly after the decimal is spoken when it changes the amount. Baggage and final checkout totals retain their own verification status.

A Chinese fare readback sends the verified amount into the owner's existing Live voice session. The desk buffers that utterance before playback and compares the provider's caption with the expected decimal wording. It releases the original PCM for a match. An uncertain or mixed-unit attempt can request one correction in the same session, followed by the written price if the wording remains unconfirmed. [Regression and audio-readback evidence](../../output/qa/2026-11-23-hkd-readback/verification.md).

## Owner journey

1. Type a request in the ordinary composer. For example, “帮我用 LetsFG 订 11 月 25 日香港 HKG 到东京羽田 HND 的 FR4315 测试机票，一位成人，无托运行李。先给我看总价。” Specify the year when it is ambiguous. To exercise an increase, explicitly ask to rehearse a mid-booking price change.
2. For the first fare, Alice’s official Session calls `sandbox_flight_quote`. It searches the fixed sandbox endpoint using only route, day, party size and currency. The card shows selected segments, local dates/times, passenger count and the displayed HKD total. This phase creates no supplier order. The owner can confirm or cancel on the card and can answer in the current composer.
3. The server ties the decision to the signed-in owner, chat, review version and amount. It saves the approval before posting the provider’s fictional passenger and a stable idempotency key. The provider supplies its simulated Visa. Full software access still requires confirmation for each price.
4. If the provider asks about an increase, Alice shows the old and new totals and the supplier deadline. A fresh provider read must still match that round before a new decision can be sent. The owner may decline. A missing answer can expire and release the hold. Increases requested for a rehearsal use the provider’s human-paced scenario.
5. The conversation polls the original booking. It shows a reservation reference and simulated charge only after a terminal sandbox record matches the selected offer, currency, approved charge and test card. The displayed hold can differ from the final approved charge. Ask Alice for the test booking reference or payment result to reopen the conversation’s verified record.

## Missing flight and stopping an order

If the named flight is absent, Alice can show up to three eligible alternatives from the same sandbox search. In the original chat, say “show my original flight options” to see the same flights, in their original order, with the fares seen at the time. The same owner login can reopen the list after the desk restarts. Say “take the second one”, “选第二班”, or give the offered flight number. When several lists match, Alice shows their routes, dates and list numbers. “Select option 2 from flight list 1” identifies one departure.

Alice rechecks that departure and arrival against current inventory using the original route, date, traveller count, carrier, direct-flight requirement and price ceiling. A calendar-screened choice is checked against the current desk calendar. The card shows the current fare and requires a fresh approval, even when the price stays the same. If the departure has moved, sold out or exceeded the budget, you can choose another original option. Selecting a different option replaces the pending approval for that list. “Cancel flight list 1” closes it. Submission also closes the shortlist, and forgetting the conversation removes access to it. Older cards still support their original actions. Replies saved before shortlists were associated with a chat need a new search to recover the options after a restart.

You can tighten the budget when selecting, for example “Select option 2 from flight list 1, at most HK$32” or “选航班清单1的第二班，总价不超过32港元”。 The lower ceiling stays with that list, including after a failed recheck or a restart. Other changes to the search terms can be requested in a separate search.

The ordinary chat can stop a booking that is already underway. A stop response can be immediate, pending, too late, or referred to a person. Alice checks the original supplier booking for a terminal release, charge and PNR. A captured ticket remains subject to the seller's fare rules. The owner can revisit a stopped or completed order in the original chat after a backend restart. [Simulator and provider acceptance](../../output/qa/2026-11-21-commerce-aftercare/verification.md) · [LetsFG stop contract](https://letsfg.co/developers/docs/api-sandbox/index.html#5-stop-a-booking).

Tapping a time-and-price row makes the same selection as typing its option number. A previous Simulator selection of the second option AF3258 returned a fresh HK$55 approval card without creating a supplier booking. When a chat contains multiple orders, use the original booking card or identify the flight, for example “查回航班 AF2979 的取消结果”. The running desk can read an in-progress booking or a new price while the conversation is away. It never submits a booking or answers a supplier question from that worker. [Order presentation and follow-up](../../output/qa/2026-11-21-quiet-order-followup/verification.md).

## Flights that fit the desk calendar

Ask Alice to avoid calendar conflicts, for example “查香港去东京羽田的直飞航班，不超过 HK$50，避开我的桌面日程”。 The comparison uses the owner's locally saved calendar and the same ordinary Session quote Function. If the named service overlaps a busy entry, Alice can offer other verified choices within the route, carrier and budget. A selection is a fresh quote. With no named flight, the lowest-priced verified fit among the returned eligible offers is proposed.

Calendar matching covers departure through arrival, including connections. Each endpoint uses its published offset when present or its airport’s IANA zone. The desktop calendar supplies busy, incomplete occurrences with its recurrence, exceptions and all-day rules. Endpoints that merely touch are compatible. An unresolved local time, including a clock-change fold or gap, cannot be shown as clear. When reported duration and local endpoints disagree, the calendar must be clear for both possible ends. No ground-transfer allowance is assumed.

The owner’s selected itinerary and price cap remain bound across a re-quote. The app rechecks the calendar inside the transaction that admits a booking or a price increase. A new conflict keeps the approval unsent. “查其他航班” on a blocked, unsubmitted quote uses the existing search to find a different matching service under the original constraints. A removed calendar conflict can make a current review actionable again; a fresh owner decision is still required. A held or purchased booking follows its original supplier process. Calendar titles, event identifiers and busy intervals are not part of the supplier search request. [Simulator and supplier evidence](../../output/qa/2026-11-22-calendar-aware-fares/verification.md) · [search contract](https://letsfg.co/developers/docs/api-search/index.html) · [timezone provenance](../THIRD_PARTY.md).

## Add a booked test flight to the desk calendar

An owner can ask Alice “把这趟已订的航班加到我的桌面日历” in the original conversation or choose **Add to calendar** inside the receipt. For conversational wording such as “东京那张 FR4315 帮我把时间留出来吧”, the official Session can call `booked_flight_calendar_draft` with the public flight number. Only the original chat can supply the receipt and exact itinerary. When more than one booking matches, choose its receipt. Alice rereads the original LetsFG record, checks its reference and approved capture, and shows the start and end in one named timezone. Confirming the calendar draft creates one private, busy event for the complete itinerary, including connections. Date-line crossings use the actual departure and arrival instants. UTC is shown when the desk's local clock would make the event ambiguous.

The preview lasts five minutes. A changed itinerary, changed calendar conflict, or expired review opens a fresh preview. An overlap is shown without the other appointment’s title, and the owner can still save a booked trip after reviewing it. A repeated save checks the same event, including after a desk process restart. If the owner deletes it, reopening the flight reports the removal. Adding the event sends no Google request, adds no automatic reminder and leaves the payment receipt untouched. [Journey evidence](../../output/qa/2026-11-23-api-astra-team/verification.md).

## Implementation

The existing Sessions dispatcher prepares the quote; no model tool grants spending authority. The normal message endpoint processes owner decisions and the existing conversation refresh updates the card. A single SQLite table stores the chosen quote, versions, decisions and upstream reference. A lost submission acknowledgement can be recovered with the same request key. An uncertain answer queries the existing booking. An unmatched capture stays unverified. A recovered owner conversation can re-open its local record. Explicitly forgetting a conversation removes its association with the provider record. [Official OpenAI Functions](https://developers.openai.com/api/docs/guides/agents-api/tools/functions).

The installation opt-in is `DESK_LETSFG_SANDBOX_ENABLED=1`. There is no configurable live payment endpoint or field for a real card, passport, wallet or traveller. Booking IDs on the public sandbox can be used to read its records, so they stay private. The operator verifier takes the original quoted amount and, for an accepted price change, an optional independently approved `approved_charge_amount`. [Verifier](../scripts/verify_letsfg_sandbox_booking.py) · [earlier provider-only checks](../../output/qa/2026-11-19-flight-booking-sandbox/verification.md).

## Buying a previously shown real Kiwi flight

In the original owner conversation say “帮我购买这个机票” or select **Prepare purchase** on the completed Kiwi result. Alice reopens the signed-in owner’s verified evidence. If an older Live session retained the job without a chat link, choose the original dated listing once. The review preserves the airports, outbound and return dates, known flight numbers and times, passengers, currency and baggage requirement.

Before connecting a wallet, **Let Alice verify the original Kiwi offer** permits a read-only cloud browser to check that particular public fare for both directions. With a connected LetsFG account, **Check LetsFG fare** requests a new offer from the named seller. If baggage or mandatory fees remain uncertain, Alice can inspect the exact seller listing, check the separate original Kiwi listing and reprice other candidates from that original search. A generic fare-family policy cannot authorize the ticket.

The secure owner form appears only for a freshly verifiable payable offer. Its final action names the exact currency and total. Changes require another decision. Bank checks and uncertain results return to the original booking journal, and Alice displays a booking reference and capture only after a matching supplier read. [Checkout acceptance](../../output/qa/2026-11-23-kiwi-owner-checkout/verification.md)

When the signed-in owner has no eligible source, the original seller result has become unverifiable, or the earlier login has expired, ask for the origin, destination and dates in ordinary chat. A newly supplied itinerary uses the existing review and sharing-consent flow. The purchase phrase alone does not retrieve an earlier login's trip or send a seller request. Keep a still-accessible original result selectable. [Expired-session and fresh-quote acceptance](../../output/qa/2026-11-23-owner-flow-hotfix/verification.md).
