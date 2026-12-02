# Group 2 · Classroom shopping and air travel

## Acceptance

On 3 December 2026 in Hong Kong, two requests typed in the ordinary Chinese Alice web chat used the configured OpenAI text session. Each purchase ran against isolated, third-party test systems. A single buyer decision approved each exact payable total. No real goods, passenger, payment card or air ticket was involved.

| Journey | Original quote and independent result |
| --- | --- |
| WooCommerce shopping | Two HK$4 pocket tissue packs and one HK$17 stationery pack. Hong Kong delivery was HK$8. The merchant recorded a paid guest order. Stripe's test PaymentIntent and linked Charge independently showed HK$33.00 captured. |
| Return flight | One adult, Hong Kong to Tokyo Narita on 17 December, returning on 22 December. At least 20 kg checked baggage requested, 23 kg included. One buyer approval preceded the traveller test Visa authorization, Nuitée Air test booking, issue of one 13-digit ticket with airline locator, then capture of the original FYP test merchant PaymentIntent for HK$5,895.97. The supplier and Stripe were read independently. |

The first successful shopping run took 22 seconds from opening the test browser, and the flight run took 43 seconds. These are individual observations. The daily desk's historical Nuitée-hosted traveller-card payment remained at `requires_capture` on 3 December. LAS-6627 remained in triage. The new classroom agency uses a separate FYP Stripe test account. The supplier documents its `ACC_CREDIT_CARD` sandbox method as a simulated booking without a supplier card charge. [Nuitée booking reference](https://docs.nuitee.com/reference/post_flights-bookings) · [Stripe authorization and capture](https://docs.stripe.com/payments/place-a-hold-on-a-payment-method).

## First divergences and repairs

The original Woo guest store was stopped. Its installed payment guard supported a single product. The teaching store runs on a separate loopback port with the reviewed basket guard and outbound mail suppressed. The earlier merchant key returned Stripe HTTP 401 `api_key_expired`. A fresh Stripe CLI claimable sandbox was enrolled for the classroom store. The new account, test Visa and Woo gateway fingerprint were checked before payment. The dedicated Colima VM also had a dangling resolver link and no external DNS in its containers. Restoring its lease-provided resolver allowed the test gateway to reach Stripe. The Mac's global network configuration was untouched.

A basket containing two everyday product names originally returned no quote. The shop now presents all matching products with their quantities and delivery for review. The agency captures only after a fresh read of the original issued ticket, fare, passenger and baggage. The old hosted test-card lane keeps its original payment records.

## Reading scope

Read the current project requirements, local handoff and commerce decisions, the personal-agent research index's current commerce sections, the conversation shopping, flight booking and live-flight specifications, and the earlier first-party merchant/supplier acceptance records for 19, 23, 27 and 28 November. Checked current runtime and installed tools, the official Nuitée booking contract, Stripe CLI authorization/capture documentation and the OpenAI function-calling contract. Inspected the affected conversation router, both merchant integrations, order storage, display components and their regression fixtures. The local receipts and enrollment credentials are kept in the operator's private directory.

## Readback after restart and on iPhone

The frozen Web build `aa84b0ef` completed both purchases in one Chinese conversation in 93 seconds, including a service restart, reread and shopping refund. The merchant collected HK$33.00, then returned HK$33.00 against the same Woo order and first Charge. The net amount after settlement was HK$0.00. The chosen HKG–NRT return fare was HK$5,306.35. After restarting the service, Alice reread the original 13-digit e-ticket and booking reference. The Stripe listing contained exactly one PaymentIntent with the approved flight's binding.

Apple Safari 26.5 in an iPhone 17 Pro Simulator completed an English request accepting both Tokyo airports. The chosen HKG–HND itinerary returned to Hong Kong, with 23 kg checked and a verified HK$5,934.69 test capture. Two tissue packs in the same mobile conversation generated a separate HK$16.00 Woo guest order with HK$8.00 delivery. All captured mobile screens fitted the viewport. These mobile purchases were automated through Apple's Safari WebDriver on the Simulator. The packaged Capacitor app also launched on a separate Simulator, returned HTTP 200 from the classroom workspace through its native bridge and rendered its composer.

The operator's independent check used the WordPress order object, the associated Stripe PaymentIntents and Charges, the Nuitée booking endpoint, the original supplier order reference, the traveller, ticket status, both routes and the included baggage. Processor and supplier identifiers remain in private local evidence. The recorded run contains the synthetic purchaser and supplier test references only.

## Reproduction and checks

See [running the classroom desk](../../../desk-companion/docs/classroom-commerce.md) for the operator entry and a classroom exercise. The operator used the latest official Stripe CLI available in the run (1.55.17). The initial API attempt with an obsolete PaymentIntent parameter was rejected before authorization. Removing it and fixing the dedicated shop VM's DNS restored the two independent payment paths. The GitHub review is [PR 201](https://github.com/tantalum666/FYP/pull/201).

The daily Mac HTTP build and original iPhone Simulator package were switched to `aa84b0ef`. The Capacitor bridge on the everyday origin returned a HK$16.00 classroom-bound two-pack shopping quote. The quote had no payment receipt. The retained owner records and earlier A3 model configuration passed the normal release operator's readback. The classroom desk is independently reproducible at the loopback classroom address. The Pi was outside this deployment.
