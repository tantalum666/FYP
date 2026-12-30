# Nuitée flight and hotel reviews in Alice

## 30 December · Another booking site

The owner can choose [a different hotel channel](other-merchants.md) before or during a conversation. Public price comparison and the Mews demonstration property have separate scopes. Neither can complete a Nuitée booking. A Mews confirmation with open bill items is an unpaid test reservation. The flight source and its payment rules are unchanged.

## 29 December · Test merchant availability

New test flights can use a separate existing Stripe test profile via
`DESK_FLIGHT_TEST_MERCHANT_CONFIG`. The previous store profile remains in
place for its own records. Receipt lookup uses the merchant sealed during
approval. An unmatched account cannot supply a payment result. The older
binding cannot authorize a new flight checkout if the selected profile fails.

Set `DESK_TEST_MERCHANT_EXPIRES` to the first excluded UTC day of a temporary
enrolment. Missing or malformed local configuration, a reached deadline or an
explicit expired-key response retires the payment action on an untouched
review, including handoff to another login. The service remembers a provider
rejection only for that credential in the running process. It rechecks the
account before prebooking. Transient network failures do not retire a key.
Querying a flight and confirming payment have separate requirements.

## 29 December · Verified flight and hotel results

Fresh installs use Nuitée Connect for flights. A missing key, an old sandbox flag or a refused query cannot switch to a different seller or to a browser. The service retains a specific diagnostic code. A conversational invitation to try the same itinerary or stay in test mode requires a configured test source. A connected source allows a search attempt. It does not establish availability, an amount or permission to pay.

“就买第一班吧” selects and reprices the first flight in the current list. Check the itinerary, baggage, party, amount and seller before approving. A transfer moves only the right to review. Wait for the original booking and per-passenger ticket evidence. Verify the original test payment separately. An accepted request, provisional hold or ticket number alone cannot prove capture. An expired agency account cannot initiate another capture, including when the ticket arrives late. Keep the original account binding for recovery.

A hotel confirmation and a successful test payment can be verified even when the returned payment view omits a separate amount received. In that case Alice identifies the approved total without claiming a separately verified receipt of funds. A conflicting total removes the current verified status. [Flight readback](../../output/qa/2026-12-29-alice-daily/verification.md#c3) · [Hotel readback](../../output/qa/2026-12-29-alice-daily/verification.md#c4)

## 28 December · Continue an unapproved test booking

A second owner login on the [shared service](shared-desk.md) can take over an eligible, current, selected test fare or hotel rate through Purchases. Moving it invalidates the old confirmation. Check the new screen before any payment. In-flight, uncertain and submitted records keep the original authority and go through status verification. A pending card step does not constitute payment.

For a temporary agency merchant, `DESK_TEST_MERCHANT_EXPIRES` is the first UTC date on which new agency payment decisions stop. A supplier-only test route can still produce an authorization without capture. The cutoff does not confer a new merchant permission or a live fare entitlement. The hotel integration has its own processor reference. The independent service verified actual test capture for both the hotel and agency flight in the [December 27–28 run](../../output/qa/2026-12-27-alice-everywhere/verification.md).

## 26 December · Combining dated offers

A general travel request goes through `plan_trip`. Single-product queries retain the existing search tools. The planner reads the owner's available time, pairs whole-party return flights with the same stay dates and ranks complete HKD combinations. Only the selected fare or the corresponding sandbox room can enter the ordinary component review. The planner itself cannot prebook, pay or write a calendar entry. Live prices require both production sources and a supplied nationality. [Planning rules](trip-planning.md) · [Verification](../../output/qa/2026-12-26-personal-trips/verification.md).

## 12 December · Rehearsals and late speech

The typed and spoken flight tool accepts a separate inventory field. Carry a rehearsal through dates, passenger counts and alternative airports. The service chooses the actual supplier and settlement. A prohibition on making a real purchase is separate from an explicit request for live prices. A missing production grant keeps the owner in control of whether to start a test. The travel connectors provide quotes. Browser research requires the originally requested website.

When the tool omits an explicit checked-bag weight, the desk can recover a single unambiguous amount. A delayed clause in the same utterance may update an unselected search. The new read invalidates older choices, pending airport results and version numbers. A selected or approved transaction stays fixed. The rate request accepts gzip within the existing decoded response bound. [Tests and supplier readback](../../output/qa/2026-12-12-connect-shopify-live/verification.md)

## 12 December · Follow a trip across replies

The everyday desk defaults to Nuitée Connect for flights and hotels. Explicit requests for a different site use that site's supported path. Live Nuitée prices require an enrolled production profile. The Flights entitlement and payment capability need separate verification. During a test, a hotel name or the rest of an itinerary can arrive in a later message.

Flight search starts with the itinerary. The service reads up to four airport pairs in parallel. Results append to the same card, preserving the positions already visible. A buyer can ask Alice to compare the verified trip total and time in transit, then select by position. A click from an earlier partial list remains valid only for a row already visible in the same search. A new search, repricing or a financial decision ends that exception. The test merchant's Stripe account is checked before prebooking. Changing the account requires a fresh buyer decision.

A named hotel can show separate room, meal and cancellation terms. Withdrawn rates drop out of comparisons. Changing the dates on the recovery form searches the same property and clears any unused payment session. A new room rate requires a new decision. After an approved hotel payment, the service can reconcile a lost response using the original booking reference. Read-only verification in purchase history cannot start a booking.

Nuitée Support confirmed that their hosted flight sandbox leaves the test authorization uncaptured after ticketing. Alice labels this outcome only when the tickets, booking reference and authorized amount match. The independent test merchant still needs a captured payment for the confirmed amount. [Validation and product boundaries](../../output/qa/2026-12-12-commerce-continuity/verification.md)

## 7 December · Hotel sandbox booking and test payment

An explicit hotel test request makes selectable sandbox offers available in ordinary signed-in text chat. Each hotel selection prebooks the original offer and shows the verified room and total in HKD. One confirmation opens the original Stripe test intent using the published test Visa and a fictional guest. The recorded approval binds the amount, account, quote, dates and conversation. After the provider accepts the booking, Alice independently reads the hotel confirmation and original Stripe payment before showing both complete. A missing booking response can be checked using its original reference. [Browser acceptance](../../output/qa/2026-12-07-alice-hotel-checkout/verification.md) · [Nuitée Stripe workflow](https://docs.nuitee.com/docs/direct-stripe-integration-stripe-elements).

A short “let's run the test” in the same chat can repeat the preceding complete hotel request in the sandbox. It carries forward the original dates, party, nationality and named hotel. The catalogue request uses Nuitée's hotel-name filter when the traveller specifies a property. Hotel rows show totals from lowest to highest. If prebooking reports unavailable inventory, Alice can request a fresh rate for that same hotel and stay and display the new total for approval. A saved card from before nationality was retained asks for the traveller’s country code when needed to refresh it. An approved or uncertain booking continues through the original order status workflow. [Hotel catalogue parameters](https://docs.nuitee.com/reference/get_data-hotels) · [Nuitée booking errors](https://docs.nuitee.com/reference/api-errors-for-hotel-booking-workflow).

Ordinary hotel wording goes to the configured OpenAI text model. The hotel lookup function receives a validated environment along with the stay. The desk uses that value to select Nuitée credentials. The model understands a request for a rehearsal in context and carries test mode through replies that only add a hotel, dates or guests. Requests for real prices use production credentials. An explicit test continuation of the immediately preceding complete stay reuses its verified arguments on the desk. A bare hotel test request with no prior context asks for details on the desk. A reopened home chat can use authorized retained turns, including for older queries without a recorded environment.

## 7 December · Hotel quotes and enrolling a production key

The ordinary signed-in text conversation can quote a one-room stay for adults in HKD. It uses the traveller's stated nationality, destination and both stay dates. A sandbox quote is labelled as such and must be requested as a test.

The existing operator enrollment script accepts `--production` to seal a `prod_` API key in a separate owner-only Vault directory. Point `DESK_NUITEE_PRODUCTION_PROFILE` to it when the account's Go Live wizard is complete. Then verify the real hotel and Flights quote endpoints independently. [Dashboard and app acceptance](../../output/qa/2026-12-07-nuitee-setup/verification.md).

## 6 December · Nuitée selected on the everyday Mac

When `DESK_TRAVEL_SUPPLIER=nuitee`, the everyday conversation's real-flight searches and verification use the separate Nuitée Connect production profile. A missing key or denied Flights entitlement has its own state. A verified real fare is a quote while production payment is pending. The new profile is an operator-owned Vault directory containing an encrypted `account.sealed` with the production private key, selected by `DESK_NUITEE_PRODUCTION_PROFILE`. Sandbox credentials use the prior sandbox profile. Explicit test requests still open the Nuitée sandbox; the enrolled FYP Stripe merchant handles test payments.

The daily service archives previous LetsFG reviews and leaves their local receipts available. The old seller's connection and transaction requests are blocked with this mode. The remainder of this document describes the original integrations for historical context and separately configured installations. [Provider comparison and acceptance](../../output/qa/2026-12-06-nuitee-travel/verification.md).

## 6 December · Spoken selection and explicit test card

In the everyday owner conversation, selecting “the first one” by voice checks the same market card as selecting its row. The selected supplier still supplies the conditions and total, including the requested checked baggage. If its settled offer lacks a verified total, the card identifies the missing condition. An explicit request to use a test card on the current trip opens separate Nuitée Connect sandbox inventory with the same dates, party and baggage request. A selected airport pair stays selected for the new search. The separate test fare and payment method appear in the review before the owner's on-screen confirmation. [Normal route verification](../../output/qa/2026-12-06-flight-selection/verification.md).

In the [classroom agency checkout](classroom-commerce.md), Nuitée Air supplies the test ticket and FYP collects the traveller’s exact fare on its separately enrolled Stripe test account. The normal live seller and older hosted test-card lane continue to use their existing original orders.

## Historical LetsFG and Kiwi workflows

Earlier builds offered **Device → Apps & devices → LetsFG Flights → Connect**. That route is retired on the everyday Mac. The following evidence describes existing receipts and the earlier review design. [Earlier supplier guide](https://letsfg.co/for-agents) · [OAuth documentation](https://letsfg.co/developers/docs/mcp/)

## What an offer proves

For a new itinerary the text Session uses the read-only `live_flight_search` Function. An explicit choice of either airport searches each accepted route with the same date, party and bag request. A selected result stays bound to its exact original supplier query. The card shows the fare while a checked-bag total is unverified; a changed total goes back to owner review. A disconnected desk can retain the request and connect the supplier. [Conversation and receipt checks](../../output/qa/2026-11-26-airport-choice-and-reminder/verification.md).

The desk identifies itself on authenticated public-agent requests. The supplier can return a completed status while price enrichment or split-ticket checks are pending. The voice tool returns its card as soon as the supplier accepts a new search. The existing search is polled every two seconds while the card is visible. A timed-out status read keeps the original search identifier for the next poll. When the supplier has returned enough validated rows, the card displays those fares while the remaining enrichment runs. Pending routes cannot be repriced for approval. An unfinished route can retain its latest preview with a retry action. The full final review still requires the exact settled offer. The desk honors a supplied expiry even when the provider still calls the cached result completed. A new login can bind a cached identifier only after its own authorized search returns it. A prior login keeps its existing binding. A settled offer shows a published fare even when the requested baggage-inclusive price remains open. A result page uses the supplier’s agent-channel link with both the search and offer identifiers. Without its channel parameter the website can start a general route search. The existing read-only seller check opens the specific itinerary. Live connector and public-page prices differed during the 24 November ordinary-account check. Each figure belongs to its channel and time. [Live supplier evidence](../../output/qa/2026-11-24-continuity/verification.md) · [official public-agent client](https://github.com/LetsFG/LetsFG/blob/main/sdk/python/letsfg/local.py).

The agent API prices each seat for the whole trip. For a return journey, Alice matches every outbound and inbound segment, dates, airports and any known flight-number sequence and airport-local times. The returned fare is multiplied by seated adults and children. A lap infant does not count as a seat. A missing return, conflicting offer identifiers, or an uncertain flight combination cannot establish the buyer’s requested itinerary.

A fare research result, including Kiwi’s displayed amount, carries no LetsFG search or booking authority. Search and reprice the specific LetsFG offer on its connected account. For a requested checked bag, the standard agent offer guarantees no weight field. Alice accepts a concrete supplier-attributed inclusion rule only when the statement gives the count, weight, party or per-passenger coverage and all-flight coverage. A per-bag estimate remains separate from the payable total. For the original HK$3,389.59 research result with an unverified 20 kg allowance, Alice can open the original seller and ask for the bag-inclusive price. [Published agent fare fields](https://letsfg.co/for-agents) · [Supplier terms on baggage and extras](https://letsfg.co/en/terms).

## Submitting, recovering and cancelling

An owner-only coordinator can call the live adapter with a stable approval ID, freshly checked source offer and owner-confirmed passenger information. One supplier POST covers the party. A price or material itinerary change returns another review before any submission. The provider exposes no documented live booking lookup by client-generated idempotency key. The desk commits a reservation in its existing operations journal before making the request. A lost acknowledgement blocks another submission for that review and prevents a second automatic hold. A returned booking reference is encrypted with the desk’s existing Vault and an app-local handle is returned to the coordinator.

An initial hold is identified by its currency and amount. Completion requires a separate authenticated status read for the original booking, a PNR, and a matching captured amount in the approved currency. An uncertain response, new supplier question, different currency, bank approval or card setup remains actionable in its own state. For flight cancellation, the original supplier’s fare rules apply. The published stop endpoint belongs to the separate test service. The live adapter’s cancellation inquiry only reads the booking and directs the owner to the supplier. [Official live booking states](https://letsfg.co/for-agents) · [Fare and cancellation terms](https://letsfg.co/en/terms).

On an eligible first booking, LetsFG can return `payment_method_required` with the signed-in account’s own `add_card_url`. The owner completes the provider’s zero-value card setup there, then returns to Alice for a new fare check and confirmation. The same supplier login can be used. For personal assistant bookings, the supplier also requires the traveller to approve each particular trip on its own page before it holds funds. Its current terms give business API clients a separate approval arrangement. The enrolled real payment method remains available to the account until replaced or removed. [Supplier terms, sections 3, 4 and 7](https://letsfg.co/en/terms) · [Other agent travel interfaces](../../output/qa/2026-11-26-travel-connectors/verification.md).

An agent price and a website price can differ for the same flight. A checked-bag counter with no weight or fee does not establish a payable total. [Original-device and seller readback](../../output/qa/2026-11-26-pi-return/verification.md).

## Nuitée traveller-card sandbox

On an enrolled desk, an explicit Nuitée sandbox flight request uses the existing text Session, read-only flight Function and private conversation review. The route selects the supplier’s synthetic Nuitée Air inventory for one documented adult fixture. It shows the verified fare and included checked weight, then asks for one test Visa confirmation. A material change before authorization requires a fresh review.

The protected payment view uses Stripe’s published test Visa with the sandbox prebook’s own payment intent. The server checks the original intent, books against the same prebook after authorization and reads the original booking detail. An issued ticket, the airline’s locator, a processor hold and a verified capture appear separately. The flight sandbox never charges the developer’s stored account card. A new real-money integration still needs supplier entitlement and its own acceptance. [Nuitée flight booking API](https://docs.nuitee.com/reference/post_flights-bookings) · [Booking detail and ticket data](https://docs.nuitee.com/reference/get_flights-bookings-bookingid) · [Ordinary chat and processor readback](../../output/qa/2026-11-27-nuitee-traveller-card/verification.md).

If the supplier changes a material term after a card session has been opened, Alice pauses ticketing and shows the latest verified fare and baggage separately from the original payment. A known change in the original payment amount or currency also pauses ticketing. Restoring the original terms makes them available for a fresh decision. Only the owner’s current confirmation can resume booking with the same prebook and payment. A status inquiry or an old confirmation cannot resume it.

## Historical LetsFG operator configuration

Loopback callbacks work on the same desk. A user opening consent from another device needs a browser-reachable HTTPS return path. Set `DESK_LETSFG_REDIRECT_URI` to the exact hosted `/api/apps/letsfg/callback` URL, or supply the deployment’s `DESK_PUBLIC_ORIGIN`. The public client registers automatically from an authenticated FYP connection request. A refresh credential is reserved before rotation so an uncertain network result cannot replay a refresh token and revoke the whole grant. Owner reconnection is available if the rotated token cannot be recovered. The access and refresh tokens, PKCE verifier, and supplier booking reference stay out of model tools and public receipts. [OAuth discovery](https://letsfg.co/developers/api/.well-known/oauth-authorization-server) · [Feature acceptance](../../output/qa/2026-11-23-live-flight-supplier/verification.md).

## Comparing current offers and issuing two classroom tickets

A market search can compare the displayed verified fares by whole-party price and by time in transit, including connections. Repricing a proposed winner can change the ranking. The buyer receives the current itinerary before confirming. The classroom agency can issue one ticket per verified fictional adult and capture the same group payment after the issuer returns the complete party. The supplier-hosted traveller-card hold has its own independent state. [Classroom workflow](classroom-commerce.md) · [Supplier and payment receipts](../../output/qa/2026-12-03-classroom-commerce/verification.md).

## Post-ticket cancellation in the classroom agency

The test agency supports a separately reviewed whole-booking cancellation for an issued test fare. A fresh airline estimate and original card capture are verified before submission. A final issuer confirmation and an eligible cash destination qualify the original agency test charge for refund. An uncertain acknowledgement or credit voucher does not justify a cash payout. The original seller and Stripe records remain independently verifiable from purchase history. [Classroom workflow](classroom-commerce.md) · [Nuitée refund semantics](https://docs.nuitee.com/docs/flight-cancellations-refunds).
