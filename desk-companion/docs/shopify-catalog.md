# Shopify shopping in Alice

## 30 December · Seller choice

For Amazon, eBay and Shopee, [marketplace review](marketplace-checkout.md) keeps the original listing identity. The owner can check out at the original store and record a personal report, or choose an independent trial. A Stripe test charge, Zinc guest preview and simulated delivery each have separate evidence and do not create a Shopify order.

Shopify remains the default for a new search. The owner can name another website or explicitly exclude Shopify. [Other merchants](other-merchants.md) use separate listing evidence and checkout. No product, cart or authorization crosses from a seller listing to a development store.

## 29 December · Choosing an item and checking it again

A new desk can use the public catalog before a development store is connected. “现在我想测试买东西” starts a practice request. Reply with the item, color, size and quantity over several turns. A practice list stays in test mode even if payment is unavailable. A flight settlement profile alone cannot enable the earlier test shop. Only an explicitly configured legacy shop without a Shopify profile retains its older basket path.

For “哪款性价比最高”, a small first page with fewer than ten comparable prices can request one more page. The previous numbers stay put. The original expiration, currency and quantity still apply. A partial read stays identifiable. Review counts and ratings describe this selection. Shipping, taxes and artwork on a white shirt can still be unknown.

For a T-shirt or USB drive, Alice looks for evidence of the product type in the listing title. Unrecognized names may be excluded. A capacity match alone cannot turn a memory card into a USB drive. Conflicting sizes or pack counts are excluded. A later selection takes precedence over an earlier response that arrives late. Before creating an unpaid checkout or test draft, Alice compares seller, variant, product and option labels, currency, availability, amount and budget again. If the item changed, reselect it. If a draft already exists, check the original record first.

[Original test transaction and current catalog checks](../../output/qa/2026-12-29-alice-daily/verification.md#c1)

## 28 December · Finish a test draft on another device

On the [shared service](shared-desk.md), an unambiguous “第二款，两件，用测试卡” can open the selected variant review in one turn. A quantity update keeps the seller and original expiry. Selecting the listing and approving a draft remain separate. A second owner login can open Purchases and check the same development-store draft. Only an eligible unpaid original can provide the continuation URL. Once paid, checking the original returns the receipt. No new draft or live seller checkout is created by a status read. Product search results stay with the initiating conversation. [Hosted gateway and original order verification](../../output/qa/2026-12-27-alice-everywhere/verification.md)

## 27 December · Shopping lists

“先核对第二项” checks the shortlisted seller for the second line of the active list. Its seller ranking can be different from its position on the list. “回到购物清单” only reopens an eligible list from the same current seller and conversation. A changed price requires a new comparison. This step does not create a draft order.

Ask for up to four named items in one HKD list, including supplies for a project or group meal. Each search uses product constraints. The event title, calendar and itinerary are not part of a catalog request. Alice compares equivalent quantities in stock, totals the lines and labels any missing prices or excluded costs. A saved brand may affect local ordering. An explicit color and size win over saved defaults. A time-only correction keeps the valid offers and their original expiration. Repricing uses fresh merchant reads. The dev store accepts a separate test draft per reviewed item. [Plan workflow](personal-plans.md).

## Follow a shopping request after leaving the page

On an HKD result, ask Alice to let you know when matching products reach a target. Review the original search, market, size, colour, quantity, subtotal, check interval and duration. A strict ceiling below HK$200 becomes HK$199.99. A per-item ceiling applies to the selected quantity. Shipping and taxes require a separate merchant check. Changing a source clears its previous amount. Ambiguous targets require the owner to supply an amount or choose a search.

Only the on-screen approval starts checks. The existing worker keeps approved buyer criteria under the current login, task and privacy generation. It re-runs the search across sellers and checks a current, available variant. Styles may vary. A product alert never persists a seller response, seller price, image or checkout URL. No cached price establishes eligibility. A match opens a one-time inbox item, and the owner can run a fresh search. Stopping the alert discards its active query. Turning off background follow-up pauses automatic checks. Quiet hours hold delivery. The alert worker runs on the selected service and needs the corresponding owner session. A shared server can process it while the Mac is off.

Ask about previous alerts after changing topics. Alice reads the stored status and opens the scoped list. It never invents a new price or starts monitoring from the question. The checkout path, card approval and test gateway are independent. [Coverage](../../output/qa/2026-12-26-alice-webrtc/verification.md)

In an ordinary owner conversation, describe a product or supply its options over several turns. Direct lookups include “查真实商品 A5 dotted notebook” and “Search Shopify for A5 dotted notebooks”. Shopify Global Catalog supplies real merchant offers. The selected seller owns the live checkout. Only the separately enrolled Shopify dev store can take a test payment.

## What a result count means

The product card prefers the selected variant's photo and falls back to the product photo when available. The main document permits only the Shopify file path at `https://cdn.shopify.com/s/files/` in addition to local image sources. Product images load anonymously, without a referrer. Sellers' links still require a user action. A missing image leaves the price, options and seller usable. Images may illustrate a different variant, so the selected options and price still need confirmation.

A read requests up to 32 product groups. Alice checks the variant, seller, availability and explicit filters, and removes duplicate variant and seller pairs. Availability, international coverage and the returned currency vary by seller. “12 matches” describes the matches in that read. It says nothing about total market size. The displayed sellers need not be different brands. A white XL label alone cannot verify fabric, fit or the absence of a print.

The card shows three offers per view. Previous and Next move through loaded offers. “再找几款” or **Find more on Shopify** requests the next supplier page. The cursor stays on the server. Repeating a page request reads the existing result. New matches append without renumbering old selections. The in-memory review is bounded at 32 supplier pages or 512 seller options. At that point, refine the search. A page containing no exact matches can still lead to another page.

Alice normalizes common white and XL labels and checks that a requested storage capacity belongs to the actual variant. Individually priced T-shirts and explicitly labelled multi-packs are compared separately. For a whole-order budget Alice divides the amount by the requested quantity in minor units, rounding down. A per-item limit can lower that amount. Changing the quantity triggers a fresh search with the same options and both limits. Selecting an ordinal rechecks that exact variant and seller.

For an initial value comparison, Alice uses available, in-budget options in the requested currency that have a five-point rating and a positive rating count. At least three are needed. Shortlist items at or below the median price with a score and count both at least their respective medians. Highlight the lowest priced only if that result is unique. Otherwise report comparable prices or the review trade-off. A rating count measures feedback volume. Fees and delivery remain separate until confirmed by a seller. The recommendation never chooses a seller on the buyer’s behalf.

## Ownership and expiry

A result belongs to one login, task, conversation and privacy setting. Merchant data expires in memory after nine minutes. Fetching another page does not extend that deadline. Chat recovery uses an expiring handle. A backgrounded page discards displayed details and reads the owner-scoped result again on return. The original guest checkout and an enrolled test draft have separate identities. [Agent profile](../integrations/shopify/agent-profile.json) · [Global Catalog](https://shopify.dev/docs/agents/catalog/global-catalog) · [Shopify caching limits](https://shopify.dev/docs/agents/catalog)

## Review an unpaid guest checkout

After checking a variant, choose a quantity and **Get merchant checkout details**. The Shop MCP guest connection asks the seller for an unpaid checkout with the exact variant and delivery country. The card shows the merchant’s currency, quantity, total components, disclosures, policies and full continuation link, preserving attribution. Delivery, tax or other details may require the merchant’s own page.

The desk assigns one UUID per checkout attempt. An uncertain acknowledgement can retry with the same UUID and identical terms. Once the merchant ID is known, only read that checkout. A search marked for test payment blocks live guest checkout. The app cannot authorize the original merchant’s payment from a test order. [Guest checkout](https://shop.dev/docs/checkout)

## Test payment on a development store

The everyday Mac is enrolled. Two hosted test payments were checked against the original Shopify Admin records on 13 December. The first recovered an unpaid draft after its catalogue expired. The second completed on the first attempt after switching an ordinary shopping conversation to test payment.

An owner can switch a current live list to test checkout by voice, text or an explicit test draft request. The list retains the same seller numbering, quantity and selection. A test-only list hides the guest checkout and rejects late merchant responses. Starting an independent search can still return normal seller links.

For “那就用测试卡，帮我模拟付款吧”, Alice can use the current checked position. A spoken review that echoes the same number keeps the selection. A conflicting position clears it and requires another check. Repeating the same filters with only the test flag changed reuses the original list. A quantity or filter change requires a fresh quote. The review never submits an order.

The review shows the checked seller's color, size or storage capacity when supplied, together with the quantity and rating count. Repeating the product title as the variant adds no information, so it appears once. Only a verified unpaid development invoice can display the test gateway instructions, including when resuming from Purchase history.

After payment, the transaction list must agree with an exact Shopify transaction count. Earlier failed attempts are allowed. Two successful captures, an incomplete list or an estimated count leave the payment unverified. See the [test checkout verification](../../output/qa/2026-12-13-shopify-development-store/verification.md).

Set `DESK_SHOPIFY_DEV_PROFILE` to an owner-only directory outside the application tree. This selects Shopify for new shopping. A missing or invalid enrolment leaves catalogue access available and test payment unavailable. Old WooCommerce receipts and separate agency flight settlement can still use their original account.

1. Create a **Dev** store in [Shopify Dev Dashboard](https://dev.shopify.com/dashboard/). On that store only, search Payments for `Bogus` and activate Shopify’s **Test payment gateway**. Keep live stores untouched. [Dev stores](https://shopify.dev/docs/apps/build/stores/development-stores) · [Test gateway](https://help.shopify.com/en/manual/checkout-settings/test-orders/payments-test-mode)
2. Create and install a dedicated app owned by the same organization. Grant `write_draft_orders` and `read_orders`. The corresponding `read_draft_orders` grant is accepted as well. Use a separate credential set for any other scope. [Client credentials](https://shopify.dev/docs/apps/build/authentication-authorization/access-tokens/client-credentials-grant)
3. From the application directory, use the installed runtime to run the following command with the actual dev store hostname. The prompts read credentials privately. The enrolment verifies the canonical shop, exact permissions and `plan.partnerDevelopment` before sealing the local profile. Use `--rotate` only to replace keys for that same store.

```sh
PYTHONPATH=backend .venv/bin/python scripts/configure_shopify_dev.py \
  "$DESK_SHOPIFY_DEV_PROFILE" --domain example-dev.myshopify.com --test-gateway
```

4. Configure [development data access](https://shopify.dev/docs/apps/launch/protected-customer-data) for the app. Order objects need level 1 access even on a dev store. The adapter asks for no protected identity fields and uses the draft line's `custom` flag. Loading a variant object would require a separate product scope. Check GraphQL errors even on HTTP 200.
5. Restart the service with that profile. In the selected item review, explicitly choose **Create test draft**. The server rechecks seller, variant, stock, unit amount, quantity, budget and store identity. It creates an unpaid custom line representing just the reviewed subtotal for 1–20 units. The draft uses a random reference, a generic title and no buyer address, merchant URL or real seller product description. No fulfilment, shipping or tax simulation is implied. [Draft order creation](https://shopify.dev/docs/api/admin-graphql/2026-10/mutations/draftOrderCreate)
6. Open the hosted test checkout and use the official test gateway details. After returning, check the original purchase. A failed or lost acknowledgement permits an exact tagged-draft lookup. The receipt requires a matching draft and order, the same SKU and quantity, exact currency and amount, an uncancelled paid test order and a single successful test sale or capture through that gateway. An invoice or authorization alone cannot show success. Reverification never initiates another payment. [Order transactions](https://shopify.dev/docs/api/admin-graphql/2026-10/objects/OrderTransaction)

If the original catalogue is gone, open the matching **Purchase history** entry and choose **Verify original purchase**. Only a new, successful verification of an unpaid draft can expose **Continue test checkout**. The link belongs to the pinned development store. The application keeps it out of the database, list and chat, and clears it when the page becomes hidden. A completed sale returns its original receipt.

[Current Shopify verification](../../output/qa/2026-12-13-shopify-development-store/verification.md) · [Earlier merchant and travel flows](classroom-commerce.md)
